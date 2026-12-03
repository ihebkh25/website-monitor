from datetime import UTC, datetime

from app.checks.tls import days_left

NOW = datetime(2026, 12, 1, tzinfo=UTC)


def test_days_left():
    assert days_left("Dec 31 00:00:00 2026 GMT", NOW) == 30


def test_expired_is_negative():
    assert days_left("Nov 1 00:00:00 2026 GMT", NOW) < 0
