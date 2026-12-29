"""Forecast tomorrow's hourly demand and compare it with a naive baseline.

  python -m ecr.forecast --backtest   train on 2024-2025, test on 2026, write docs/model_results.json
  python -m ecr.forecast              train on everything, forecast the coming days

Timing rule: a forecast for day D is made on the morning of D-1, when the last complete day is D-2.
Every feature respects that: demand lags start at two days, and temperature is the forecast
issued two days ahead, not the temperature that was later measured.
"""
import argparse
import json
from datetime import timedelta

import holidays
import lightgbm as lgb
import numpy as np
import pandas as pd

from . import config, db

TEST_START = pd.Timestamp("2026-01-01")
VALIDATION_START = pd.Timestamp("2025-07-01")
BLACKOUT = [pd.Timestamp("2025-04-28"), pd.Timestamp("2025-04-29")]
REGIONS = ["AN", "AR", "AS", "CB", "CL", "CM", "CT", "EX", "GA", "MC", "MD", "NC", "PV", "RI", "VC"]
FEATURES = ["hour", "weekday", "day_of_year", "holiday_share", "holiday_share_before", "holiday_share_after",
            "holiday_share_week_ago", "temp", "temp_day_mean", "temp_change_week",
            "lag2", "lag3", "lag7", "lag14", "same_weekday_mean", "level_lag2", "level_lag7"]
PARAMS = dict(objective="l1", learning_rate=0.03, num_leaves=31, min_child_samples=40, subsample=0.8,
              subsample_freq=1, colsample_bytree=0.8, random_state=7, n_jobs=4, verbose=-1)


def load():
    con = db.connect()
    demand = pd.DataFrame.from_records(
        [tuple(r) for r in con.execute("select ts_utc, demand_mwh from clean.demand_hourly")], columns=["ts_utc", "demand"])
    weather = pd.DataFrame.from_records(
        [tuple(r) for r in con.execute("select ts_utc, temperature_forecast_c from clean.weather_hourly")],
        columns=["ts_utc", "temp"])
    con.close()
    return demand, weather


def holiday_share(dates):
    """Share of mainland regions with a public holiday: 1 for national holidays, less for regional ones."""
    years = range(dates.min().year - 1, dates.max().year + 2)
    calendars = [holidays.Spain(subdiv=r, years=years) for r in REGIONS]
    return pd.Series([np.mean([d.date() in c for c in calendars]) for d in dates], index=dates)


def build(demand, weather, days_ahead=0):
    """One row per hour with features and, where known, the actual demand."""
    hours = pd.date_range(demand.ts_utc.min(), demand.ts_utc.max() + timedelta(days=days_ahead), freq="h", name="ts_utc")
    df = pd.DataFrame(index=hours).join(demand.set_index("ts_utc")).join(weather.set_index("ts_utc")).reset_index()
    local = df.ts_utc.dt.tz_localize("UTC").dt.tz_convert(config.TIMEZONE)
    df["ts"] = local
    df["date"] = local.dt.tz_localize(None).dt.normalize()
    df["hour"] = local.dt.hour

    # Lags follow the wall clock, because people do. A date x hour grid handles clock changes:
    # the doubled October hour is averaged and the missing March hour is interpolated.
    grid = df.groupby(["date", "hour"]).demand.mean().unstack().interpolate(axis=1, limit_area="inside")
    temps = df.groupby(["date", "hour"]).temp.mean().unstack().interpolate(axis=1, limit_area="inside")
    key = pd.MultiIndex.from_frame(df[["date", "hour"]])

    def lagged(frame, days):
        return frame.shift(days, freq="D").stack().reindex(key).to_numpy()

    for days in (2, 3, 7, 14):
        df[f"lag{days}"] = lagged(grid, days)
    df["same_weekday_mean"] = np.mean([lagged(grid, d) for d in (7, 14, 21, 28)], axis=0)
    for days in (2, 7):
        df[f"level_lag{days}"] = df.date.map(grid.mean(axis=1).shift(days, freq="D"))
    df["temp_day_mean"] = df.date.map(temps.mean(axis=1))
    df["temp_change_week"] = df.temp - lagged(temps, 7)

    dates = pd.DatetimeIndex(sorted(df.date.unique()))
    padded = pd.date_range(dates[0] - timedelta(days=7), dates[-1] + timedelta(days=1))
    share = holiday_share(padded)
    for name, shift in {"holiday_share": 0, "holiday_share_before": -1, "holiday_share_after": 1,
                        "holiday_share_week_ago": -7}.items():
        df[name] = share.reindex(df.date + timedelta(days=shift)).to_numpy()
    df["weekday"] = df.date.dt.day_of_week
    df["day_of_year"] = df.date.dt.day_of_year
    df["baseline"] = df.lag7
    return df


