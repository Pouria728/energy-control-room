"""Retries, isolation of failures, and no duplicates."""
from datetime import date

import pytest

from ecr import db, ingest


class Reply:
    def __init__(self, status, body=None):
        self.status_code, self.body, self.text = status, body, "error"

    def json(self):
        return self.body


def test_fetch_retries_then_succeeds(monkeypatch):
    replies = iter([Reply(500), Reply(400), Reply(200, {"ok": 1})])
    monkeypatch.setattr(ingest.requests, "get", lambda *a, **k: next(replies))
    monkeypatch.setattr(ingest.time, "sleep", lambda s: None)
    assert ingest.fetch("x", {}) == {"ok": 1}


def test_fetch_gives_up_and_says_why(monkeypatch):
    monkeypatch.setattr(ingest.requests, "get", lambda *a, **k: Reply(503))
    monkeypatch.setattr(ingest.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError, match="503"):
        ingest.fetch("x", {})


def test_windows_cover_every_day_once():
    parts = list(ingest.windows(date(2024, 1, 1), date(2024, 3, 5), 28))
    assert parts[0][0] == date(2024, 1, 1) and parts[-1][1] == date(2024, 3, 5)
    assert all((b[0] - a[1]).days == 1 for a, b in zip(parts, parts[1:]))


def test_upsert_twice_keeps_one_row_and_both_october_hours(database):
    con = db.connect()
    try:
        con.execute("create table #t (ts datetimeoffset(0) primary key, value_mwh float, updated_at datetime2(0))")
        rows = [("2024-10-27T02:00:00+02:00", 1.0), ("2024-10-27T02:00:00+01:00", 2.0)]
        columns = {"ts": "datetimeoffset(0)", "value_mwh": "float"}
        assert db.upsert(con, "#t", columns, ["ts"], rows) == 2
        assert db.upsert(con, "#t", columns, ["ts"], rows) == 0
        assert db.upsert(con, "#t", columns, ["ts"], [(rows[0][0], 5.0)]) == 1
        assert tuple(con.execute("select count(*), sum(value_mwh) from #t").fetchone()) == (2, 7.0)
    finally:
        con.rollback()
        con.close()
