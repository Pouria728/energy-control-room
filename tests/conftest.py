import os

import pytest

from ecr import config, db


@pytest.fixture(scope="session")
def database():
    """For tests that need SQL Server. Without one they are skipped, except on GitHub, where it must be there."""
    try:
        db.connect().close()
    except db.pyodbc.Error as exc:
        if os.getenv("CI"):
            raise
        pytest.skip(f"needs SQL Server: cannot open {config.DATABASE} on {config.SERVER} ({exc.args[0]}). "
                    "See 'Run it' in README.md.")
