"""The forecast uses only what was known when it was made, and its error is computed correctly.

A forecast for day D is made on the morning of D-1. Known then: demand up to the end of D-2, and the
temperature forecast issued two days ahead. Each leak test spoils everything later and requires the
forecast to stay exactly the same, with the model retrained on the spoiled data too.
"""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from ecr import db, forecast, ingest
from tests.sample_data import hourly

# A normal day, both clock changes, a national holiday, and the first day of the test year.
DAYS = ["2025-06-18", "2025-03-30", "2025-10-26", "2025-12-25", "2026-01-01"]


@pytest.fixture(scope="module")
def data():
    df = hourly(end=date(2026, 1, 31))
    utc = df.ts.dt.tz_convert("UTC").dt.tz_localize(None)
    return (pd.DataFrame({"ts_utc": utc, "demand": df.demand}), pd.DataFrame({"ts_utc": utc, "temp": df.temp}),
            df.ts.dt.tz_localize(None).dt.normalize())


def forecast_for(day, demand, weather):
    df = forecast.build(demand, weather)
    train, rows = forecast.split(forecast.usable(df), day, day + pd.Timedelta(days=1))
    assert len(rows) in (23, 24, 25)
    return forecast.predict(forecast.fit(train, 40), rows)


def spoiled(frame, column, rows):
    out = frame.copy()
    out.loc[rows, column] = out.loc[rows, column] * 3 + 1000
    return out


@pytest.mark.parametrize("day", DAYS)
def test_later_data_cannot_change_the_forecast(data, day):
    demand, weather, dates = data
    day = pd.Timestamp(day)
    honest = forecast_for(day, demand, weather)
    changed = forecast_for(day, spoiled(demand, "demand", dates >= day - pd.Timedelta(days=1)),
                           spoiled(weather, "temp", dates > day))
    np.testing.assert_array_equal(honest, changed)


@pytest.mark.parametrize("day", DAYS)
def test_the_check_would_notice_a_leak(data, day):
    """Spoiling the last day that is allowed does change the forecast, so the test above can fail."""
    demand, weather, dates = data
    day = pd.Timestamp(day)
    honest = forecast_for(day, demand, weather)
    two_days_before = dates == day - pd.Timedelta(days=2)
    assert not np.allclose(honest, forecast_for(day, spoiled(demand, "demand", two_days_before), weather))
    assert not np.allclose(honest, forecast_for(day, demand, spoiled(weather, "temp", dates == day)))


def test_model_reads_the_temperature_forecast_not_the_measurement(monkeypatch):
    queries = []

    class Connection:
        def execute(self, sql):
            queries.append(sql)
            return []

        def close(self):
            pass

    monkeypatch.setattr(db, "connect", Connection)
    forecast.load()
    weather = next(q for q in queries if "weather" in q)
    assert weather == "select ts_utc, temperature_forecast_c from clean.weather_hourly"


def test_stored_temperature_forecast_is_the_one_issued_two_days_before(monkeypatch):
    asked = {}

    def fetch(url, params):
        asked.update(params)
        block = {"hourly": {"time": ["2025-06-18T10:00"], "temperature_2m": [99.0], "temperature_2m_previous_day2": [21.0]}}
        return [block] * 5

    monkeypatch.setattr(ingest, "fetch", fetch)
    rows = ingest.get_weather(date(2025, 6, 18), date(2025, 6, 18))
    names = list(ingest.SOURCES["weather"][2])
    assert dict(zip(names, rows[0]))["temperature_forecast_c"] == 21.0
    assert "temperature_2m_previous_day2" in asked["hourly"]


def test_error_is_the_mean_of_hourly_percentages():
    # 10% over, 10% under, 50% over: signs do not cancel, and big hours do not weigh more than small ones.
    actual, predicted = pd.Series([100.0, 1000.0, 10.0]), pd.Series([110.0, 900.0, 15.0])
    assert forecast.mape(actual, predicted) == pytest.approx((10 + 10 + 50) / 3)
    assert forecast.mape(actual, actual) == 0


def test_comparison_scores_each_forecast_and_group_separately():
    rows = pd.DataFrame({"demand": [100.0, 100.0], "baseline": [120.0, 100.0], "model": [105.0, 99.0], "kind": ["a", "b"]})
    assert forecast.compare(rows) == {"hours": 2, "baseline_mape": 10.0, "model_mape": 3.0}
    assert forecast.compare(rows, "kind")["b"] == {"hours": 1, "baseline_mape": 0.0, "model_mape": 1.0}
