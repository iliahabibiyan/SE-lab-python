from datetime import timedelta

from sqlalchemy import func, select

from app.cleanup import purge_old_rows
from app.database import SessionLocal
from app.events import add_event
from app.models import IdempotencyKey, LoginAttempt, OutboxEvent
from app.utils import utcnow
from tests.helpers import login, valid_payload

USERS = "/api/v1/users"


def count(model) -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(model))


def test_old_idempotency_keys_are_removed_and_new_ones_stay(client):
    client.post(USERS, json=valid_payload(), headers={"Idempotency-Key": "old"})
    other = valid_payload(national_code="0499370899", phone_number="09121234567")
    client.post(USERS, json=other, headers={"Idempotency-Key": "new"})
    with SessionLocal() as db:
        db.get(IdempotencyKey, ("POST /api/v1/users", "old")).created_at = utcnow() - timedelta(hours=25)
        db.commit()

    assert purge_old_rows(SessionLocal) == (1, 0)
    assert count(IdempotencyKey) == 1
    assert purge_old_rows(SessionLocal) == (0, 0)


def test_old_login_attempts_are_removed(client):
    login(client)  # nobody has this code yet
    assert count(LoginAttempt) == 2  # the pair (address, code) and the code alone
    assert purge_old_rows(SessionLocal, now=utcnow() + timedelta(hours=25)) == (0, 2)
    assert count(LoginAttempt) == 0


def test_published_events_are_removed_after_a_while_and_waiting_ones_stay(client):
    with SessionLocal() as db:
        add_event(db, "AccountStatusChanged", "old", {}, None)
        add_event(db, "AccountStatusChanged", "waiting", {}, None)
        db.commit()
        old = db.scalars(select(OutboxEvent).where(OutboxEvent.payload.contains('"old"'))).one()
        old.published_at = utcnow() - timedelta(days=8)
        db.commit()

    purge_old_rows(SessionLocal)

    with SessionLocal() as db:
        (row,) = db.scalars(select(OutboxEvent)).all()
    assert '"waiting"' in row.payload
