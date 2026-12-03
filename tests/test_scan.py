import asyncio

import httpx

from app import scan as scan_mod
from app.checks import url_guard
from app.checks.tls import TLSResult
from app.scan import scan

SECURE = {
    "Strict-Transport-Security": "max-age=31536000",
    "Content-Security-Policy": "default-src 'self'",
}


def setup(monkeypatch):
    async def _resolve(host, port):
        # ip literals resolve to themselves
        return ["93.184.215.14"] if host == "example.com" else [host]

    async def _tls(target):
        return TLSResult(valid=True, days_left=30)

    monkeypatch.setattr(url_guard, "resolve", _resolve)
    monkeypatch.setattr(scan_mod, "check_tls", _tls)


def run(url, handler):
    async def _run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await scan(url, client)

    return asyncio.run(_run())


def test_full_scan(monkeypatch):
    setup(monkeypatch)
    res = run("example.com", lambda req: httpx.Response(200, headers=SECURE))
    assert res.url == "https://example.com"  # https added
    assert res.tls.days_left == 30
    assert res.headers.missing == []


def test_unsafe_url_skips_checks():
    res = run("http://127.0.0.1", lambda req: httpx.Response(200))
    assert res.error
    assert res.tls is None and res.headers is None


def test_site_down_is_a_result(monkeypatch):
    setup(monkeypatch)

    def handler(req):
        raise httpx.ConnectError("refused")

    res = run("https://example.com", handler)
    assert res.headers is None
    assert res.headers_error == "could not load the page (ConnectError)"


def test_bad_redirect_is_a_result(monkeypatch):
    setup(monkeypatch)
    res = run(
        "https://example.com",
        lambda req: httpx.Response(302, headers={"Location": "http://169.254.169.254/"}),
    )
    assert res.headers_error == "host resolves to a non-public address"
