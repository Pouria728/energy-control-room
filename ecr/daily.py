"""The whole morning run: download, clean and test, forecast, check for unusual values, update the public site.

  python -m ecr.daily
"""
import json
import subprocess
import sys
from pathlib import Path

from . import alerts, config, db, forecast, ingest, publish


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
    return {"ok": not problems, "problems": problems, **alerts.summary(problems)}


if __name__ == "__main__":
    outcome = run()
    print(json.dumps(outcome, indent=2, ensure_ascii=False))
    sys.exit(0 if outcome["ok"] else 1)
