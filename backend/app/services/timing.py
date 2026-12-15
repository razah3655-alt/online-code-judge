"""Test times. The caller passes the server's clock, the browser's clock is never used."""
from datetime import datetime, timedelta


def test_status(opens_at: datetime, closes_at: datetime, at: datetime) -> str:
    if at < opens_at:
        return "upcoming"
    return "open" if at < closes_at else "closed"


def end_of_attempt(started_at: datetime, duration_minutes: int, closes_at: datetime) -> datetime:
    """A late starter does not get time after the test has closed."""
    return min(started_at + timedelta(minutes=duration_minutes), closes_at)


def is_running(started_at: datetime | None, ends_at: datetime | None, at: datetime) -> bool:
    return started_at is not None and ends_at is not None and started_at <= at < ends_at
