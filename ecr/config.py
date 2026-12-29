"""Settings. Every value can be overridden by an environment variable or .env."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_env():
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


_load_env()

SERVER = os.getenv("ECR_SQL_SERVER", "localhost")
DATABASE = os.getenv("ECR_SQL_DATABASE", "EnergyControlRoom")
USER = os.getenv("ECR_SQL_USER", "")  # empty: sign in with the Windows account
PASSWORD = os.getenv("ECR_SQL_PASSWORD", "")
DRIVER = os.getenv("ECR_SQL_DRIVER", "ODBC Driver 17 for SQL Server")
HISTORY_START = os.getenv("ECR_HISTORY_START", "2024-01-01")
RELOAD_DAYS = int(os.getenv("ECR_RELOAD_DAYS", "7"))
TIMEZONE = "Europe/Madrid"

# Five large demand centres; the model uses their plain average.
CITIES = {
    "Madrid": (40.42, -3.70),
    "Barcelona": (41.39, 2.17),
    "Valencia": (39.47, -0.38),
    "Sevilla": (37.39, -5.99),
    "Bilbao": (43.26, -2.93),
}
