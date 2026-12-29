"""Slows down the guessing of passwords without letting a stranger lock a customer out (task 2.4).

Failed logins are counted twice:
- for the pair (address of the caller, national code): after 5 the pair is locked. Somebody who types wrong passwords
  for the code of another person locks only himself; the owner, from another address, logs in as usual.
- for the national code alone, from all addresses together: after 50 the code is locked. This limits a guesser who has
  many addresses, and he needs at least 10 of them to lock anybody out.
A code without a user is counted in the same way, so the answers do not tell who is a customer.

The same table slows down somebody who finds out national codes by registering them (see the users router).
"""

import ipaddress
import math
import os
from datetime import datetime, timedelta

from fastapi import Request
from sqlalchemy import delete, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.idempotency import fingerprint_of
from app.models import LoginAttempt
from app.utils import utcnow

MAX_FAILED_ATTEMPTS = int(os.getenv("MAX_FAILED_LOGIN_ATTEMPTS", "5"))  # one address and one national code
MAX_FAILED_PER_CODE = int(os.getenv("MAX_FAILED_LOGINS_PER_CODE", "50"))  # one national code, all addresses
MAX_DUPLICATE_REGISTRATIONS = int(os.getenv("MAX_DUPLICATE_REGISTRATIONS", "10"))  # one address
LOCK_MINUTES = int(os.getenv("LOGIN_LOCK_MINUTES", "15"))
FORGET_AFTER = timedelta(hours=1)  # without a new failure for this long, the count starts again

LOCKED_MESSAGE = "Too many failed attempts; login is locked for a while, try again later"

# Only these peers may say with X-Real-IP whom they speak for (the nginx of the frontend). Empty: nobody.
TRUSTED_PROXIES = [ipaddress.ip_network(n.strip()) for n in os.getenv("TRUSTED_PROXIES", "").split(",") if n.strip()]


def client_address(request: Request) -> str:
    peer = request.client.host if request.client else ""
    claimed = request.headers.get("X-Real-IP", "").strip()
    if claimed and _is_trusted_proxy(peer):
        return claimed[:45]
    return peer


def _is_trusted_proxy(peer: str) -> bool:
    try:
        address = ipaddress.ip_address(peer)
    except ValueError:
        return False
    return any(address in network for network in TRUSTED_PROXIES)


def login_keys(national_code: str, address: str) -> list[tuple[str, int]]:
    """What a failed password is counted for: (keyed hash, how many are allowed). The pair comes first."""
    return [
        (fingerprint_of({"national_code": national_code, "address": address}), MAX_FAILED_ATTEMPTS),
        (fingerprint_of({"national_code": national_code}), MAX_FAILED_PER_CODE),
    ]


def registration_keys(address: str) -> list[tuple[str, int]]:
    return [(fingerprint_of({"duplicate_registration": address}), MAX_DUPLICATE_REGISTRATIONS)]


def refuse_while_locked(
    db: Session, keys: list[tuple[str, int]], now: datetime | None = None, message: str = LOCKED_MESSAGE
) -> None:
    """429 with Retry-After while one of the keys is locked; nothing otherwise."""
    now = now or utcnow()
    for key, _ in keys:
        row = db.get(LoginAttempt, key, populate_existing=True)
        if row is None or row.locked_until is None or row.locked_until <= now:
            continue
        retry_after = max(1, math.ceil((row.locked_until - now).total_seconds()))
        raise ApiError(
            429,
            "LOGIN_TEMPORARILY_LOCKED",
            message,
            extra={"retry_after_seconds": retry_after},
            headers={"Retry-After": str(retry_after)},
        )


def register_failure(db: Session, keys: list[tuple[str, int]], now: datetime) -> None:
    """Count one failure for every key; lock a key that reached its limit."""
    for key, limit in keys:
        _count(db, key, limit, now)


def forget_failures(db: Session, keys: list[tuple[str, int]]) -> None:
    """After a right password: the pair starts from zero. The count of the code alone is left as it is."""
    db.execute(delete(LoginAttempt).where(LoginAttempt.code_hash == keys[0][0]))
    db.commit()


def _count(db: Session, key: str, limit: int, now: datetime) -> None:
    def change(*conditions, **values) -> int:
        statement = update(LoginAttempt).where(LoginAttempt.code_hash == key, *conditions).values(**values)
        return db.execute(statement.execution_options(synchronize_session=False)).rowcount

    change(LoginAttempt.updated_at < now - FORGET_AFTER, failed_attempts=0)
    if not change(failed_attempts=LoginAttempt.failed_attempts + 1, updated_at=now):
        db.add(LoginAttempt(code_hash=key, failed_attempts=1, updated_at=now))
    try:
        db.commit()
    except IntegrityError:  # two first tries at the same moment made the row: this one is not counted
        db.rollback()
        return
    row = db.get(LoginAttempt, key, populate_existing=True)
    if row.failed_attempts >= limit:
        row.failed_attempts = 0
        row.locked_until = now + timedelta(minutes=LOCK_MINUTES)
        db.commit()
