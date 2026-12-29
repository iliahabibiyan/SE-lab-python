"""Nothing that S2 has to know is lost, and S2 never gets an old status after a newer one (docs/resilience.md).

A request saves its change together with a row in `s2_pending` (one commit) and then calls `deliver`. The row is
removed when S2 has answered. When the call fails, or the service stops in between, the row stays and S2Relay calls
`deliver` again later, with a growing pause, until S2 answers.

The contract of S2 has no version number, so the order is kept here:
- only one sender per account at a time: it claims the row (`claimed_until`), also between two instances of S1;
- it reads the state of the account AFTER it has the claim, so what it sends is never older than what was sent before;
- `version` grows with every change while the row exists; if it changed during the sending, the sender sends again.
Both calls may be repeated (the create call has an Idempotency-Key, the status is an absolute value).

A request does not wait for S2: `send_soon` wakes the relay. What S2 refuses for good (S2Rejected) is not repeated:
the row keeps the error (`failed_at`, `last_error`) and is tried again only after the next change of the account.
"""

import json
import logging
import os
import threading
from datetime import datetime, timedelta

from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from app.clients.s2_client import S2Client, S2Rejected, S2Unavailable, get_s2_client
from app.database import SessionLocal
from app.metrics import S2_REJECTED
from app.models import Account, S2Pending
from app.utils import utcnow

logger = logging.getLogger("labbank")

CLAIM_TIME = timedelta(seconds=30)  # longer than the two calls of one sending; frees the row if the service stops
MAX_ROUNDS = 5  # an account that keeps changing is left to the relay after this many sendings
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
                next_attempt_at=utcnow(),
                correlation_id=correlation_id,
            )
        )
        return 1
    row.version += 1
    row.correlation_id = correlation_id
    row.attempts, row.next_attempt_at = 0, utcnow()  # something new to say: try at once, also after a refusal
    row.failed_at, row.last_error = None, None
    return row.version


def not_claimed(now: datetime):
    return or_(S2Pending.claimed_until.is_(None), S2Pending.claimed_until < now)


def deliver(db: Session, client: S2Client, account_id: str) -> bool:
    """Send S2 the current state of the account, unless somebody else is sending it right now (he will see the change).

    Every step is committed, so no database connection is held while S2 is called. Returns True when the row is done.
    Raises S2Unavailable when S2 did not take it; the row stays and is free again.
    """
    now = utcnow()
    claimed = db.execute(
        update(S2Pending)
        .where(S2Pending.account_id == account_id, not_claimed(now))
        .values(claimed_until=now + CLAIM_TIME)
        .execution_options(synchronize_session=False)
    ).rowcount
    db.commit()
    if not claimed:
        return False
    try:
        for _ in range(MAX_ROUNDS):
            row = db.execute(
                select(S2Pending.version, S2Pending.send_create, S2Pending.correlation_id).where(
                    S2Pending.account_id == account_id
                )
            ).one()
            status = db.scalar(select(Account.status).where(Account.id == account_id))
            db.commit()  # end the reading: nothing is open while S2 is called
            if status is not None:
                _send(client, account_id, status, row.version, row.send_create, row.correlation_id)
            removed = db.execute(
                delete(S2Pending)
                .where(S2Pending.account_id == account_id, S2Pending.version == row.version)
                .execution_options(synchronize_session=False)
            ).rowcount
            db.commit()
            if removed:
                return True
            # it changed while it was being sent: send the new state now (S2 knows the account already)
            _set(db, account_id, send_create=False, claimed_until=utcnow() + CLAIM_TIME)
    except S2Rejected as error:
        db.rollback()
        _set(db, account_id, claimed_until=None, failed_at=utcnow(), last_error=str(error))
        S2_REJECTED.inc()
        raise
    except S2Unavailable as error:
        db.rollback()
        repair = {"send_create": True} if error.status == 404 else {}  # S2 does not know the account: register it
        _set(db, account_id, claimed_until=None, **repair)
        raise
    except Exception:
        db.rollback()
        _set(db, account_id, claimed_until=None)
        raise
    _set(db, account_id, claimed_until=None)
    return False


