"""The lock after too many wrong passwords (task 2.4). Used by the login and by the self-deactivation."""

import math
import os
from datetime import datetime, timedelta

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import LoginAttempt, User
from app.utils import utcnow

MAX_FAILED_ATTEMPTS = int(os.getenv("MAX_FAILED_LOGIN_ATTEMPTS", "5"))
LOCK_MINUTES = int(os.getenv("LOGIN_LOCK_MINUTES", "15"))

LOCKED_MESSAGE = "Too many failed attempts; login is locked for a while, try again later"


def refuse_while_locked(locked_until: datetime | None, now: datetime | None = None) -> None:
    """429 with Retry-After while the lock is on; nothing otherwise."""
    now = now or utcnow()
    if locked_until is None or locked_until <= now:
        return
    retry_after = max(1, math.ceil((locked_until - now).total_seconds()))
    raise ApiError(
        429,
        "LOGIN_TEMPORARILY_LOCKED",
        LOCKED_MESSAGE,
        extra={"retry_after_seconds": retry_after},
        headers={"Retry-After": str(retry_after)},
    )


def register_failed_attempt(db: Session, user: User, now: datetime) -> None:
    """Count one wrong password; lock the account when the limit is reached."""
    db.execute(update(User).where(User.id == user.id).values(failed_login_attempts=User.failed_login_attempts + 1))
    db.commit()
    db.refresh(user)
    if user.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
        user.failed_login_attempts = 0
        user.locked_until = now + timedelta(minutes=LOCK_MINUTES)
        db.commit()


# The same rules for a national code that has no user. Otherwise only registered codes would ever answer 429, and the
# login would tell who is a customer of the bank.


def unknown_locked_until(db: Session, code_hash: str) -> datetime | None:
    row = db.get(LoginAttempt, code_hash)
    return row.locked_until if row else None


def register_unknown_attempt(db: Session, code_hash: str, now: datetime) -> None:
    counted = db.execute(
        update(LoginAttempt)
        .where(LoginAttempt.code_hash == code_hash)
        .values(failed_attempts=LoginAttempt.failed_attempts + 1, updated_at=now)
    ).rowcount
    if not counted:
        db.add(LoginAttempt(code_hash=code_hash, failed_attempts=1, updated_at=now))
    try:
        db.commit()
    except IntegrityError:  # two first tries at the same moment made the row: this one is not counted
        db.rollback()
        return
    row = db.get(LoginAttempt, code_hash, populate_existing=True)
    if row.failed_attempts >= MAX_FAILED_ATTEMPTS:
        row.failed_attempts = 0
        row.locked_until = now + timedelta(minutes=LOCK_MINUTES)
        db.commit()
