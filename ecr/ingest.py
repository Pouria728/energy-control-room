"""Download demand, generation, price and weather into the raw layer.

  python -m ecr.ingest --backfill     whole history, once
  python -m ecr.ingest                yesterday, plus the last days again to pick up revisions
"""
import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

from . import config, db

REE = "https://apidatos.ree.es/es/datos/"
WEATHER = "https://previous-runs-api.open-meteo.com/v1/forecast"
PENINSULA = {"geo_trunc": "electric_system", "geo_limit": "peninsular", "geo_ids": "8741"}


def fetch(url, params, attempts=5):
    """GET with retries and growing waits. Gives up at once on errors a retry cannot fix."""
    for attempt in range(1, attempts + 1):
        try:
            r = requests.get(url, params=params, timeout=60, headers={"User-Agent": "energy-control-room"})
            if r.status_code < 400:
                return r.json()
            error = f"HTTP {r.status_code}: {r.text[:200]}"
            # REE reports "not available right now" as a 400, so 400 is retried too.
            if r.status_code in (401, 403, 404):
                raise RuntimeError(error)
        except (requests.RequestException, ValueError) as exc:
            error = repr(exc)
        if attempt < attempts:
            time.sleep(2**attempt)
    raise RuntimeError(f"gave up after {attempts} attempts: {error}")


def ree(path, start, end, trunc, **extra):
    data = fetch(REE + path, {
        "start_date": f"{start}T00:00", "end_date": f"{end}T23:59", "time_trunc": trunc, **extra})
    return data["included"]


def get_demand(start, end):
    series = ree("demanda/evolucion", start, end, "hour", **PENINSULA)
    return [(v["datetime"], v["value"]) for v in series[0]["attributes"]["values"]]


def get_generation(start, end):
    return [(v["datetime"], s["id"], s["type"], s["attributes"]["type"], v["value"])
            for s in ree("generacion/estructura-generacion", start, end, "day", **PENINSULA)
            for v in s["attributes"]["values"]]


def get_price(start, end):
    return [(v["datetime"], s["id"], s["type"], v["value"])
            for s in ree("mercados/precios-mercados-tiempo-real", start, end, "hour")
            for v in s["attributes"]["values"]]


def get_weather(start, end):
    """Actual temperature and the forecast issued two days earlier, including for tomorrow."""
    now = datetime.now(timezone.utc)
    data = fetch(WEATHER, {
        "latitude": ",".join(str(c[0]) for c in config.CITIES.values()),
        "longitude": ",".join(str(c[1]) for c in config.CITIES.values()),
        "start_date": start - timedelta(days=1), "end_date": end + timedelta(days=2),
        "hourly": "temperature_2m,temperature_2m_previous_day2", "timezone": "UTC"})
    rows = []
    for city, block in zip(config.CITIES, data):
        h = block["hourly"]
        for t, actual, forecast in zip(h["time"], h["temperature_2m"], h["temperature_2m_previous_day2"]):
            past = datetime.fromisoformat(t).replace(tzinfo=timezone.utc) < now
            rows.append((t + ":00+00:00", city, actual if past else None, forecast))
    return rows


TS = "datetimeoffset(0)"
SOURCES = {
    # name: (download, table, columns, key, days per request)
    "demand": (get_demand, "raw.demand", {"ts": TS, "value_mwh": "float"}, ["ts"], 28),
    "generation": (get_generation, "raw.generation",
                   {"ts": TS, "technology_id": "varchar(20)", "technology": "nvarchar(80)",
                    "technology_type": "nvarchar(40)", "value_mwh": "float"}, ["ts", "technology_id"], 300),
    "price": (get_price, "raw.price",
              {"ts": TS, "series_id": "varchar(20)", "series": "nvarchar(80)", "value_eur_mwh": "float"},
              ["ts", "series_id"], 28),
    "weather": (get_weather, "raw.weather",
                {"ts": TS, "city": "varchar(40)", "temperature_c": "float", "temperature_forecast_c": "float"},
                ["ts", "city"], 90),
}


def yesterday():
    return datetime.now(ZoneInfo(config.TIMEZONE)).date() - timedelta(days=1)


def windows(start, end, size):
    while start <= end:
        stop = min(start + timedelta(days=size - 1), end)
        yield start, stop
        start = stop + timedelta(days=1)


def first_day_needed(con, table):
    """Reload the last days, or start earlier if previous runs failed and left a hole at the end."""
    last = con.execute(f"select cast(max(ts) as date) from {table} where cast(ts as date) <= ?",
                       yesterday()).fetchval()
    if last is None:
        return date.fromisoformat(config.HISTORY_START)
    return min(last, yesterday() - timedelta(days=config.RELOAD_DAYS - 1))


def log(con, source, start, end, status, changed=None, error=None):
    con.execute("insert into ops.load_log (source, window_start, window_end, status, rows_changed, error) "
                "values (?,?,?,?,?,?)", source, start, end, status, changed, error and error[:1000])
    con.commit()


def run(backfill=False):
    """Load every source. One failing source does not stop the others. Returns the failures."""
    failures = []
    con = db.connect()
    jobs = []
    for name, spec in SOURCES.items():
        start = date.fromisoformat(config.HISTORY_START) if backfill else first_day_needed(con, spec[1])
        jobs += [(name, a, b) for a, b in windows(start, yesterday(), spec[4])]
    with ThreadPoolExecutor(4) as pool:
        futures = [(name, a, b, pool.submit(SOURCES[name][0], a, b)) for name, a, b in jobs]
        for name, a, b, future in futures:
            _, table, columns, keys, _ = SOURCES[name]
            try:
                changed = db.upsert(con, table, columns, keys, future.result())
                con.commit()
                log(con, name, a, b, "ok", changed)
                print(f"{name:<11}{a} to {b}: {changed} rows new or changed", flush=True)
            except Exception as exc:
                con.rollback()
                log(con, name, a, b, "failed", error=str(exc))
                failures.append(f"{name} {a} to {b}: {exc}")
                print(f"{name:<11}{a} to {b}: FAILED {exc}", flush=True)
    con.close()
    return failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--backfill", action="store_true")
    db.setup()
    sys.exit(1 if run(parser.parse_args().backfill) else 0)
