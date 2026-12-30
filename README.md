**Try it: [pouria728.github.io/energy-control-room](https://pouria728.github.io/energy-control-room/)**, an interactive site: pick any period, compare forecasts with what happened, and read the assistant's answers.

# Energy control room

[![tests](https://github.com/Pouria728/energy-control-room/actions/workflows/tests.yml/badge.svg)](https://github.com/Pouria728/energy-control-room/actions/workflows/tests.yml)

- **2.93% error** when forecasting tomorrow's hourly electricity demand in mainland Spain, against 5.11% for "same hour last week". Tested on 8,688 hours of 2026 the model had never seen.
- **756 suspicious hours found and adjusted**: from November 2024 to November 2026, one hour of the night looks overstated in the public API, often by more than half. [What we saw, and our evidence](docs/data_quality.md).
- **26,232 hours** of demand since January 2024, extended every morning, with 29 automatic quality tests between the raw data and the dashboard.
- **29 of 30 questions answered correctly** by the assistant that turns plain questions into database queries.

![Power BI dashboard for the week of 21 December 2026](docs/dashboard.png)

*The Power BI report in [powerbi/](powerbi/README.md), captured in Power BI Desktop. Prices in this project are wholesale market prices, not household bills.*

## Model against baseline

| Hours in 2026 | Baseline error | Model error |
|---|---|---|
| All (1 Jan to 28 Dec) | 5.11% | **2.93%** |
| Working days | 4.57% | 2.82% |
| Weekends | 4.94% | 2.92% |
| Regional holidays | 7.32% | 3.85% |
| National holidays | 17.66% | 4.32% |

Error is the mean absolute percentage error (MAPE). The model is LightGBM, trained on 2024 and 2025. The forecast for a day is made the morning before, so it uses demand only up to two days earlier, and the temperature forecast that existed then rather than the temperature measured later. [A test](tests/test_forecast.py) proves it: spoiling all later data, and retraining, leaves the forecast unchanged.

**Why validation error (4.44%) is higher than test error (2.93%).** Validation covers July to December 2025 with a model that had learned from only 17 months; for the test it learned from 23. Tested on 2026, the 17-month model scores 3.4%, so about a third of the gap comes from the extra training data and the rest from a harder period (July 2025 alone: 7.4%).

**Where it does badly**

- The model loses to the baseline on one day in four (25.1%). On those days last week was already a good guess: the baseline averaged 2.5% and the model 3.6%.
- Days after holiday periods. 8 January 2026 had an error of 11.8%.
- Sudden changes at the end of summer: 28 to 30 August had errors of 8% to 12%, worse than the baseline. 29 August was the worst day of the year.
- Midday hours (3.4% to 3.5% from 12:00 to 15:00) are harder than nights (2.7% to 2.8%). Rooftop solar, which the model does not see, is a likely reason but was not tested.

Full figures: [docs/model_results.json](docs/model_results.json).

## The assistant

Ask "What share of yesterday's power came from wind?" and get a sentence, a chart, and the query that produced it. Claude writes the SQL. The database runs it as a user that can only read the report tables.

**Accuracy: 29 of 30 questions (96.7%)**, measured on 29 December 2026 with Claude Haiku 5.5, in one run. [All answers and queries](eval/results.json) are kept.

- **The miss:** asked how the average price changed from 2024 to 2025, it returned both yearly averages but not the difference. The scoring is strict, so this counts as wrong.
- **Three trick questions** cannot be answered from the data, such as next week's price. It declined all three.
- **Limits of this test:** 30 [questions](eval/questions.json) written by the project's author is a small sample, and it checks the query's result, not the wording of the sentence built from it.

## How it works

```
Public APIs ──> raw ──> clean ──> report ──> Power BI, assistant, alerts
              (Python)  (dbt + tests)  ▲
                                       └── forecast (LightGBM)
```

n8n starts the run every morning at 09:00, or as soon as it is started later that day, and sends a three-line Telegram message when the price or demand is unusual, or when a quality test fails. Replayed over 2026, the price and demand rules would have sent 20 messages.

| Part | Where |
|---|---|
| Download, with retries and no duplicates | [ecr/ingest.py](ecr/ingest.py) |
| Clean and report layers, quality tests | [dbt/](dbt/models) |
| What we saw in the source data | [docs/data_quality.md](docs/data_quality.md) |
| Forecast and backtest | [ecr/forecast.py](ecr/forecast.py) |
| Leak, error and correction tests | [tests/test_forecast.py](tests/test_forecast.py), [dbt/models/unit_tests.yml](dbt/models/unit_tests.yml) |
| Power BI report | [powerbi/](powerbi/README.md) |
| Assistant and its safety tests | [ecr/assistant.py](ecr/assistant.py), [tests/](tests/test_assistant_safety.py) |
| Alert rules | [ecr/alerts.py](ecr/alerts.py) |
| n8n workflow | [n8n/](n8n/README.md) |
| One-page market note | [docs/week_2026-12-21.md](docs/week_2026-12-21.md) |

## Run it

Needs Windows or Linux, Python 3.12, SQL Server 2022 and ODBC Driver 17. On Windows, keep the folder path short.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env                 # then set ECR_TOKEN to a long random text
python -m ecr.ingest --backfill
dbt build --project-dir dbt --profiles-dir dbt
python -m ecr.forecast --backtest
python -m ecr.daily                    # the full morning run
python -m ecr.service                  # the site with live data and a working assistant, http://127.0.0.1:8765
python -m ecr.export                   # refresh the data the public site shows; the daily run does it when ECR_PUBLISH=1
```

The assistant and its evaluation call the Claude API: `ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart`. Then run `python -m eval.run_eval`. The default model is Claude Haiku 5.5, the cheapest current one; set `ECR_MODEL` to try another.

## Tests

Every push runs the whole pipeline on GitHub against an empty SQL Server filled with [made-up data](tests/sample_data.py): dbt build, backtest, Python tests and the public page. To run it locally, use a separate database:

```powershell
$env:ECR_SQL_DATABASE = "ecr_test"
python -m tests.sample_data
dbt build --project-dir dbt --profiles-dir dbt
python -m pytest
```

Without SQL Server, `python -m pytest` still runs the leak, error and query-parser tests, and skips the ones that need a database.

## Licence

The code is under the [MIT licence](LICENSE). The data belongs to its sources. The site is built with [Tabler](https://github.com/tabler/tabler) and Tabler Icons (MIT) and [Apache ECharts](https://github.com/apache/echarts) (Apache-2.0).

## Data sources

Demand, generation and prices: Red Eléctrica, [REData API](https://www.ree.es/en/datos/apidata). Weather: [Open-Meteo](https://open-meteo.com/), CC BY 4.0. Generation by source is daily because the API does not offer it by hour.
