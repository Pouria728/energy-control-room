import json
import runpy

from ecr import config, db, export

BUILD = runpy.run_path(str(config.ROOT / "site" / "build.py"))


def check(data):
    days = len(data["days"])
    assert days and data["days"] == sorted(data["days"])
    for name in ("demand", "price", "temperature"):
        assert len(data[name]) == days
    assert all(len(d) == len(p) and len(d) in (23, 24, 25) for d, p in zip(data["demand"], data["price"]))
    assert all(len(values) == days for values in data["generation"].values())
    assert all(len(f["model"]) == len(f["baseline"]) in (23, 24, 25) for f in data["forecast"].values())


def test_public_site_builds_from_the_repository_alone():
    BUILD["main"]()
    page = (config.ROOT / "_site" / "index.html").read_text(encoding="utf-8")
    data = json.loads((config.ROOT / "_site" / "data.json").read_text(encoding="utf-8"))
    assert "<!--" not in page
    check(data)
    assert data["live"] is False and data["model"]["overall"] and data["answers"]["items"]


def test_exported_figures_match_the_daily_report(database):
    data = export.data()
    check(data)
    con = db.connect()
    rows = con.execute("select local_date, demand_mwh, generation_mwh from report.daily_summary").fetchall()
    con.close()
    position = {day: i for i, day in enumerate(data["days"])}
    assert len(rows) == len(position)
    for day, demand, generation in rows:
        i = position[str(day)]
        assert abs(sum(data["demand"][i]) - float(demand)) < 25  # each hour is rounded to 1 MWh
        assert abs(sum(v[i] for v in data["generation"].values()) - float(generation) / 1000) < 1
