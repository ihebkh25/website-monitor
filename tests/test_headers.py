import asyncio

import httpx
import pytest

from app.checks import url_guard
from app.checks.headers import check_headers
from app.checks.url_guard import Target, UnsafeURLError

TARGET = Target("https://example.com/", "https", "example.com", 443, "93.184.215.14")
SECURE = {
    "Strict-Transport-Security": "max-age=31536000",
    "Content-Security-Policy": "default-src 'self'",
}


def run(handler, target=TARGET):
    async def _run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await check_headers(target, client)

    return asyncio.run(_run())


def test_all_headers_present():
    res = run(lambda req: httpx.Response(200, headers=SECURE))
    assert res.missing == []
    assert res.status_code == 200


def test_missing_csp():
    hsts_only = {"Strict-Transport-Security": "max-age=31536000"}
    res = run(lambda req: httpx.Response(200, headers=hsts_only))
    assert res.missing == ["content-security-policy"]


def test_connects_to_checked_ip_with_real_host():
    def handler(req):
        assert req.url.host == "93.184.215.14"
        assert req.headers["host"] == "example.com"
        return httpx.Response(200)

    run(handler)


def test_redirect_to_internal_ip_blocked():
    def handler(req):
        return httpx.Response(302, headers={"Location": "http://169.254.169.254/"})

    with pytest.raises(UnsafeURLError):
        run(handler)


def test_follows_safe_redirect(monkeypatch):
    async def _resolve(host, port):
        return ["93.184.215.14"]

    monkeypatch.setattr(url_guard, "resolve", _resolve)

    def handler(req):
        if req.headers["host"] == "example.com":
            return httpx.Response(301, headers={"Location": "https://www.example.com/"})
        return httpx.Response(200, headers=SECURE)

    res = run(handler)
    assert res.final_url == "https://www.example.com/"
    assert res.missing == []


def test_redirect_loop_stops():
    def handler(req):
        return httpx.Response(302, headers={"Location": "https://93.184.215.14/"})

    with pytest.raises(UnsafeURLError, match="too many redirects"):
        run(handler)
