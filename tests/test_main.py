import pytest
from fastapi.testclient import TestClient

from app import main
from app.checks.headers import HeaderResult
from app.checks.tls import TLSResult
from app.db import engine
from app.models import Base
from app.scan import ScanResult

FOUND = {"strict-transport-security": "max-age=1", "content-security-policy": None}
OK = ScanResult(
    "https://example.com",
    tls=TLSResult(valid=True, days_left=42),
    headers=HeaderResult("https://example.com/", 200, FOUND),
)


async def create_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def drop_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
def client():
    # "with" runs the lifespan. portal runs the db setup in the app's event loop
    with TestClient(main.app) as c:
        c.portal.call(create_tables)
        yield c
        c.portal.call(drop_tables)


@pytest.fixture
def fake_scan(monkeypatch):
    calls = []

    def use(result):
        async def _scan(url, client):
            calls.append(url)
            return result

        monkeypatch.setattr(main, "scan", _scan)
        return calls

    return use


def test_empty_index(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "No websites yet" in r.text


def test_add_website_saves_check(client, fake_scan):
    fake_scan(OK)
    r = client.post("/websites", data={"url": "example.com"})
    assert r.url.path == "/websites/1"
    assert "valid, 42 days left" in r.text
    assert "missing" in r.text  # csp

    index = client.get("/").text
    assert "https://example.com" in index
    assert "valid, 42 days left" in index


def test_rejected_url_not_saved(client):
    r = client.post("/websites", data={"url": "ftp://example.com"})
    assert r.status_code == 400
    assert "Rejected: only http and https are allowed" in r.text
    assert "No websites yet" in r.text


def test_same_url_twice_is_one_site(client, fake_scan):
    fake_scan(OK)
    client.post("/websites", data={"url": "example.com"})
    r = client.post("/websites", data={"url": "example.com"})
    assert r.url.path == "/websites/1"
    assert r.text.count("42 days left") == 2


def test_check_again(client, fake_scan):
    calls = fake_scan(OK)
    client.post("/websites", data={"url": "example.com"})
    r = client.post("/websites/1/check")
    assert calls == ["example.com", "https://example.com"]
    assert r.text.count("42 days left") == 2


def test_site_down_shown(client, fake_scan):
    fake_scan(
        ScanResult(
            "https://example.com",
            tls=TLSResult(valid=False, error="certificate has expired"),
            headers_error="could not load the page (ConnectError)",
        )
    )
    r = client.post("/websites", data={"url": "example.com"})
    assert "invalid: certificate has expired" in r.text
    assert "Could not check: could not load the page" in r.text


def test_unknown_site_404(client):
    assert client.get("/websites/99").status_code == 404
    assert client.post("/websites/99/check").status_code == 404


def test_user_input_is_escaped(client, fake_scan):
    fake_scan(ScanResult("x", error="<script>alert(1)</script>"))
    r = client.post("/websites", data={"url": "x"})
    assert "<script>alert(1)" not in r.text
    assert "&lt;script&gt;" in r.text


def test_url_too_long(client):
    r = client.post("/websites", data={"url": "https://a.com/" + "a" * 3000})
    assert r.status_code == 422
