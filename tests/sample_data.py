"""Fill an empty test database with made-up data, so the whole pipeline can run without the public APIs.

  ECR_SQL_DATABASE=ecr_test python -m tests.sample_data

It covers every day from 2024 to yesterday, clock changes included, and copies one flaw of the real
source: the 00:00 UTC hour is overstated from November 2024 to November 2026. The figures mean nothing.
"""
import csv
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

from ecr import config, db, ingest


def hourly(start=date(2024, 1, 1), end=None):
    """Local-time hours with demand and temperature that follow the clock, the week and the season."""
    end = end or ingest.yesterday()
    ts = pd.date_range(start, end + timedelta(days=1), freq="h", tz=config.TIMEZONE, inclusive="left")
    rng = np.random.default_rng(1)
    season = np.cos(2 * np.pi * (ts.day_of_year.to_numpy() - 20) / 365)
    hour = ts.hour.to_numpy()
    temp = 15 - 9 * season + 5 * np.sin(2 * np.pi * (hour - 9) / 24) + rng.normal(0, 1, len(ts))
    demand = (26000 + 2500 * season + 4000 * np.sin(2 * np.pi * (hour - 8) / 24)
              - 1800 * (ts.day_of_week.to_numpy() >= 5) + rng.normal(0, 200, len(ts)))
    return pd.DataFrame({"ts": ts, "demand": demand, "temp": temp})


def main():
    db.setup()
    con = db.connect()
    if con.execute("select count(*) from raw.demand").fetchval():
        raise SystemExit(f"{config.DATABASE} already holds data. Sample data goes into an empty database only.")
    df = hourly()
    stamps = [t.isoformat() for t in df.ts]
    utc = df.ts.dt.tz_convert("UTC")
    flawed = (utc.dt.hour == 0) & (utc >= "2024-11-01") & (utc < "2026-12-01")
    price = 70 + 25 * np.sin(np.arange(len(df)) / 5)
    technologies = [r["technology_id"] for r in csv.DictReader(
        (config.ROOT / "dbt" / "seeds" / "technology.csv").open(encoding="utf-8"))]
    midnights = [t.isoformat() for t in df.ts[df.ts.dt.hour == 0]]
    ahead = [datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(hours=h)
             for h in range(-48, 72)]
    known = set(utc)
    rows = {
        "demand": list(zip(stamps, np.where(flawed, 1.6 * df.demand, df.demand).tolist())),
        "price": [(t, s, s, p) for s in ("600", "1001") for t, p in zip(stamps, price.tolist())],
        "weather": [(t, "Madrid", v, v + 0.5) for t, v in zip(stamps, df.temp.tolist())]
                   + [(t.isoformat(), "Madrid", None, 12.0) for t in ahead if pd.Timestamp(t) not in known],
        "generation": [(t, k, k, "", 40000.0 + 100 * i) for t in midnights for i, k in enumerate(technologies)]
                      + [(t, "10296", "total", "", sum(40000.0 + 100 * i for i in range(len(technologies))))
                         for t in midnights],
    }
    for name, data in rows.items():
        _, table, columns, keys, _ = ingest.SOURCES[name]
        print(name, db.upsert(con, table, columns, keys, data))
    con.commit()
    con.close()


if __name__ == "__main__":
    main()
