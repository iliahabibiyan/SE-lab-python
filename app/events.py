import json
import logging
import os
import threading
from datetime import datetime, timedelta, timezone
from typing import Protocol

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import OutboxEvent
from app.utils import new_id, utcnow

logger = logging.getLogger("labbank")

EXCHANGE = "labbank.events"
PRODUCER = "S1-ACC"
EVENT_VERSION = 1
BATCH = 50
CLAIM_TIME = timedelta(minutes=2)  # longer than a whole round; frees the rows when the service stops in the middle


def add_event(db: Session, event_type: str, aggregate_id: str, data: dict, correlation_id: str | None) -> None:
    """Write an event to the outbox. It is saved by the same commit as the change it describes (never separately)."""
    event_id = new_id()
    now = datetime.now(timezone.utc)
    envelope = {
        "event_id": event_id,
        "event_type": event_type,
        "event_version": EVENT_VERSION,
        "occurred_at": now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z",
        "producer": PRODUCER,
        "correlation_id": correlation_id,
        "aggregate_id": aggregate_id,
        "data": data,
    }
    db.add(
        OutboxEvent(
            event_id=event_id,
            routing_key=f"account.{event_type}",
            payload=json.dumps(envelope),
            created_at=now.replace(tzinfo=None),
        )
    )


class Publisher(Protocol):
    def publish(self, routing_key: str, body: str, message_id: str) -> None:
        """Hand the message to the broker. Raises when the broker did not accept it."""


class PikaPublisher:
    """Publishes to the topic exchange labbank.events of RabbitMQ and waits for the broker to confirm."""

    def __init__(self, url: str, timeout: float | None = None):
        self.url = url
        self.timeout = timeout if timeout is not None else int(os.getenv("RABBITMQ_TIMEOUT_MS", "2000")) / 1000
        self.connection = None
        self.channel = None

    def _connect(self) -> None:
        import pika  # here, so that the tests and a service without RabbitMQ do not need it

        parameters = pika.URLParameters(self.url)
        parameters.socket_timeout = self.timeout
        parameters.stack_timeout = self.timeout
        parameters.blocked_connection_timeout = self.timeout
        parameters.connection_attempts = 1
        self.connection = pika.BlockingConnection(parameters)
        self.channel = self.connection.channel()
        self.channel.exchange_declare(exchange=EXCHANGE, exchange_type="topic", durable=True)
        self.channel.confirm_delivery()  # a message that the broker did not take is an error, not a silent loss

    def publish(self, routing_key: str, body: str, message_id: str) -> None:
        import pika

        try:
            if self.connection is None or self.connection.is_closed:
                self._connect()
            self.channel.basic_publish(
                exchange=EXCHANGE,
                routing_key=routing_key,
                body=body.encode(),
                properties=pika.BasicProperties(
                    delivery_mode=2, message_id=message_id, content_type="application/json"
                ),
            )
        except Exception:
            self.close()  # the next round connects again
            raise

    def close(self) -> None:
        try:
            if self.connection is not None and self.connection.is_open:
                self.connection.close()
        except Exception:  # a broken connection can not be closed nicely
            pass
        self.connection = None
        self.channel = None


class OutboxRelay:
    """Sends the waiting events of the outbox, oldest first. An event stays in the outbox until the broker took it."""

    def __init__(self, session_factory, publisher: Publisher, interval: float = 0.5):
        self.session_factory = session_factory
        self.publisher = publisher
        self.interval = interval
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def run_once(self) -> int:
        """One round. Returns how many events were sent. A broker problem ends the round; the rest waits.

        No transaction is open while the broker is called: the rows are claimed first (so that a second instance does
        not take them), published, and marked afterwards. A stop in between only means they are sent again.
        """
        waiting = self._claim()
        sent: list[str] = []
        for event_id, routing_key, payload in waiting:
            try:
                self.publisher.publish(routing_key, payload, event_id)
            except Exception as error:  # only the type is logged: the message may contain the address and password
                self._log("outbox_publish_failed", event_id, type(error).__name__)
                break
            sent.append(event_id)
        if waiting:
            self._finish([row[0] for row in waiting], sent)
        return len(sent)

    def _claim(self) -> list[tuple[str, str, str]]:
        now = utcnow()
        with self.session_factory() as db:
            rows = db.scalars(
                select(OutboxEvent)
                .where(
                    OutboxEvent.published_at.is_(None),
                    or_(OutboxEvent.claimed_until.is_(None), OutboxEvent.claimed_until < now),
                )
                .order_by(OutboxEvent.created_at, OutboxEvent.event_id)
                .limit(BATCH)
                .with_for_update(skip_locked=True)  # PostgreSQL: two instances do not take the same rows
            ).all()
            waiting = [(row.event_id, row.routing_key, row.payload) for row in rows]
            for row in rows:
                row.claimed_until = now + CLAIM_TIME
            db.commit()
        return waiting

    def _finish(self, claimed: list[str], sent: list[str]) -> None:
        with self.session_factory() as db:
            if sent:
                db.execute(update(OutboxEvent).where(OutboxEvent.event_id.in_(sent)).values(published_at=utcnow()))
            db.execute(update(OutboxEvent).where(OutboxEvent.event_id.in_(claimed)).values(claimed_until=None))
            db.commit()

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="outbox-relay", daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.wait(self.interval):
            try:
                self.run_once()
            except Exception as error:  # the database is not reachable for a moment: try again in the next round
                self._log("outbox_round_failed", None, type(error).__name__)

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
        close = getattr(self.publisher, "close", None)
        if close:
            close()

    @staticmethod
    def _log(event: str, event_id: str | None, error_type: str) -> None:
        logger.warning(
            json.dumps(
                {
                    "level": "WARNING",
                    "service": PRODUCER,
                    "event": event,
                    "event_id": event_id,
                    "error_type": error_type,
                }
            )
        )


def start_outbox_relay() -> OutboxRelay | None:
    """Start the relay when RABBITMQ_URL is set. Without it the events stay in the outbox."""
    url = os.getenv("RABBITMQ_URL")
    if not url:
        return None
    relay = OutboxRelay(SessionLocal, PikaPublisher(url), float(os.getenv("OUTBOX_INTERVAL_SECONDS", "0.5")))
    relay.start()
    return relay
