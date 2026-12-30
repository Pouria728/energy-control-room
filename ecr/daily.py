"""The whole morning run: download, clean and test, forecast, check for unusual values, update the public site.

  python -m ecr.daily
"""
import json
import subprocess
import sys
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import alerts, config, db, forecast, ingest, publish


MADRID = ZoneInfo("Europe/Madrid")
DUE = time(9)  # the same hour as the schedule in n8n
LAST_RUN = config.ROOT / "logs" / "last_good_run.txt"


def missed(now=None):
    """True when today's run is due and no good run has finished since it became due."""
    now = now or datetime.now(MADRID)
    due = datetime.combine(now.date(), DUE, MADRID)
    try:
        last = datetime.fromisoformat(LAST_RUN.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):  # no record yet
        last = None
    return now >= due and (last is None or last < due)


def record(outcome, now=None):
    """Remember a run that went well and brought in yesterday's data."""
    now = now or datetime.now(MADRID)
    if outcome["ok"] and outcome["date"] == str(now.date() - timedelta(days=1)):
        LAST_RUN.parent.mkdir(exist_ok=True)
        LAST_RUN.write_text(now.isoformat(), encoding="utf-8")


def dbt(*args):
    """Run dbt build and return the names of failed models and tests."""
    exe = Path(sys.executable).with_name("dbt.exe" if sys.platform == "win32" else "dbt")
    project = config.ROOT / "dbt"
    results = project / "target" / "run_results.json"
    results.unlink(missing_ok=True)
    run = subprocess.run([str(exe), "build", "--project-dir", str(project), "--profiles-dir", str(project), *args],
                         capture_output=True, text=True, encoding="utf-8", errors="replace",
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if not results.exists():
        return [f"dbt did not run: {run.stdout[-300:]}"]
    return [f"{r['unique_id'].split('.')[2]}: {r['message']}"
            for r in json.loads(results.read_text(encoding="utf-8"))["results"] if r["status"] in ("fail", "error")]


def run():
    db.setup()
    problems = ingest.run()
    failed = dbt()
    problems += failed
    if not failed:  # never forecast from data that failed its tests
        forecast.live()
        problems += dbt("--select", "hourly_forecast+")
    if not problems:  # the public site only ever gets data that passed
        problems += publish.run()
    outcome = {"ok": not problems, "problems": problems, **alerts.summary(problems)}
    record(outcome)
    return outcome


if __name__ == "__main__":
    outcome = run()
    print(json.dumps(outcome, indent=2, ensure_ascii=False))
    sys.exit(0 if outcome["ok"] else 1)
