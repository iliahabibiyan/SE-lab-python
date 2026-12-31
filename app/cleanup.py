"""Removes rows that are only needed for a while: old Idempotency-Keys and old login attempts of unknown codes.

A key protects the repetition of one request; after IDEMPOTENCY_KEY_HOURS (default 24) nobody repeats it any more.
"""

import json
import logging
import os
import threading
from datetime import datetime, timedelta

from sqlalchemy import delete

from app.database import SessionLocal
from app.models import IdempotencyKey, LoginAttempt, OutboxEvent, UsedRefreshToken
from app.utils import utcnow

logger = logging.getLogger("labbank")

IDEMPOTENCY_KEY_HOURS = int(os.getenv("IDEMPOTENCY_KEY_HOURS") or 24)
LOGIN_ATTEMPT_HOURS = 24  # much longer than the lock itself
OUTBOX_KEEP_DAYS = int(os.getenv("OUTBOX_KEEP_DAYS") or 7)  # published events are kept this long, for questions
FIRST_RUN_AFTER_SECONDS = 60
INTERVAL_SECONDS = 3600


def purge_old_rows(session_factory, now: datetime | None = None) -> tuple[int, int]:
    """Delete the old rows. Returns how many keys and how many login attempts were removed."""
    now = now or utcnow()
    with session_factory() as db:
        keys = db.execute(
            delete(IdempotencyKey).where(IdempotencyKey.created_at < now - timedelta(hours=IDEMPOTENCY_KEY_HOURS))
        ).rowcount
        attempts = db.execute(
            delete(LoginAttempt).where(LoginAttempt.updated_at < now - timedelta(hours=LOGIN_ATTEMPT_HOURS))
        ).rowcount
        db.execute(
            delete(OutboxEvent).where(OutboxEvent.published_at < now - timedelta(days=OUTBOX_KEEP_DAYS))
        )  # an event that was not published has no published_at and stays
        db.execute(delete(UsedRefreshToken).where(UsedRefreshToken.expires_at < now))  # an expired token is refused
        db.commit()
    return keys, attempts


class Cleaner:
    """A thread that runs purge_old_rows once an hour."""

    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="cleaner", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5)

    def _loop(self) -> None:
        wait = FIRST_RUN_AFTER_SECONDS
        while not self._stop.wait(wait):
            wait = INTERVAL_SECONDS
            try:
                keys, attempts = purge_old_rows(self.session_factory)
            except Exception as error:  # the database is not reachable for a moment: try again next time
                self._log("WARNING", "cleanup_failed", error_type=type(error).__name__)
                continue
            self._log("INFO", "cleanup_done", idempotency_keys=keys, login_attempts=attempts)

    @staticmethod
    def _log(level: str, event: str, **fields) -> None:
        line = json.dumps({"level": level, "service": "S1-ACC", "event": event, **fields})
        logger.log(logging.getLevelName(level), line)


def start_cleaner() -> Cleaner:
    cleaner = Cleaner(SessionLocal)
    cleaner.start()
    return cleaner
