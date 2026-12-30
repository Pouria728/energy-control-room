"""The catch-up rule: run when n8n starts late, but never twice and never before 09:00."""
from datetime import datetime

import pytest

from ecr import daily


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=daily.MADRID)


@pytest.fixture(autouse=True)
def separate_record(tmp_path, monkeypatch):
    monkeypatch.setattr(daily, "LAST_RUN", tmp_path / "logs" / "last.txt")


def good(date):
    return {"ok": True, "date": date}


def test_catches_up_once_when_the_computer_was_off_at_nine():
    daily.record(good("2026-12-28"), at("2026-12-29T14:29"))
    assert not daily.missed(at("2026-12-30T03:46"))  # not due yet: the 09:00 schedule is still to come
    assert daily.missed(at("2026-12-30T15:32"))
    daily.record(good("2026-12-29"), at("2026-12-30T15:35"))
    assert not daily.missed(at("2026-12-30T18:00"))
    assert daily.missed(at("2026-12-31T09:00"))


def test_a_run_before_nine_does_not_count_for_the_day():
    daily.record(good("2026-12-29"), at("2026-12-30T03:50"))
    assert daily.missed(at("2026-12-30T15:32"))


@pytest.mark.parametrize("outcome", [{"ok": False, "date": "2026-12-29"}, good("2026-12-28")])
def test_a_failed_run_or_one_without_yesterday_is_tried_again(outcome):
    daily.record(outcome, at("2026-12-30T09:01"))
    assert daily.missed(at("2026-12-30T15:32"))
