import json
import sys
import types

import pytest
from sqlalchemy import delete, select

import app.routers.accounts as accounts_router
from app.database import SessionLocal
from app.events import OutboxRelay, PikaPublisher, start_outbox_relay
from app.iban import build_sheba
from app.models import Account, OutboxEvent
from tests.helpers import (
    NATIONAL_CODE,
    auth_header,
    register_other_user,
    register_user,
    token_for,
    update_user,
)
from tests.test_get_account import create_account

SHEBA = build_sheba("0000000000000000061")


class FakePublisher:
    """A broker for the tests: it can be down, or fail on one call."""

    def __init__(self, down: bool = False, fail_on_call: int | None = None):
        self.down = down
        self.fail_on_call = fail_on_call
        self.calls = 0
        self.sent: list[tuple[str, str, str]] = []

    def publish(self, routing_key: str, body: str, message_id: str) -> None:
        self.calls += 1
        if self.down or self.calls == self.fail_on_call:
            raise ConnectionError("the broker is down")
        self.sent.append((routing_key, body, message_id))


def new_statuses(publisher: FakePublisher) -> list[str]:
    return [json.loads(body)["data"]["new_status"] for _, body, _ in publisher.sent]


def outbox() -> list[OutboxEvent]:
    with SessionLocal() as db:
        return list(db.scalars(select(OutboxEvent).order_by(OutboxEvent.created_at, OutboxEvent.event_id)))


def change(client, account_id: str, status: str, headers: dict, correlation_id: str | None = None):
    extra = {"X-Correlation-ID": correlation_id} if correlation_id else {}
    return client.patch(f"/api/v1/accounts/{account_id}/status", json={"status": status}, headers={**headers, **extra})


def account_and_staff(client):
    """A customer with one account, and an admin who is somebody else. Returns (customer, account_id, admin headers)."""
    customer = register_other_user(client)
    account_id = create_account(customer["id"], sheba=SHEBA)
    register_user(client)
    update_user(NATIONAL_CODE, role="ADMIN")
    with SessionLocal() as db:  # the two registrations have events of their own: these tests are about status changes
        db.execute(delete(OutboxEvent))
        db.commit()
    return customer, account_id, auth_header(token_for(client))


# ---------- the event is written together with the change ----------
def test_a_status_change_writes_one_event_to_the_outbox(client):
    me, account_id, headers = account_and_staff(client)
    assert change(client, account_id, "BLOCKED", headers, "corr-9").status_code == 200
    (row,) = outbox()
    envelope = json.loads(row.payload)
    assert row.routing_key == "account.AccountStatusChanged"
    assert row.published_at is None
    assert envelope["event_id"] == row.event_id
    assert envelope["event_type"] == "AccountStatusChanged"
    assert envelope["event_version"] == 1
    assert envelope["producer"] == "S1-ACC"
    assert envelope["correlation_id"] == "corr-9"
    assert envelope["aggregate_id"] == account_id
    assert envelope["occurred_at"].endswith("Z")
    assert envelope["data"] == {
        "account_id": account_id,
        "user_id": me["id"],
        "old_status": "ACTIVE",
        "new_status": "BLOCKED",
    }


def test_the_same_status_writes_no_event(client):
    _, account_id, headers = account_and_staff(client)
    assert change(client, account_id, "ACTIVE", headers).status_code == 200
    assert outbox() == []


def test_the_change_and_the_event_are_saved_together_or_not_at_all(client, monkeypatch):
    _, account_id, headers = account_and_staff(client)

    def broken_outbox(*args, **kwargs):
        raise RuntimeError("the outbox is broken")

    monkeypatch.setattr(accounts_router, "add_event", broken_outbox)
    with pytest.raises(RuntimeError):
        change(client, account_id, "BLOCKED", headers)
    with SessionLocal() as db:
        assert db.get(Account, account_id).status == "ACTIVE"  # no change without its event
    assert outbox() == []


# ---------- the relay ----------
def test_the_relay_sends_the_waiting_events_in_order_and_marks_them(client):
    _, account_id, headers = account_and_staff(client)
    for status in ("BLOCKED", "ACTIVE", "INACTIVE"):
        change(client, account_id, status, headers)
    publisher = FakePublisher()
    relay = OutboxRelay(SessionLocal, publisher)

    assert relay.run_once() == 3
    assert new_statuses(publisher) == ["BLOCKED", "ACTIVE", "INACTIVE"]
    message_ids = [message_id for _, _, message_id in publisher.sent]
    assert message_ids == [row.event_id for row in outbox()]  # message_id = event_id
    assert all(row.published_at is not None for row in outbox())
    assert relay.run_once() == 0  # nothing is sent twice


def test_a_broker_that_is_down_loses_nothing(client):
    _, account_id, headers = account_and_staff(client)
    assert change(client, account_id, "BLOCKED", headers).status_code == 200  # the change works without the broker
    assert OutboxRelay(SessionLocal, FakePublisher(down=True)).run_once() == 0
    assert [row.published_at for row in outbox()] == [None]  # the event waits

    publisher = FakePublisher()
    assert OutboxRelay(SessionLocal, publisher).run_once() == 1  # the broker is back
    assert len(publisher.sent) == 1


def test_a_failure_in_the_middle_keeps_the_order(client):
    _, account_id, headers = account_and_staff(client)
    for status in ("BLOCKED", "ACTIVE", "INACTIVE"):
        change(client, account_id, status, headers)
    publisher = FakePublisher(fail_on_call=2)
    relay = OutboxRelay(SessionLocal, publisher)

    assert relay.run_once() == 1  # the second call failed: the round ends
    assert relay.run_once() == 2  # the next round sends the rest
    assert new_statuses(publisher) == ["BLOCKED", "ACTIVE", "INACTIVE"]


def test_the_relay_does_not_start_without_a_url(monkeypatch):
    monkeypatch.delenv("RABBITMQ_URL", raising=False)
    assert start_outbox_relay() is None


# ---------- the RabbitMQ publisher ----------
def test_the_publisher_declares_the_exchange_and_sends_persistent_messages(monkeypatch):
    calls = {}

    class Channel:
        def exchange_declare(self, **kwargs):
            calls["declare"] = kwargs

        def confirm_delivery(self):
            calls["confirm"] = True

        def basic_publish(self, **kwargs):
            calls["publish"] = kwargs

    class Connection:
        is_closed = False
        is_open = True

        def channel(self):
            return Channel()

    fake_pika = types.SimpleNamespace(
        URLParameters=lambda url: types.SimpleNamespace(),
        BlockingConnection=lambda parameters: Connection(),
        BasicProperties=lambda **kwargs: kwargs,
    )
    monkeypatch.setitem(sys.modules, "pika", fake_pika)

    PikaPublisher("amqp://broker").publish("account.AccountStatusChanged", '{"a": 1}', "event-1")

    assert calls["declare"] == {"exchange": "labbank.events", "exchange_type": "topic", "durable": True}
    assert calls["confirm"] is True  # the broker confirms every message
    assert calls["publish"]["routing_key"] == "account.AccountStatusChanged"
    assert calls["publish"]["body"] == b'{"a": 1}'
    assert calls["publish"]["properties"] == {
        "delivery_mode": 2,  # persistent
        "message_id": "event-1",
        "content_type": "application/json",
    }
