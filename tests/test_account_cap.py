import pytest

import app.routers.accounts as accounts_router
from tests.helpers import (
    NATIONAL_CODE,
    OTHER_NATIONAL_CODE,
    auth_header,
    register_other_user,
    register_user,
    token_for,
    update_user,
)

URL = "/api/v1/accounts"


def open_account(client, headers, user_id):
    return client.post(URL, json={"user_id": user_id}, headers=headers)


def set_status(client, headers, account_id, status):
    return client.patch(f"{URL}/{account_id}/status", json={"status": status}, headers=headers)


@pytest.fixture(autouse=True)
def small_cap(monkeypatch):
    monkeypatch.setattr(accounts_router, "MAX_ACCOUNTS_PER_USER", 2)


def customer_and_admin(client):
    """Returns (customer, customer headers, admin headers)."""
    register_user(client)
    customer = register_other_user(client)
    update_user(NATIONAL_CODE, role="ADMIN")
    admin = auth_header(token_for(client))
    return customer, auth_header(token_for(client, national_code=OTHER_NATIONAL_CODE)), admin


def test_only_active_accounts_count_for_the_cap(client):
    me, headers, admin = customer_and_admin(client)
    first = open_account(client, headers, me["id"]).json()["id"]
    assert open_account(client, headers, me["id"]).status_code == 201
    assert open_account(client, headers, me["id"]).status_code == 409  # two ACTIVE accounts: the cap

    assert set_status(client, admin, first, "BLOCKED").status_code == 200
    assert open_account(client, headers, me["id"]).status_code == 201  # a BLOCKED account does not count


@pytest.mark.parametrize("who", ["owner", "admin"])
def test_reactivating_an_account_must_not_pass_the_cap(client, who):
    me, headers, admin = customer_and_admin(client)
    actor = headers if who == "owner" else admin
    first = open_account(client, headers, me["id"]).json()["id"]
    set_status(client, actor, first, "INACTIVE")
    open_account(client, headers, me["id"])
    open_account(client, headers, me["id"])  # two ACTIVE accounts and one INACTIVE

    response = set_status(client, actor, first, "ACTIVE")
    assert response.status_code == 409
    assert response.json()["code"] == "CONFLICT"
    assert "active accounts" in response.json()["detail"]
