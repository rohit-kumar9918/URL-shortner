from datetime import datetime, timedelta, timezone

import pytest

from app import base62, create_app
from app.errors import AliasTaken, InvalidUrl, LinkExpired
from app.repository import UrlRepository
from app.service import UrlService


# ---------- base62 ----------
def test_base62_round_trip():
    for n in (0, 1, 61, 62, 916132833, 10 ** 12):
        assert base62.decode(base62.encode(n)) == n


def test_base62_known_values():
    assert base62.encode(0) == "0"
    assert base62.encode(61) == "Z"
    assert base62.encode(62) == "10"


# ---------- service (with a fake clock) ----------
class FakeClock:
    def __init__(self):
        self.current = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def __call__(self):
        return self.current


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def service(tmp_path, clock):
    return UrlService(UrlRepository(str(tmp_path / "test.db")), now_fn=clock)


def test_generated_codes_are_unique_and_at_least_6_chars(service):
    a = service.shorten("https://example.com/a")["code"]
    b = service.shorten("https://example.com/b")["code"]
    assert a != b and len(a) >= 6


def test_rejects_bad_urls(service):
    for bad in ("", "ftp://x.com", "not a url", "javascript:alert(1)", None, 123):
        with pytest.raises(InvalidUrl):
            service.shorten(bad)


def test_custom_alias_and_conflict(service):
    service.shorten("https://example.com", alias="my-link")
    with pytest.raises(AliasTaken):
        service.shorten("https://other.com", alias="my-link")


def test_alias_that_collides_with_generated_code_is_skipped(service):
    first_code = base62.encode(62 ** 5 + 1)          # what the first generated code would be
    service.shorten("https://example.com", alias=first_code)
    record = service.shorten("https://example.com/other")
    assert record["code"] != first_code


def test_expiry(service, clock):
    code = service.shorten("https://example.com", expires_in_days=1)["code"]
    assert service.resolve(code) == "https://example.com"
    clock.current += timedelta(days=2)
    with pytest.raises(LinkExpired):
        service.resolve(code)


# ---------- HTTP end-to-end ----------
@pytest.fixture
def client(tmp_path):
    app = create_app({"DATABASE": str(tmp_path / "http.db"), "TESTING": True})
    return app.test_client()


def test_full_flow(client):
    created = client.post("/api/shorten", json={"url": "https://example.com/long"})
    assert created.status_code == 201
    code = created.get_json()["code"]

    redirect = client.get(f"/{code}")
    assert redirect.status_code == 302
    assert redirect.headers["Location"] == "https://example.com/long"

    client.get(f"/{code}")
    stats = client.get(f"/api/stats/{code}").get_json()
    assert stats["click_count"] == 2


def test_http_errors(client):
    assert client.post("/api/shorten", json={"url": "nope"}).status_code == 400
    assert client.get("/doesnotexist").status_code == 404
    client.post("/api/shorten", json={"url": "https://a.com", "alias": "taken"})
    assert client.post("/api/shorten", json={"url": "https://b.com", "alias": "taken"}).status_code == 409
    assert client.get("/health").get_json() == {"status": "ok"}
