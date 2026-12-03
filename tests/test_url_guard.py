import asyncio

import pytest

from app.checks import url_guard
from app.checks.url_guard import UnsafeURLError, check_url, is_public_ip


def fake_dns(monkeypatch, *ips):
    async def _resolve(host, port):
        return list(ips)

    monkeypatch.setattr(url_guard, "resolve", _resolve)


@pytest.mark.parametrize(
    "ip",
    [
        "127.0.0.1",
        "10.0.0.5",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",  # gcp metadata server
        "100.64.0.1",
        "0.0.0.0",
        "224.0.0.1",
        "::1",
        "fe80::1",
        "fd00::1",
        "::ffff:127.0.0.1",
    ],
)
def test_internal_ips_blocked(ip):
    assert not is_public_ip(ip)


@pytest.mark.parametrize("ip", ["93.184.215.14", "2606:4700:4700::1111"])
def test_public_ips_allowed(ip):
    assert is_public_ip(ip)


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "https://user:pw@example.com",
        "https://example.com:22",
        "http://example.com:8080",
        "https://",
    ],
)
def test_bad_urls_rejected(url):
    with pytest.raises(UnsafeURLError):
        asyncio.run(check_url(url))


def test_metadata_hostname_rejected(monkeypatch):
    fake_dns(monkeypatch, "169.254.169.254")
    with pytest.raises(UnsafeURLError):
        asyncio.run(check_url("http://metadata.google.internal"))


def test_one_internal_ip_is_enough_to_reject(monkeypatch):
    fake_dns(monkeypatch, "93.184.215.14", "10.0.0.1")
    with pytest.raises(UnsafeURLError):
        asyncio.run(check_url("https://example.com"))


def test_public_host_ok(monkeypatch):
    fake_dns(monkeypatch, "93.184.215.14")
    t = asyncio.run(check_url("  https://Example.com/path?q=1 "))
    assert (t.host, t.port, t.ip) == ("example.com", 443, "93.184.215.14")
    assert t.url == "https://Example.com/path?q=1"
