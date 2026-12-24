"""A customer switches his own profile off (POST /users/me/deactivate); only the bank can switch it on again."""

import pytest
from sqlalchemy import select

from app.database import SessionLocal
from app.lockout import MAX_FAILED_ATTEMPTS
from app.models import Account, User
from tests.helpers import (
    NATIONAL_CODE,
    OTHER_NATIONAL_CODE,
    PASSWORD,
    auth_header,
    login,
    register_other_user,
    register_user,
    token_for,
    update_user,
)
from tests.test_get_account import create_account

URL = "/api/v1/users/me/deactivate"


def stored_user(national_code: str = NATIONAL_CODE) -> User:
    with SessionLocal() as db:
        return db.scalar(select(User).where(User.national_code == national_code))


def deactivate(client, headers, password: str = PASSWORD):
    return client.post(URL, json={"password": password}, headers=headers)


def test_a_customer_deactivates_himself_and_every_session_ends(client):
    me = register_user(client)
    account_id = create_account(me["id"])
    tokens = login(client).json()
    headers = auth_header(tokens["access_token"])

    response = deactivate(client, headers)
    assert response.status_code == 200
    assert response.json()["status"] == "INACTIVE"
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code == 401
    assert login(client).status_code == 403
    with SessionLocal() as db:
        assert db.get(Account, account_id).status == "ACTIVE"  # the accounts are not changed


def test_only_the_bank_can_activate_him_again(client):
    me = register_user(client)
    register_other_user(client)
    deactivate(client, auth_header(token_for(client)))
    update_user(OTHER_NATIONAL_CODE, role="OFFICER")
    officer = auth_header(token_for(client, national_code=OTHER_NATIONAL_CODE))

    response = client.patch(f"/api/v1/users/{me['id']}/status", json={"status": "ACTIVE"}, headers=officer)
    assert response.status_code == 200
    assert login(client).status_code == 200


def test_a_wrong_password_changes_nothing_and_keeps_the_session(client):
    register_user(client)
    headers = auth_header(token_for(client))
    response = deactivate(client, headers, "wrong-password")
    assert response.status_code == 400  # not 401: the page must not log the user out
    assert response.json()["errors"][0]["field"] == "password"
    assert stored_user().status == "ACTIVE"
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200


def test_wrong_passwords_lock_like_at_the_login(client):
    register_user(client)
    headers = auth_header(token_for(client))
    for _ in range(MAX_FAILED_ATTEMPTS):
        assert deactivate(client, headers, "wrong-password").status_code == 400
    response = deactivate(client, headers)  # even the right password has to wait
    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) > 0
    assert stored_user().status == "ACTIVE"


@pytest.mark.parametrize("role", ["ADMIN", "OFFICER"])
def test_staff_can_not_deactivate_themselves(client, role):
    register_user(client)
    update_user(NATIONAL_CODE, role=role)
    response = deactivate(client, auth_header(token_for(client)))
    assert response.status_code == 409
    assert stored_user().status == "ACTIVE"


def test_it_needs_login_and_only_the_known_fields(client):
    register_user(client)
    headers = auth_header(token_for(client))
    assert client.post(URL, json={"password": PASSWORD}).status_code == 401
    assert client.post(URL, json={}, headers=headers).status_code == 400
    extra = {"password": PASSWORD, "status": "BLOCKED"}
    assert client.post(URL, json=extra, headers=headers).status_code == 400
    assert stored_user().status == "ACTIVE"
