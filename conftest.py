"""Pytest fixtures. Redirects the SQLite DB to an isolated temp file so test
runs never write to the production database (crypto_pulse.db)."""

import os
import tempfile

import pytest

# Must be set BEFORE crypto_pulse.db.database is imported, because DB_PATH is
# resolved at module import time. pytest imports this file before test modules.
_TMP_DB_DIR = tempfile.mkdtemp(prefix="crypto_pulse_test_")
os.environ["CRYPTO_PULSE_DB"] = os.path.join(_TMP_DB_DIR, "test.db")

from crypto_pulse.db.database import init_db  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _isolated_db():
    """Provision the isolated test DB once per session."""
    init_db()
    yield
