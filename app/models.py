from datetime import date, datetime

from sqlalchemy import BigInteger, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.utils import new_id, utcnow

DEFAULT_TRANSFER_LIMIT = 50_000_000  # Rial per day (S3 counts what is used), until staff change it


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    national_code: Mapped[str] = mapped_column(String(10), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    birth_date: Mapped[date]
    status: Mapped[str] = mapped_column(String(10), default="ACTIVE")
    phone_number: Mapped[str] = mapped_column(String(11))
    address: Mapped[str] = mapped_column(String(255))
    postal_code: Mapped[str] = mapped_column(String(10))
    password_hash: Mapped[str | None] = mapped_column(String(255), default=None)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(default=None)  # UTC
    role: Mapped[str] = mapped_column(String(10), default="USER")  # USER, OFFICER or ADMIN (only one)
    token_version: Mapped[int] = mapped_column(Integer, default=0)  # grows when the user is blocked: revokes tokens


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"))  # the owner
    sheba_number: Mapped[str] = mapped_column(String(26), unique=True)
    status: Mapped[str] = mapped_column(String(10), default="ACTIVE")  # ACTIVE, INACTIVE or BLOCKED
    account_type: Mapped[str] = mapped_column(String(10), default="CURRENT")  # CURRENT, SAVINGS or DEPOSIT
    transfer_limit: Mapped[int] = mapped_column(BigInteger, default=DEFAULT_TRANSFER_LIMIT)  # Rial (GEN-03)
    currency: Mapped[str] = mapped_column(String(3), default="IRR")  # ISO 4217 (GEN-03)


class IdempotencyKey(Base):
    """The first successful answer of a request that came with an Idempotency-Key (GEN-07)."""

    __tablename__ = "idempotency_keys"

    scope: Mapped[str] = mapped_column(String(200), primary_key=True)  # the endpoint, and the caller if there is one
    idempotency_key: Mapped[str] = mapped_column(String(255), primary_key=True)
    request_hash: Mapped[str] = mapped_column(String(64))  # keyed hash of the body: another body is another request
    status_code: Mapped[int] = mapped_column(Integer)
    response_body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime | None] = mapped_column(default=utcnow)  # UTC; old keys are removed (app/cleanup.py)


class UsedRefreshToken(Base):
    """A refresh token that was already exchanged (rotation). Removed when it has expired."""

    __tablename__ = "used_refresh_tokens"

    jti: Mapped[str] = mapped_column(String(36), primary_key=True)
    expires_at: Mapped[datetime]  # UTC


class LoginAttempt(Base):
    """Failed attempts and locks, by a keyed hash of what is counted (app/lockout.py)."""

    __tablename__ = "login_attempts"

    code_hash: Mapped[str] = mapped_column(String(64), primary_key=True)  # keyed hash, not the code itself
    failed_attempts: Mapped[int] = mapped_column(Integer)
    locked_until: Mapped[datetime | None] = mapped_column(default=None)  # UTC
    updated_at: Mapped[datetime]


class AuditEntry(Base):
    """Who changed what and why. Written by the same commit as the change (app/audit.py)."""

    __tablename__ = "audit_log"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)  # UTC
    actor_id: Mapped[str] = mapped_column(String(36))  # who did it
    action: Mapped[str] = mapped_column(String(40))
    target_id: Mapped[str] = mapped_column(String(36))  # the user or the account that changed
    old_value: Mapped[str] = mapped_column(Text)
    new_value: Mapped[str] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(String(255), default=None)


class S2Pending(Base):
    """An account whose creation or status S2 may not know yet (app/s2_sync.py)."""

    __tablename__ = "s2_pending"

    account_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    send_create: Mapped[bool]  # S2 has not confirmed that the account exists
    version: Mapped[int] = mapped_column(Integer)  # grows with every change while the row waits
    attempts: Mapped[int] = mapped_column(Integer)
    next_attempt_at: Mapped[datetime]  # UTC
    correlation_id: Mapped[str | None] = mapped_column(Text, default=None)
    claimed_until: Mapped[datetime | None] = mapped_column(default=None)  # somebody is sending it until then
    failed_at: Mapped[datetime | None] = mapped_column(default=None)  # S2 refused it for good; not repeated
    last_error: Mapped[str | None] = mapped_column(Text, default=None)


class OutboxEvent(Base):
    """An event saved together with the change it describes; the relay sends it to RabbitMQ afterwards."""

    __tablename__ = "outbox"

    event_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    routing_key: Mapped[str] = mapped_column(String(100))
    payload: Mapped[str] = mapped_column(Text)  # the whole envelope as JSON
    created_at: Mapped[datetime]
    published_at: Mapped[datetime | None] = mapped_column(default=None)  # empty while the event is waiting
    claimed_until: Mapped[datetime | None] = mapped_column(default=None)  # the relay is publishing it