def usable(df):
    return df[df.demand.notna() & df.same_weekday_mean.notna() & ~df.date.isin(BLACKOUT)]


def fit(train, trees):
    """Learn the ratio to the typical level of that weekday and hour, so growth in demand carries over."""
    model = lgb.LGBMRegressor(n_estimators=trees, **PARAMS)
    model.fit(train[FEATURES], train.demand / train.same_weekday_mean, sample_weight=train.same_weekday_mean)
    return model


def predict(model, rows):
    return model.predict(rows[FEATURES]) * rows.same_weekday_mean.to_numpy()


def mape(actual, forecast):
    return float((100 * (forecast - actual).abs() / actual).mean())


def split(df, start, end=None):
    """Rows to learn from and rows to forecast. The day before `start` is left out of training as well:
    it is not over yet when the first forecast is made."""
    rows = df[(df.date >= start) & (df.date < end)] if end is not None else df[df.date >= start]
    return df[df.date < start - timedelta(days=1)], rows


def choose_trees(df):
    """Pick the number of trees on the second half of 2025, never on the test year."""
    train, valid = split(df, VALIDATION_START, TEST_START)
    model = fit(train, 1500)
    scores = {n: mape(valid.demand, pd.Series(
        model.predict(valid[FEATURES], num_iteration=n) * valid.same_weekday_mean.to_numpy(), valid.index))
        for n in range(100, 1501, 100)}
    return min(scores, key=scores.get), scores


def compare(rows, by=None):
    def pair(g):
        return {"hours": len(g), "baseline_mape": round(mape(g.demand, g.baseline), 2),
                "model_mape": round(mape(g.demand, g.model), 2)}
    return pair(rows) if by is None else {str(k): pair(g) for k, g in rows.groupby(by)}


def store(rows, run_type):
    con = db.connect()
    data = [(t.isoformat(), run_type, float(b), float(m)) for t, b, m in zip(rows.ts, rows.baseline, rows.model)]
    changed = db.upsert(con, "ops.demand_forecast",
                        {"ts": "datetimeoffset(0)", "run_type": "varchar(10)", "baseline_mwh": "float",
                         "model_mwh": "float"}, ["ts", "run_type"], data)
    con.commit()
    con.close()
    return changed


def backtest():
    df = usable(build(*load()))
    trees, scores = choose_trees(df)
    train, test = split(df, TEST_START)
    test = test.copy()
    model = fit(train, trees)
    test["model"] = predict(model, test)
    test["day_type"] = np.select([test.holiday_share >= 0.99, test.holiday_share > 0, test.weekday >= 5],
                                 ["national holiday", "regional holiday", "weekend"], "working day")
    days = test.groupby("date").apply(lambda g: pd.Series(
        {"model": mape(g.demand, g.model), "baseline": mape(g.demand, g.baseline)}), include_groups=False)
    results = {
        "train": [str(train.date.min().date()), str(train.date.max().date())],
        "test": [str(test.date.min().date()), str(test.date.max().date())],
        "trees": trees, "validation_mape": round(scores[trees], 2),
        "overall": compare(test), "by_day_type": compare(test, "day_type"),
        "by_month": compare(test, test.date.dt.strftime("%Y-%m")), "by_hour": compare(test, "hour"),
        "days_model_beats_baseline_pct": round(float((days.model < days.baseline).mean() * 100), 1),
        "worst_days": [{"date": str(d.date()), "model_mape": round(r.model, 2), "baseline_mape": round(r.baseline, 2)}
                       for d, r in days.nlargest(10, "model").iterrows()],
        "top_features": [f for _, f in sorted(zip(model.booster_.feature_importance("gain"), FEATURES), reverse=True)[:6]],
    }
    store(test, "backtest")
    (config.ROOT / "docs" / "model_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


def live():
    """Forecast up to two days after the last loaded day. A stored forecast is never rewritten."""
    results = json.loads((config.ROOT / "docs" / "model_results.json").read_text(encoding="utf-8"))
    df = build(*load(), days_ahead=2)
    model = fit(usable(df), results["trees"])
    con = db.connect()
    done = {r[0] for r in con.execute(
        "select distinct convert(varchar(10), cast(ts as date), 23) from ops.demand_forecast where run_type = 'live'")}
    con.close()
    future = df[df.demand.isna() & ~df.date.dt.strftime("%Y-%m-%d").isin(done)].copy()
    if future.empty:
        return 0
    future["model"] = predict(model, future)
    return store(future, "live")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--backtest", action="store_true")
    if parser.parse_args().backtest:
        print(json.dumps(backtest(), indent=2))
    else:
        print(f"{live()} forecast hours stored")
