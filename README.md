# Energy control room

- **2.95% error** when forecasting tomorrow's hourly electricity demand in mainland Spain, against 5.09% for "same hour last week". Tested on 8,664 hours of 2026 the model had never seen.
- **756 faulty hours found and corrected** in the grid operator's own data: from November 2024 to November 2026, the API overstated one hour of the night, often by more than half.
- **26,208 hours** of demand since January 2024, extended every morning, with 29 automatic quality tests between the raw data and the dashboard.

![Dashboard layout for the week of 21 December 2026](docs/dashboard_preview.png)

*Layout preview drawn from the report tables. The Power BI version is built from [powerbi/](powerbi/README.md).*

## Model against baseline

| Hours in 2026 | Baseline error | Model error |
|---|---|---|
| All (1 Jan to 27 Dec) | 5.09% | **2.95%** |
| Working days | 4.54% | 2.84% |
| Weekends | 4.94% | 2.96% |
| Regional holidays | 7.32% | 3.82% |
| National holidays | 17.66% | 4.03% |

Error is the mean absolute percentage error (MAPE). The model is LightGBM, trained on 2024 and 2025. The forecast for a day is made the morning before, so it uses demand only up to two days earlier, and the temperature forecast that existed then rather than the temperature measured later.

**Where it does badly**

- The model loses to the baseline on one day in four (25.2%). On those days last week was already a good guess: the baseline averaged 2.5% and the model 3.6%.
- Days after holiday periods. 8 January 2026 was the worst, with an error of 12.0%.
- Sudden changes at the end of summer: 28 to 30 August had errors of 8% to 11%, worse than the baseline.
- Midday hours (3.5% to 3.6% from 12:00 to 15:00) are harder than nights (2.7% to 2.8%). Rooftop solar, which the model does not see, is a likely reason but was not tested.

Full figures: [docs/model_results.json](docs/model_results.json).

## The assistant

Ask "What share of yesterday's power came from wind?" and get a sentence, a chart, and the query that produced it. Claude writes the SQL. The database runs it as a user that can only read the report tables.

**Accuracy: not measured yet.** The 30 questions and their reference answers are in [eval/](eval/questions.json). Three of them cannot be answered from the data, and the right reply is to say so. Running the evaluation needs Claude API access.

## How it works

```
Public APIs ──> raw ──> clean ──> report ──> Power BI, assistant, alerts
              (Python)  (dbt + tests)  ▲
                                       └── forecast (LightGBM)
```

n8n starts the run every morning at 09:00 and sends a three-line Telegram message when the price or demand is unusual, or when a quality test fails. Replayed over 2026, the price and demand rules would have sent 20 messages.

| Part | Where |
|---|---|
| Download, with retries and no duplicates | [ecr/ingest.py](ecr/ingest.py) |
| Clean and report layers, quality tests | [dbt/](dbt/models) |
| What was wrong with the source data | [docs/data_quality.md](docs/data_quality.md) |
| Forecast and backtest | [ecr/forecast.py](ecr/forecast.py) |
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
python -m ecr.service                  # assistant at http://127.0.0.1:8765
```

The assistant and its evaluation call the Claude API: `ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart`. Then run `python -m eval.run_eval`. The default model, Claude Opus 5.6, requires 30-day data retention.

## Data sources

Demand, generation and prices: Red Eléctrica, [REData API](https://www.ree.es/en/datos/apidata). Weather: [Open-Meteo](https://open-meteo.com/), CC BY 4.0. Generation by source is daily because the API does not offer it by hour.
