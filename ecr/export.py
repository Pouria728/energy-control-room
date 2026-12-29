"""The data behind the website, as one compact object.

  python -m ecr.export              writes docs/site_data.json, which the public site shows
  python -m ecr.export --answers    also asks the assistant the example questions again (needs the Claude API)

The local service builds the same object from the database on every visit, so it is always up to date.
"""
import json
import sys
from datetime import date

from . import config, db

DATA = config.ROOT / "docs" / "site_data.json"
ANSWERS = config.ROOT / "docs" / "site_answers.json"
EXAMPLE_DAY = "2024-11-08"  # the corrected hour shown on the site
QUESTIONS = [
    "At which hours of the day was power cheapest in 2026, on average?",
    "How did the average price change month by month in 2026?",
    "How much electricity did wind, solar, nuclear and gas each produce in 2026?",
    "What were the five most expensive days of 2026?",
    "What happened to demand hour by hour on 28 April 2025, the day of the blackout?",
    "How big was the forecast error in each month of 2026, for the model and for the baseline?",
    "¿Qué día de 2026 tuvo la mayor cuota de energía eólica?",
    "What will the price be next week?",
]


def by_day(rows, *digits):
    """Rows of (day, value, value, ...) in time order -> {day: [[values], [values], ...]}."""
    days = {}
    for day, *values in rows:
        lists = days.setdefault(str(day), [[] for _ in digits])
        for target, value, places in zip(lists, values, digits):
            target.append(None if value is None else round(float(value), places) if places else round(float(value)))
    return days


def data():
    con = db.connect()
    try:
        market = by_day(con.execute("select local_date, demand_mwh, spot_price_eur_mwh, temperature_c "
                                    "from report.hourly_market order by ts_utc"), 0, 1, 1)
        days = list(market)
        groups, mix = {}, con.execute("select local_date, source_group, sum(generation_mwh) / 1000 "
                                      "from report.daily_generation group by local_date, source_group")
        for day, group, gwh in mix:
            groups.setdefault(group, {})[str(day)] = round(float(gwh), 1)
        forecast = by_day(con.execute("select local_date, model_mwh, baseline_mwh "
                                      "from report.hourly_forecast order by ts_utc"), 0, 0)
        example = by_day(con.execute("select local_date, reported_mwh, demand_mwh from clean.demand_hourly "
                                     "where local_date = ? order by ts_utc", EXAMPLE_DAY), 0, 0)
    finally:
        con.close()

    def mean(values):
        known = [v for v in values if v is not None]
        return round(sum(known) / len(known), 1) if known else None

    return {
        "days": days,
        "demand": [market[d][0] for d in days],                 # MWh per hour, which equals average MW
        "price": [market[d][1] for d in days],                  # EUR per MWh, per hour
        "temperature": [mean(market[d][2]) for d in days],      # daily mean, degrees C
        "generation": {g: [v.get(d, 0) for d in days] for g, v in sorted(groups.items())},  # GWh per day
        "forecast": {d: {"model": m, "baseline": b} for d, (m, b) in forecast.items()},
        "example": {"day": d, "reported": r, "used": u} if (d := next(iter(example), None)) and
                   (r := example[d][0]) and (u := example[d][1]) else None,
    }


def answers():
    from . import assistant
    keep = ("answer", "sql", "chart", "columns", "rows")
    items = []
    for question in QUESTIONS:
        result = assistant.ask(question)
        items.append({"question": question, **{k: result[k] for k in keep}})
    return {"asked": str(date.today()), "model": assistant.MODEL, "items": items}


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str) + "\n",
                    encoding="utf-8", newline="\n")
    print(f"{path.name}: {path.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    write(DATA, data())
    if "--answers" in sys.argv:
        write(ANSWERS, answers())
