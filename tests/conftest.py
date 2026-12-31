import os
import tempfile
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///" + (Path(tempfile.mkdtemp()) / "test.db").as_posix()
os.environ["BCRYPT_ROUNDS"] = "4"
# the tests send many requests at the same moment; on a slow machine they must wait for their turn, not get 503.
# (The limit and the 503 have their own tests in test_admission.py, with their own values.)
os.environ["MAX_QUEUE_WAIT_SECONDS"] = "60"
os.environ["MAX_PASSWORD_QUEUE_WAIT_SECONDS"] = "60"
os.environ["JWT_SECRET"] = "test-secret-key-only-for-unit-tests-123456"
os.environ.pop("S2_BASE_URL", None)  # a relay to a real S2 must never start in the tests

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database import engine
from main import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM idempotency_keys"))
        conn.execute(text("DELETE FROM outbox"))
        conn.execute(text("DELETE FROM audit_log"))
        conn.execute(text("DELETE FROM login_attempts"))
        conn.execute(text("DELETE FROM s2_pending"))
        conn.execute(text("DELETE FROM used_refresh_tokens"))
        conn.execute(text("DELETE FROM accounts"))  # accounts point to users: delete them first
        conn.execute(text("DELETE FROM users"))


@pytest.fixture(autouse=True)
def no_waiting_between_tries(monkeypatch):
    """The S2 client waits a little between two tries (backoff); the tests do not need to wait."""
    monkeypatch.setattr("app.clients.s2_client._pause", lambda seconds: None)
