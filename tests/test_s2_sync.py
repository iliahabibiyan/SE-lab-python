"""A call to S2 that fails is kept in s2_pending and sent again (app/s2_sync.py)."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app.clients.s2_client import get_s2_client
from app.database import SessionLocal
from app.models import Account, S2Pending
from app.s2_sync import S2Relay, mark_pending, start_s2_relay
from app.utils import utcnow
from main import app
from tests.fake_s2 import FakeS2Client
from tests.helpers import (
    OTHER_NATIONAL_CODE,
    auth_header,
    register_other_user,
    register_user,
    token_for,
    update_user,
)

URL = "/api/v1/accounts"


@pytest.fixture
def fake_s2():
    fake = FakeS2Client()
    app.dependency_overrides[get_s2_client] = lambda: fake
    yield fake
    app.dependency_overrides.clear()


def open_account(client) -> tuple[str, dict]:
    me = register_user(client)
    headers = auth_header(token_for(client))
    response = client.post(URL, json={"user_id": me["id"]}, headers={**headers, "X-Correlation-ID": "corr-10"})
    assert response.status_code == 201
    return response.json()["id"], headers


def block(client, account_id: str) -> None:
    register_other_user(client)
    update_user(OTHER_NATIONAL_CODE, role="ADMIN")
    headers = auth_header(token_for(client, national_code=OTHER_NATIONAL_CODE))
    response = client.patch(f"{URL}/{account_id}/status", json={"status": "BLOCKED"}, headers=headers)
    assert response.status_code == 200


def pending() -> list[tuple[str, bool, int]]:
    with SessionLocal() as db:
        return [(row.account_id, row.send_create, row.version) for row in db.scalars(select(S2Pending))]


def later() -> datetime:
    return utcnow() + timedelta(hours=1)


def test_a_call_that_succeeds_leaves_nothing_behind(client, fake_s2):
    open_account(client)
    assert len(fake_s2.calls) == 1
    assert pending() == []


def test_a_failed_creation_is_kept_and_sent_again(client, fake_s2):
    fake_s2.down = True
    account_id, _ = open_account(client)
    assert pending() == [(account_id, True, 1)]
    relay = S2Relay(SessionLocal, fake_s2)
    fake_s2.down = False

    assert relay.run_once() == 0  # not yet: the request itself may still be trying
    assert relay.run_once(now=later()) == 1
    assert fake_s2.calls[-1] == (account_id, "corr-10")
    assert fake_s2.status_calls == []  # an ACTIVE account: the creation says everything
    assert pending() == []


def test_while_s2_is_down_the_row_stays_and_the_pause_grows(client, fake_s2):
    fake_s2.down = True
    open_account(client)
    relay = S2Relay(SessionLocal, fake_s2)
    now = later()

    assert relay.run_once(now=now) == 0
    with SessionLocal() as db:
        row = db.scalars(select(S2Pending)).one()
        assert (row.attempts, row.next_attempt_at) == (1, now + timedelta(seconds=5))
    assert relay.run_once(now=now + timedelta(seconds=6)) == 0
    with SessionLocal() as db:
        assert db.scalars(select(S2Pending)).one().attempts == 2


def test_an_account_blocked_before_s2_knew_it_is_sent_as_inactive(client, fake_s2):
    fake_s2.down = True
    account_id, _ = open_account(client)
    block(client, account_id)
    assert pending() == [(account_id, True, 2)]
    fake_s2.down = False
    fake_s2.status_calls.clear()

    assert S2Relay(SessionLocal, fake_s2).run_once(now=later()) == 1
    assert [(call[0], call[1]) for call in fake_s2.status_calls] == [(account_id, False)]
    assert pending() == []


def test_a_failed_status_change_is_sent_again(client, fake_s2):
    account_id, _ = open_account(client)
    fake_s2.down = True
    block(client, account_id)
    assert pending() == [(account_id, False, 1)]
    fake_s2.down = False
    fake_s2.status_calls.clear()

    assert S2Relay(SessionLocal, fake_s2).run_once(now=later()) == 1
    assert [(call[0], call[1]) for call in fake_s2.status_calls] == [(account_id, False)]
    assert len(fake_s2.calls) == 1  # the creation is not sent again


class ChangesWhileSending(FakeS2Client):
    """The account is blocked while the relay is still telling S2 about its creation."""

    def account_created(self, account_id: str, correlation_id: str | None = None) -> None:
        super().account_created(account_id, correlation_id)
        with SessionLocal() as db:
            db.get(Account, account_id).status = "BLOCKED"
            mark_pending(db, account_id, None)
            db.commit()


def test_a_change_during_the_sending_is_not_lost(client, fake_s2):
    fake_s2.down = True
    account_id, _ = open_account(client)

    assert S2Relay(SessionLocal, ChangesWhileSending()).run_once(now=later()) == 0  # the row changed: it stays
    after = FakeS2Client()
    assert S2Relay(SessionLocal, after).run_once(now=later()) == 1
    assert [(call[0], call[1]) for call in after.status_calls] == [(account_id, False)]


def test_the_relay_does_not_start_without_s2(monkeypatch):
    monkeypatch.delenv("S2_BASE_URL", raising=False)
    assert start_s2_relay() is None
