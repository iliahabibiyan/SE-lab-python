"""Nothing that S2 has to know is lost (docs/resilience.md).

A request saves its change together with a row in `s2_pending` (one commit), then calls S2 at once, as before. When
the call succeeds the row is removed. When it fails, or the service stops in between, the row stays and S2Relay sends
it later, again and again with a growing pause, until S2 answers.

The relay sends the CURRENT state of the account, and both calls of S2 may be repeated (the create call has an
Idempotency-Key, the status is an absolute value). `version` grows with every change while a row is waiting, and a row
is removed only if nothing changed while it was being sent.
"""

import json
import logging
import os
import threading
from datetime import datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.clients.s2_client import S2Client, S2Unavailable, get_s2_client
from app.database import SessionLocal
from app.models import Account, S2Pending
from app.utils import utcnow

logger = logging.getLogger("labbank")

FIRST_RETRY_AFTER = timedelta(seconds=30)  # longer than all the tries of one request (LEDGER_TOTAL_MS)
FIRST_PAUSE_SECONDS = 5
MAX_PAUSE_SECONDS = 300
BATCH = 50


def mark_pending(db: Session, account_id: str, correlation_id: str | None, send_create: bool = False) -> int:
    """Call it before the commit of the change. Returns the version of the row (1: it is new)."""
    row = db.get(S2Pending, account_id, with_for_update=True)
    if row is None:
        db.add(
            S2Pending(
                account_id=account_id,
                send_create=send_create,
                version=1,
                attempts=0,
                next_attempt_at=utcnow() + FIRST_RETRY_AFTER,
                correlation_id=correlation_id,
            )
        )
        return 1
    row.version += 1
    row.correlation_id = correlation_id
    return row.version


def delivered_now(db: Session, account_id: str, version: int) -> None:
    """The request itself reached S2. Only a row that this request made is removed: an older row means that an earlier
    call failed and may be repeated right now, so the relay sends the current state once more."""
    if version == 1:
        db.execute(delete(S2Pending).where(S2Pending.account_id == account_id, S2Pending.version == 1))
        db.commit()


class S2Relay:
    """Sends the waiting rows. No database connection is held while S2 is called."""

    def __init__(self, session_factory, client: S2Client, interval: float = 5.0) -> None:
        self.session_factory = session_factory
        self.client = client
        self.interval = interval
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def run_once(self, now: datetime | None = None) -> int:
        """One round. Returns how many rows are done. The first failure ends the round: S2 is probably down."""
        now = now or utcnow()
        with self.session_factory() as db:
            due = db.execute(
                select(S2Pending.account_id, S2Pending.version, S2Pending.send_create, S2Pending.correlation_id)
                .where(S2Pending.next_attempt_at <= now)
                .order_by(S2Pending.next_attempt_at)
                .limit(BATCH)
            ).all()
        done = 0
        for account_id, version, send_create, correlation_id in due:
            with self.session_factory() as db:
                status = db.scalar(select(Account.status).where(Account.id == account_id))
            try:
                if status is not None:
                    self._send(account_id, status, send_create, correlation_id)
            except S2Unavailable as error:
                self._postpone(account_id, now)
                self._log("s2_retry_failed", account_id, correlation_id, str(error))
                break
            with self.session_factory() as db:
                done += db.execute(
                    delete(S2Pending).where(S2Pending.account_id == account_id, S2Pending.version == version)
                ).rowcount
                db.commit()
        return done

    def _send(self, account_id: str, status: str, send_create: bool, correlation_id: str | None) -> None:
        if send_create:
            self.client.account_created(account_id, correlation_id)
        # a new account is active in S2; only another status has to be said after the creation
        if not send_create or status != "ACTIVE":
            self.client.account_status_changed(account_id, status == "ACTIVE", correlation_id)

    def _postpone(self, account_id: str, now: datetime) -> None:
        with self.session_factory() as db:
            attempts = db.scalar(select(S2Pending.attempts).where(S2Pending.account_id == account_id))
            if attempts is None:
                return
            pause = min(FIRST_PAUSE_SECONDS * 2 ** min(attempts, 10), MAX_PAUSE_SECONDS)
            db.execute(
                update(S2Pending)
                .where(S2Pending.account_id == account_id)
                .values(attempts=attempts + 1, next_attempt_at=now + timedelta(seconds=pause))
            )
            db.commit()

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="s2-relay", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def _loop(self) -> None:
        while not self._stop.wait(self.interval):
            try:
                self.run_once()
            except Exception as error:  # the database is not reachable for a moment: try again in the next round
                self._log("s2_round_failed", None, None, type(error).__name__)

    @staticmethod
    def _log(event: str, account_id: str | None, correlation_id: str | None, error: str) -> None:
        logger.warning(
            json.dumps(
                {
                    "level": "WARNING",
                    "service": "S1-ACC",
                    "event": event,
                    "account_id": account_id,
                    "correlation_id": correlation_id,
                    "error": error,
                }
            )
        )


def start_s2_relay() -> S2Relay | None:
    """Start the relay when S2_BASE_URL is set. Without it the rows wait."""
    if not os.getenv("S2_BASE_URL"):
        return None
    relay = S2Relay(SessionLocal, get_s2_client(), float(os.getenv("S2_RETRY_INTERVAL_SECONDS") or 5))
    relay.start()
    return relay
