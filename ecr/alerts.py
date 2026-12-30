"""Decide whether yesterday was unusual and write a three-line summary.

Price: more than 3 robust standard deviations (median and MAD of the previous 28 days) from normal,
and at least 25 EUR/MWh away. Demand: daily total more than 6% from the forecast, which already
knows about the season, the weather and holidays. A run of unusual days in the same direction is
reported once, on its first day.
"""
import argparse
from statistics import median

from . import db

DEMAND_LIMIT = 0.06
PRICE_LIMIT = 25


def direction(days, index, kind):
    """+1 above normal, -1 below, 0 normal, plus the normal level."""
    _, price, demand, expected, _, _ = days[index]
    if kind == "demand":
        if not expected:
            return 0, None
        gap = demand / expected - 1
        return (0 if abs(gap) <= DEMAND_LIMIT else 1 if gap > 0 else -1), expected
    history = [d[1] for d in days[index - 28:index]]
    normal = median(history)
    spread = 1.4826 * median(abs(h - normal) for h in history)
    gap = price - normal
    return (0 if abs(gap) <= max(3 * spread, PRICE_LIMIT) else 1 if gap > 0 else -1), normal


def evaluate(days, index):
    """days: (date, price, demand, forecast demand, peak, renewable share), oldest first."""
    found = {}
    for kind in ("price", "demand"):
        now, normal = direction(days, index, kind)
        if not now or now == direction(days, index - 1, kind)[0]:
            continue
        side = "above" if now > 0 else "below"
        if kind == "price":
            found[kind] = f"Wholesale price {side} normal: {days[index][1]:.0f} EUR/MWh, usual level {normal:.0f}."
        else:
            found[kind] = f"Demand {side} forecast: {days[index][2] / 1000:.0f} GWh, expected {normal / 1000:.0f}."
    return found


def load_days(con):
    return [tuple(r) for r in con.execute(
        "select s.local_date, s.avg_spot_price_eur_mwh, s.demand_mwh, f.expected, s.peak_demand_mw, "
        "s.renewable_share_pct from report.daily_summary as s left join (select local_date, sum(model_mwh) as "
        "expected from report.hourly_forecast group by local_date) as f on f.local_date = s.local_date "
        "order by s.local_date")]


def summary(problems=()):
    """Message for n8n. Kinds already sent for that day are left out, so a rerun does not repeat them."""
    con = db.connect()
    days = load_days(con)
    day, price, _, _, peak, renewable = days[-1]
    found = evaluate(days, len(days) - 1)
    if problems:
        found["pipeline"] = "Pipeline problem: " + " | ".join(problems)[:400]
    sent = {r[0] for r in con.execute("select kind from ops.alert_log where alert_date = ?", day)}
    con.close()
    new = {k: v for k, v in found.items() if k not in sent}
    lines = [f"{day:%A %d %B %Y}, mainland Spain.",
             " ".join(new.values()) or "Nothing new to report.",
             f"Average wholesale price {price:.0f} EUR/MWh, peak demand {peak / 1000:.1f} GW, renewables {renewable:.0f}% of generation."]
    return {"alert": bool(new), "date": str(day), "kinds": list(new), "text": "\n".join(lines),
            "subject": f"Energy alert {day}: {', '.join(new)}"}


def mark_sent(day, kinds):
    con = db.connect()
    for kind in kinds:
        con.execute("insert into ops.alert_log (alert_date, kind, message) select ?, ?, 'sent' where not exists "
                    "(select 1 from ops.alert_log where alert_date = ? and kind = ?)", day, kind, day, kind)
    con.commit()
    con.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", action="store_true", help="list alerts the rules would have sent in the last year")
    if parser.parse_args().history:
        with db.connect() as connection:
            all_days = load_days(connection)
        hits = [(all_days[i][0], evaluate(all_days, i)) for i in range(len(all_days) - 361, len(all_days))]
        hits = [h for h in hits if h[1]]
        for when, what in hits:
            print(when, " ".join(what.values()))
        print(f"{len(hits)} alert days in the last 361")
    else:
        print(summary()["text"])
