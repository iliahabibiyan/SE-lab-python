import pytest
from sqlalchemy import func, select

import app.routers.accounts as accounts_router
from app.clients.s2_client import get_s2_client
from app.database import SessionLocal
from app.models import Account, User
from main import app
from tests.contract_helpers import assert_matches_contract
from tests.fake_s2 import FakeS2Client
from tests.helpers import (
    auth_header,
    register_other_user,
    register_user,
    token_for,
    valid_payload,
)

USERS = "/api/v1/users"
ACCOUNTS = "/api/v1/accounts"
KEY = {"Idempotency-Key": "key-1"}


@pytest.fixture
def fake_s2():
    fake = FakeS2Client()
    app.dependency_overrides[get_s2_client] = lambda: fake
    yield fake
    app.dependency_overrides.clear()


def count(model) -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(model))


# ---------- POST /users ----------
def test_the_same_key_and_body_give_the_first_answer_again(client):
    first = client.post(USERS, json=valid_payload(), headers=KEY)
    second = client.post(USERS, json=valid_payload(), headers=KEY)
    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json() == first.json()
    assert "Idempotent-Replay" not in first.headers
    assert second.headers["Idempotent-Replay"] == "true"
    assert count(User) == 1


def test_the_same_key_with_another_body_is_refused(client):
    client.post(USERS, json=valid_payload(), headers=KEY)
    response = client.post(USERS, json=valid_payload(name="Other Name"), headers=KEY)
    assert_matches_contract(response, "registerUser", 409)
    assert response.json()["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert count(User) == 1


def test_another_key_is_another_request(client):
    client.post(USERS, json=valid_payload(), headers=KEY)
    response = client.post(USERS, json=valid_payload(), headers={"Idempotency-Key": "key-2"})
    assert response.status_code == 409
    assert response.json()["code"] == "CONFLICT"  # the national code exists: not a replay


def test_a_refused_request_is_not_remembered(client):
    refused = client.post(USERS, json=valid_payload(phone_number="123"), headers=KEY)
    assert refused.status_code == 400
    accepted = client.post(USERS, json=valid_payload(), headers=KEY)  # the same key, now a valid body
    assert accepted.status_code == 201
    assert "Idempotent-Replay" not in accepted.headers


@pytest.mark.parametrize("bad_key", ["", "k" * 256])
def test_an_empty_or_too_long_key_is_400(client, bad_key):
    response = client.post(USERS, json=valid_payload(), headers={"Idempotency-Key": bad_key})
    assert response.status_code == 400
    assert response.json()["errors"][0]["field"] == "Idempotency-Key"
    assert count(User) == 0


def test_without_a_key_nothing_changes(client):
    assert client.post(USERS, json=valid_payload()).status_code == 201
    assert client.post(USERS, json=valid_payload()).status_code == 409


# ---------- POST /accounts ----------
def test_a_repeated_account_request_returns_the_same_account_and_tells_s2_once(client, fake_s2):
    me = register_user(client)
    headers = {**auth_header(token_for(client)), **KEY}
    first = client.post(ACCOUNTS, json={"user_id": me["id"]}, headers=headers)
    second = client.post(ACCOUNTS, json={"user_id": me["id"]}, headers=headers)
    assert_matches_contract(second, "createAccount", 201)
    assert second.json() == first.json()
    assert second.headers["Idempotent-Replay"] == "true"
    assert count(Account) == 1
    assert len(fake_s2.calls) == 1


def test_the_same_key_with_another_account_type_is_refused(client, fake_s2):
    me = register_user(client)
    headers = {**auth_header(token_for(client)), **KEY}
    client.post(ACCOUNTS, json={"user_id": me["id"]}, headers=headers)
    response = client.post(ACCOUNTS, json={"user_id": me["id"], "account_type": "SAVINGS"}, headers=headers)
    assert response.status_code == 409
    assert response.json()["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert count(Account) == 1


def test_the_keys_of_two_users_are_separate(client, fake_s2):
    me = register_user(client)
    other = register_other_user(client)
    mine = client.post(ACCOUNTS, json={"user_id": me["id"]}, headers={**auth_header(token_for(client)), **KEY})
    other_token = token_for(client, national_code="0499370899")
    theirs = client.post(ACCOUNTS, json={"user_id": other["id"]}, headers={**auth_header(other_token), **KEY})
    assert mine.status_code == theirs.status_code == 201
    assert mine.json()["id"] != theirs.json()["id"]
    assert "Idempotent-Replay" not in theirs.headers
    assert count(Account) == 2


def test_a_repeated_request_is_answered_even_when_the_limit_is_reached(client, fake_s2, monkeypatch):
    monkeypatch.setattr(accounts_router, "MAX_ACCOUNTS_PER_USER", 1)
    me = register_user(client)
    headers = auth_header(token_for(client))
    assert client.post(ACCOUNTS, json={"user_id": me["id"]}, headers={**headers, **KEY}).status_code == 201
    assert client.post(ACCOUNTS, json={"user_id": me["id"]}, headers={**headers, **KEY}).status_code == 201
    assert client.post(ACCOUNTS, json={"user_id": me["id"]}, headers=headers).status_code == 409
    assert count(Account) == 1
