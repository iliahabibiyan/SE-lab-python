import pytest
from sqlalchemy import select

from app.database import SessionLocal
from app.iban import build_sheba
from app.models import Account
from app.utils import new_id
from tests.helpers import (
    NATIONAL_CODE,
    OTHER_NATIONAL_CODE,
    auth_header,
    register_other_user,
    register_user,
    token_for,
    update_user,
)
from tests.test_get_account import create_account

URL = "/api/v1/accounts"
SHEBA = build_sheba("0000000000000000021")
DEFAULT_LIMIT = 50_000_000
MAX_LIMIT = 1_000_000_000_000


def limit_url(account_id: str) -> str:
    return f"{URL}/{account_id}/transfer-limit"


def stored_limit(account_id: str) -> int:
    with SessionLocal() as db:
        return db.scalar(select(Account.transfer_limit).where(Account.id == account_id))


def staff_headers(client, role: str = "ADMIN") -> dict:
    update_user(NATIONAL_CODE, role=role)
    return auth_header(token_for(client))


# ---------- reading the limit ----------
def test_a_new_account_has_the_default_limit(client):
    me = register_user(client)
    headers = auth_header(token_for(client))
    account_id = client.post(URL, json={"user_id": me["id"]}, headers=headers).json()["id"]
    response = client.get(limit_url(account_id), headers=headers)
    assert response.status_code == 200
    assert response.json() == {"amount": DEFAULT_LIMIT, "currency": "IRR"}


def test_customer_gets_404_for_the_account_of_somebody_else_and_for_an_unknown_one(client):
    register_user(client)
    other = register_other_user(client)
    theirs = create_account(other["id"], sheba=SHEBA)
    headers = auth_header(token_for(client))
    assert client.get(limit_url(theirs), headers=headers).status_code == 404
    assert client.get(limit_url(new_id()), headers=headers).status_code == 404  # the same answer: no hint


def test_staff_reads_the_limit_of_any_account(client):
    register_user(client)
    other = register_other_user(client)
    theirs = create_account(other["id"], sheba=SHEBA)
    assert client.get(limit_url(theirs), headers=staff_headers(client)).json()["amount"] == DEFAULT_LIMIT


def test_reading_needs_login_and_a_valid_id(client):
    me = register_user(client)
    account_id = create_account(me["id"], sheba=SHEBA)
    assert client.get(limit_url(account_id)).status_code == 401
    assert client.get(limit_url("not-a-uuid"), headers=auth_header(token_for(client))).status_code == 400


# ---------- changing the limit ----------
def account_of_a_customer(client) -> str:
    """The default user (who will be staff) is registered too; the account belongs to the other user."""
    register_user(client)
    customer = register_other_user(client)
    return create_account(customer["id"], sheba=SHEBA)


@pytest.mark.parametrize("role", ["ADMIN", "OFFICER"])
def test_staff_sets_the_limit(client, role):
    account_id = account_of_a_customer(client)
    headers = staff_headers(client, role)
    response = client.put(limit_url(account_id), json={"amount": 200_000_000}, headers=headers)
    assert response.status_code == 200
    assert response.json() == {"amount": 200_000_000, "currency": "IRR"}
    assert stored_limit(account_id) == 200_000_000
    assert client.get(limit_url(account_id), headers=headers).json()["amount"] == 200_000_000


@pytest.mark.parametrize("amount", [0, MAX_LIMIT])
def test_the_limits_of_the_range_are_accepted(client, amount):
    account_id = account_of_a_customer(client)
    response = client.put(limit_url(account_id), json={"amount": amount}, headers=staff_headers(client))
    assert response.status_code == 200
    assert stored_limit(account_id) == amount


@pytest.mark.parametrize("amount", [-1, MAX_LIMIT + 1, 5.5, "10", True, None])
def test_invalid_amounts_are_refused_and_nothing_changes(client, amount):
    me = register_user(client)
    account_id = create_account(me["id"], sheba=SHEBA)
    response = client.put(limit_url(account_id), json={"amount": amount}, headers=staff_headers(client))
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.json()["errors"][0]["field"] == "amount"
    assert stored_limit(account_id) == DEFAULT_LIMIT


def test_missing_amount_and_extra_fields_are_refused(client):
    me = register_user(client)
    account_id = create_account(me["id"], sheba=SHEBA)
    headers = staff_headers(client)
    assert client.put(limit_url(account_id), json={}, headers=headers).status_code == 400
    assert client.put(limit_url(account_id), json={"amount": 1, "currency": "USD"}, headers=headers).status_code == 400
    assert stored_limit(account_id) == DEFAULT_LIMIT


def test_a_customer_can_not_change_the_limit_even_of_his_own_account(client):
    me = register_user(client)
    account_id = create_account(me["id"], sheba=SHEBA)
    response = client.put(limit_url(account_id), json={"amount": 1}, headers=auth_header(token_for(client)))
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert stored_limit(account_id) == DEFAULT_LIMIT


def test_staff_can_not_change_the_limit_of_their_own_account(client):
    me = register_user(client)
    account_id = create_account(me["id"], sheba=SHEBA)
    response = client.put(limit_url(account_id), json={"amount": 1}, headers=staff_headers(client))
    assert response.status_code == 403
    assert stored_limit(account_id) == DEFAULT_LIMIT


def test_an_officer_gets_404_for_the_account_of_other_staff(client):
    account_id = account_of_a_customer(client)
    update_user(OTHER_NATIONAL_CODE, role="OFFICER")
    headers = staff_headers(client, "OFFICER")
    assert client.get(limit_url(account_id), headers=headers).status_code == 404
    assert client.put(limit_url(account_id), json={"amount": 1}, headers=headers).status_code == 404


def test_staff_gets_404_for_an_unknown_account_and_changing_needs_login(client):
    register_user(client)
    assert client.put(limit_url(new_id()), json={"amount": 1}, headers=staff_headers(client)).status_code == 404
    assert client.put(limit_url(new_id()), json={"amount": 1}).status_code == 401
