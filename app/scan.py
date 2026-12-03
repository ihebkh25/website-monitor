import asyncio
from dataclasses import dataclass

import httpx

from app.checks.headers import HeaderResult, check_headers
from app.checks.tls import TLSResult, check_tls
from app.checks.url_guard import UnsafeURLError, check_url


@dataclass(frozen=True, slots=True)
class ScanResult:
    url: str
    error: str | None = None  # url was rejected, no checks ran
    tls: TLSResult | None = None
    headers: HeaderResult | None = None
    headers_error: str | None = None


async def _headers(target, client) -> tuple[HeaderResult | None, str | None]:
    try:
        return await check_headers(target, client), None
    except UnsafeURLError as e:  # bad redirect
        return None, str(e)
    except httpx.HTTPError as e:
        return None, f"could not load the page ({type(e).__name__})"


async def scan(url: str, client: httpx.AsyncClient) -> ScanResult:
    url = url.strip()
    if "://" not in url:  # people type "example.com"
        url = "https://" + url
    try:
        target = await check_url(url)
    except UnsafeURLError as e:
        return ScanResult(url, error=str(e))

    # run both at once, total time = slowest check instead of the sum
    tls, (headers, headers_error) = await asyncio.gather(
        check_tls(target), _headers(target, client)
    )
    return ScanResult(url, tls=tls, headers=headers, headers_error=headers_error)
