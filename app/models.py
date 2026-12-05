from datetime import date, datetime

from sqlalchemy import BigInteger, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.utils import new_id

DEFAULT_TRANSFER_LIMIT = 50_000_000  # Rial; the highest amount of one transfer, until staff change it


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
    role: Mapped[str] = mapped_column(String(10), default="USER")  # USER or ADMIN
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


class OutboxEvent(Base):
    """An event saved together with the change it describes; the relay sends it to RabbitMQ afterwards."""

    __tablename__ = "outbox"

    event_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    routing_key: Mapped[str] = mapped_column(String(100))
    payload: Mapped[str] = mapped_column(Text)  # the whole envelope as JSON
    created_at: Mapped[datetime]
    published_at: Mapped[datetime | None] = mapped_column(default=None)  # empty while the event is waiting
