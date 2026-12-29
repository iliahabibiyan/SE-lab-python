"""A registration and a new account each leave one audit row and one event, saved by the same commit."""

import json

from sqlalchemy import select

from app.database import SessionLocal
from app.models import AuditEntry, OutboxEvent
from tests.helpers import auth_header, register_user, token_for, valid_payload


def audit_rows() -> list[tuple]:
    with SessionLocal() as db:
        rows = db.scalars(select(AuditEntry).order_by(AuditEntry.created_at))
        return [(row.action, row.actor_id, row.target_id, row.new_value) for row in rows]


def events() -> list[dict]:
    with SessionLocal() as db:
        rows = db.scalars(select(OutboxEvent).order_by(OutboxEvent.created_at, OutboxEvent.event_id))
        return [json.loads(row.payload) for row in rows]


def test_a_registration_leaves_an_audit_row_and_an_event_without_personal_data(client):
    me = register_user(client)

    assert audit_rows() == [("user_registered", me["id"], me["id"], "ACTIVE")]
    (event,) = events()
    assert (event["event_type"], event["aggregate_id"]) == ("UserRegistered", me["id"])
    assert event["data"] == {"user_id": me["id"], "status": "ACTIVE"}  # no name, no national code


def test_a_new_account_leaves_an_audit_row_and_an_event_once(client):
    me = register_user(client)
    headers = {**auth_header(token_for(client)), "Idempotency-Key": "open-once"}

    first = client.post("/api/v1/accounts", json={"user_id": me["id"]}, headers=headers)
    client.post("/api/v1/accounts", json={"user_id": me["id"]}, headers=headers)  # the repetition changes nothing

    account_id = first.json()["id"]
    assert audit_rows()[1:] == [("account_opened", me["id"], account_id, "CURRENT")]
    opened = [event for event in events() if event["event_type"] == "AccountOpened"]
    assert [event["data"]["account_id"] for event in opened] == [account_id]


def test_a_refused_registration_leaves_nothing(client):
    client.post("/api/v1/users", json=valid_payload())
    client.post("/api/v1/users", json=valid_payload())  # the same national code again

    assert len(audit_rows()) == len(events()) == 1
