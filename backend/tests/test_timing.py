from datetime import datetime, timedelta, timezone

from app.services import timing

START = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
HOUR = timedelta(hours=1)


def test_status_changes_exactly_at_the_edges():
    tick = timedelta(microseconds=1)
    assert timing.test_status(START, START + HOUR, START - tick) == "upcoming"
    assert timing.test_status(START, START + HOUR, START) == "open"
    assert timing.test_status(START, START + HOUR, START + HOUR - tick) == "open"
    assert timing.test_status(START, START + HOUR, START + HOUR) == "closed"


def test_late_starter_ends_when_the_test_closes():
    closes = START + HOUR
    assert timing.end_of_attempt(START, 30, closes) == START + timedelta(minutes=30)
    assert timing.end_of_attempt(START + timedelta(minutes=45), 30, closes) == closes


def test_attempt_is_running_only_between_start_and_end():
    assert not timing.is_running(None, None, START)
    assert timing.is_running(START, START + HOUR, START)
    assert not timing.is_running(START, START + HOUR, START + HOUR)