def _set(db: Session, account_id: str, **values) -> None:
    db.execute(
        update(S2Pending)
        .where(S2Pending.account_id == account_id)
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    db.commit()


def _send(
    client: S2Client, account_id: str, status: str, version: int, send_create: bool, correlation_id: str | None
) -> None:
    if send_create:
        client.account_created(account_id, correlation_id)
    # A new account is active in S2, so the creation says everything. The status is sent when S2 knew the account,
    # when it is not ACTIVE, or when it changed while waiting (an earlier try may have reached S2).
    if not send_create or status != "ACTIVE" or version > 1:
        client.account_status_changed(account_id, status == "ACTIVE", correlation_id)


_running: "S2Relay | None" = None  # the relay of this process, when one was started


def send_soon(db: Session, client: S2Client, account_id: str) -> None:
    """Call it after the commit of a change. With a relay it only wakes it, so the request never waits for S2.
    Without one (S2 is not configured, or a test) the change is sent here."""
    if _running is not None:
        _running.wake()
        return
    deliver(db, client, account_id)


class S2Relay:
    """Sends the waiting rows. No database connection is held while S2 is called."""

    def __init__(self, session_factory, client: S2Client, interval: float = 5.0) -> None:
        self.session_factory = session_factory
        self.client = client
        self.interval = interval
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None

    def wake(self) -> None:
        self._wake.set()

    def run_once(self, now: datetime | None = None) -> int:
        """One round. Returns how many rows are done. A row that S2 refuses is set aside; an S2 that does not answer
        ends the round: it is probably down."""
        now = now or utcnow()
        with self.session_factory() as db:
            due = db.execute(
                select(S2Pending.account_id, S2Pending.correlation_id)
                .where(S2Pending.next_attempt_at <= now, S2Pending.failed_at.is_(None), not_claimed(utcnow()))
                .order_by(S2Pending.next_attempt_at)
                .limit(BATCH)
            ).all()
        done = 0
        for account_id, correlation_id in due:
            with self.session_factory() as db:
                try:
                    done += deliver(db, self.client, account_id)
                except S2Rejected as error:  # only this row: the others go on
                    self._log("s2_rejected", account_id, correlation_id, str(error), logging.ERROR)
                except S2Unavailable as error:
                    self._postpone(account_id, now)
                    self._log("s2_retry_failed", account_id, correlation_id, str(error))
                    break
        return done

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
        global _running
        if _running is self:
            _running = None
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def _loop(self) -> None:
        while not self._stop.is_set():
            self._wake.wait(self.interval)  # a new change, or the time of the next round
            self._wake.clear()
            if self._stop.is_set():
                break
            try:
                self.run_once()
            except Exception as error:  # the database is not reachable for a moment: try again in the next round
                self._log("s2_round_failed", None, None, type(error).__name__)

    @staticmethod
    def _log(
        event: str, account_id: str | None, correlation_id: str | None, error: str, level: int = logging.WARNING
    ) -> None:
        logger.log(
            level,
            json.dumps(
                {
                    "level": logging.getLevelName(level),
                    "service": "S1-ACC",
                    "event": event,
                    "account_id": account_id,
                    "correlation_id": correlation_id,
                    "error": error,
                }
            ),
        )


def start_s2_relay() -> S2Relay | None:
    """Start the relay when S2_BASE_URL is set. Without it the rows wait."""
    global _running
    if not os.getenv("S2_BASE_URL"):
        return None
    relay = S2Relay(SessionLocal, get_s2_client(), float(os.getenv("S2_RETRY_INTERVAL_SECONDS") or 5))
    relay.start()
    _running = relay
    return relay
