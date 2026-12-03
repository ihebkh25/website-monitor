import pytest
from fastapi.testclient import TestClient

from app import main
from app.checks.headers import HeaderResult
from app.checks.tls import TLSResult
from app.scan import ScanResult


@pytest.fixture
def client():
    with TestClient(main.app) as c:  # "with" runs the lifespan (shared http client)
        yield c


def fake_scan(monkeypatch, result):
    async def _scan(url, client):
        return result

    monkeypatch.setattr(main, "scan", _scan)


def test_form_without_url(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "<form" in r.text
    assert "Rejected" not in r.text


def test_shows_results(client, monkeypatch):
    found = {"strict-transport-security": "max-age=1", "content-security-policy": None}
    fake_scan(
        monkeypatch,
        ScanResult(
            "https://example.com",
            tls=TLSResult(valid=True, days_left=42),
            headers=HeaderResult("https://example.com/", 200, found),
        ),
    )
    r = client.get("/", params={"url": "example.com"})
    assert "expires in 42 days" in r.text
    assert "content-security-policy: missing" in r.text


def test_rejected_url_shown(client):
    r = client.get("/", params={"url": "ftp://example.com"})
    assert "Rejected: only http and https are allowed" in r.text


def test_user_input_is_escaped(client, monkeypatch):
    fake_scan(monkeypatch, ScanResult("x", error="<script>alert(1)</script>"))
    r = client.get("/", params={"url": "<script>alert(1)</script>"})
    assert "<script>alert(1)" not in r.text
    assert "&lt;script&gt;" in r.text


def test_url_too_long(client):
    r = client.get("/", params={"url": "https://a.com/" + "a" * 3000})
    assert r.status_code == 422
