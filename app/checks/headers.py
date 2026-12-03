from dataclasses import dataclass

import httpx

from app.checks.url_guard import Target, UnsafeURLError, check_url

REQUIRED = ("strict-transport-security", "content-security-policy")
MAX_REDIRECTS = 3


@dataclass(frozen=True, slots=True)
class HeaderResult:
    final_url: str
    status_code: int
    found: dict[str, str | None]

    @property
    def missing(self) -> list[str]:
        return [h for h, v in self.found.items() if v is None]


def make_client() -> httpx.AsyncClient:
    # trust_env=False: ignore proxy env vars and .netrc on the server
    # redirects handled by hand, every hop has to go through the url guard
    return httpx.AsyncClient(
        timeout=5.0,
        follow_redirects=False,
        trust_env=False,
        headers={"User-Agent": "website-monitor/0.1"},
    )


async def _fetch(client: httpx.AsyncClient, t: Target) -> httpx.Response:
    # connect to the checked ip, real host goes in Host header + SNI (cert still verified)
    url = httpx.URL(t.url).copy_with(host=t.ip)
    req = client.build_request(
        "GET", url, headers={"Host": t.host}, extensions={"sni_hostname": t.host}
    )
    resp = await client.send(req, stream=True)
    await resp.aclose()  # only need the headers, skip the body
    return resp


async def check_headers(target: Target, client: httpx.AsyncClient) -> HeaderResult:
    for _ in range(MAX_REDIRECTS + 1):
        resp = await _fetch(client, target)
        if not resp.is_redirect:
            break
        # redirect to 127.0.0.1 is the classic ssrf bypass, so check again
        next_url = httpx.URL(target.url).join(resp.headers["location"])
        target = await check_url(str(next_url))
    else:
        raise UnsafeURLError("too many redirects")

    # httpx headers are case-insensitive, O(1) per lookup
    return HeaderResult(
        final_url=target.url,
        status_code=resp.status_code,
        found={h: resp.headers.get(h) for h in REQUIRED},
    )
