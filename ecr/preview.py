"""Draw the dashboard layout from the report tables: docs/dashboard_preview.png and .pdf."""
from datetime import timedelta

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from . import config, db

INK, SOFT, GRID = "#191919", "#666666", "#e4e4e4"
GROUPS = {"Wind": "#257de0", "Solar": "#f47230", "Hydro": "#00b894", "Nuclear": "#f2a600", "Gas": "#ee7fac", "Other": "#8a8a8a"}


def query(sql, *args):
    with db.connect() as con:
        return [tuple(r) for r in con.execute(sql, *args)]


def week(start):
    end = start + timedelta(days=6)
    price, peak = query("select avg(spot_price_eur_mwh), max(demand_mwh) / 1000 from report.hourly_market "
                        "where local_date between ? and ?", start, end)[0]
    share = query("select 100 * sum(case when is_renewable = 1 then generation_mwh end) / sum(generation_mwh) "
                  "from report.daily_generation where local_date between ? and ?", start, end)[0][0]
    return share, price, peak


def main():
    plt.rcParams.update({"font.family": "Segoe UI", "text.color": INK, "axes.edgecolor": GRID,
                         "xtick.color": SOFT, "ytick.color": SOFT, "font.size": 11})
    last = query("select max(local_date) from report.daily_summary")[0][0]
    start = last - timedelta(days=(last.weekday() + 1) % 7 + 6)  # latest complete Monday-Sunday week
    end = start + timedelta(days=6)
    now, before = week(start), week(start - timedelta(days=7))
    error, = query("select model_error_pct from report.daily_forecast_error where local_date = ?", last)[0]
    demand = query("select local_date, sum(actual_mwh) / 1000, sum(model_mwh) / 1000 from report.hourly_forecast "
                   "where local_date between ? and ? group by local_date order by 1", end - timedelta(days=27), end)
    mix = query("select local_date, source_group, sum(generation_mwh) / 1000 from report.daily_generation "
                "where local_date between ? and ? group by local_date, source_group", end - timedelta(days=13), end)

    fig = plt.figure(figsize=(13.3, 7.5), facecolor="white")
    fig.text(0.05, 0.93, "Electricity in mainland Spain", fontsize=20, fontweight="semibold")
    fig.text(0.05, 0.893, f"{start:%d %B} to {end:%d %B %Y}", fontsize=12, color=SOFT)
    cards = [("Renewable share", f"{now[0]:.1f}%", f"week before {before[0]:.1f}%"),
             ("Average price", f"{now[1]:.0f} €/MWh", f"week before {before[1]:.0f}"),
             ("Peak demand", f"{now[2]:.1f} GW", f"week before {before[2]:.1f}"),
             ("Forecast error, last day", f"{error:.1f}%", f"{last:%A %d %B}")]
    for i, (name, value, note) in enumerate(cards):
        x = 0.05 + i * 0.235
        fig.text(x, 0.815, name, color=SOFT, fontsize=12)
        fig.text(x, 0.745, value, fontsize=26, fontweight="semibold")
        fig.text(x, 0.71, note, color=SOFT, fontsize=11)

    ax = fig.add_axes([0.05, 0.09, 0.4, 0.5])
    days = [d[0] for d in demand]
    ax.plot(days, [d[1] for d in demand], color="#257de0", lw=2, label="Actual")
    ax.plot(days, [d[2] for d in demand], color="#f47230", lw=2, ls=(0, (4, 2)), label="Forecast")
    ax.set_title("Daily demand and forecast, GWh, last four weeks", loc="left", fontsize=12, pad=30)
    ax.legend(frameon=False, ncol=2, loc="lower left", bbox_to_anchor=(-0.02, 1.0), labelcolor=SOFT)
    ax.set_xticks(days[::7], [f"{d:%d %b}" for d in days[::7]])

    ax2 = fig.add_axes([0.53, 0.09, 0.42, 0.5])
    mix_days = sorted({m[0] for m in mix})
    base = [0.0] * len(mix_days)
    for group, colour in GROUPS.items():
        values = [sum(m[2] for m in mix if m[0] == d and (m[1] == group or group == "Other" and m[1] not in GROUPS))
                  for d in mix_days]
        ax2.bar(range(len(mix_days)), values, bottom=base, color=colour, width=0.72, edgecolor="white", linewidth=1.5, label=group)
        base = [b + v for b, v in zip(base, values)]
    ax2.set_title("Generation by source, GWh per day, last two weeks", loc="left", fontsize=12, pad=30)
    ax2.legend(frameon=False, ncol=6, loc="lower left", bbox_to_anchor=(-0.02, 1.0), labelcolor=SOFT,
               handlelength=0.9, columnspacing=1.2, handletextpad=0.5)
    ax2.set_xticks(range(0, len(mix_days), 2), [f"{d:%d %b}" for d in mix_days[::2]])
    for a in (ax, ax2):
        a.grid(axis="y", color=GRID, lw=0.8)
        a.set_axisbelow(True)
        a.spines[["top", "right", "left"]].set_visible(False)
        a.tick_params(length=0)
    for kind in ("png", "pdf"):
        fig.savefig(config.ROOT / "docs" / f"dashboard_preview.{kind}", dpi=130)


if __name__ == "__main__":
    main()
