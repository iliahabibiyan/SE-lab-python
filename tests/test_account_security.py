"""Logout, password change, one-time refresh tokens, registration rules and the audit log."""

from datetime import date, timedelta

import pytest

from tests.contract_helpers import assert_matches_contract
from tests.helpers import (
    NATIONAL_CODE,
    OTHER_NATIONAL_CODE,
    PASSWORD,
    auth_header,
    login,
    make_admin,
    register_other_user,
    register_user,
    token_for,
    valid_payload,
)

API = "/api/v1"
NEW_PASSWORD = "An0ther-pass2"


def signed_in(client) -> tuple[dict, dict]:
    register_user(client)
    tokens = login(client).json()
    return tokens, auth_header(tokens["access_token"])


def refresh(client, token: str):
    return client.post(f"{API}/auth/refresh", json={"refresh_token": token})


# ---------- logout ----------
def test_logout_ends_every_session(client):
    tokens, headers = signed_in(client)

    assert client.post(f"{API}/auth/logout", headers=headers).status_code == 204

    assert client.get(f"{API}/auth/me", headers=headers).status_code == 401
    assert refresh(client, tokens["refresh_token"]).status_code == 401
    assert login(client).status_code == 200  # a new login works as before


def test_logout_needs_a_token(client):
    assert client.post(f"{API}/auth/logout").status_code == 401


# ---------- one-time refresh tokens ----------
def test_a_refresh_token_works_only_once_and_a_second_use_ends_the_sessions(client):
    tokens, _ = signed_in(client)
    first = refresh(client, tokens["refresh_token"])
    assert first.status_code == 200

    again = refresh(client, tokens["refresh_token"])  # somebody else has a copy

    assert again.status_code == 401
    newer = auth_header(first.json()["access_token"])
    assert client.get(f"{API}/auth/me", headers=newer).status_code == 401


# ---------- password ----------
def change(client, headers, current: str, new: str):
    body = {"current_password": current, "new_password": new}
    return client.post(f"{API}/users/me/password", json=body, headers=headers)


def test_the_password_can_be_changed_and_the_old_sessions_end(client):
    _, headers = signed_in(client)

    assert change(client, headers, PASSWORD, NEW_PASSWORD).status_code == 204

    assert client.get(f"{API}/auth/me", headers=headers).status_code == 401
    assert login(client).status_code == 401
    assert login(client, password=NEW_PASSWORD).status_code == 200


@pytest.mark.parametrize(
    "current,new,field",
    [
        ("wrong-password1", NEW_PASSWORD, "current_password"),
        (PASSWORD, PASSWORD, "new_password"),
        (PASSWORD, "onlyletters", "new_password"),
        (PASSWORD, "1234567890", "new_password"),
    ],
)
def test_a_password_change_that_is_refused_changes_nothing(client, current, new, field):
    _, headers = signed_in(client)

    response = change(client, headers, current, new)

    assert_matches_contract(response, "changeOwnPassword", 400)
    assert response.json()["errors"][0]["field"] == field
    assert client.get(f"{API}/auth/me", headers=headers).status_code == 200
    assert login(client).status_code == 200


# ---------- registration rules ----------
@pytest.mark.parametrize(
    "change_of_payload,field",
    [
        ({"password": "onlyletters"}, "password"),
        ({"password": "1234567890"}, "password"),
        ({"birth_date": (date.today() - timedelta(days=17 * 365)).isoformat()}, "birth_date"),
    ],
)
def test_weak_passwords_and_minors_are_refused(client, change_of_payload, field):
    response = client.post(f"{API}/users", json=valid_payload(**change_of_payload))

    assert response.status_code == 400
    assert response.json()["errors"][0]["field"] == field


def test_a_phone_number_belongs_to_one_customer(client):
    me = register_user(client)
    other = register_other_user(client)
    third = valid_payload(national_code="0499370899")  # a new code with the phone number of the first user

    assert client.post(f"{API}/users", json=third).status_code == 409

    headers = auth_header(token_for(client, national_code=OTHER_NATIONAL_CODE))
    body = {"phone_number": me["phone_number"], "address": other["address"], "postal_code": other["postal_code"]}
    response = client.put(f"{API}/users/{other['id']}", json=body, headers=headers)
    assert response.status_code == 409
    assert me["phone_number"] not in response.text


# ---------- the audit log ----------
def test_only_the_admin_reads_the_audit_log_and_contact_details_are_masked(client):
    me = register_user(client)
    register_other_user(client)  # this customer is made the admin below
    mine = auth_header(token_for(client, national_code=NATIONAL_CODE))
    theirs = auth_header(token_for(client, national_code=OTHER_NATIONAL_CODE))
    body = {"phone_number": "09129998877", "address": me["address"], "postal_code": me["postal_code"]}
    client.put(f"{API}/users/{me['id']}", json=body, headers=mine)

    assert_matches_contract(client.get(f"{API}/audit-log", headers=theirs), "listAuditLog", 403)
    make_admin(OTHER_NATIONAL_CODE)
    response = client.get(f"{API}/audit-log", params={"target_id": me["id"]}, headers=theirs)

    assert_matches_contract(response, "listAuditLog", 200)
    assert [row["action"] for row in response.json()["items"]] == ["contact_updated", "user_registered"]
    assert "09129998877" not in response.text and me["phone_number"] not in response.text

    first = client.get(f"{API}/audit-log", params={"limit": 1}, headers=theirs).json()
    second = client.get(f"{API}/audit-log", params={"limit": 1, "cursor": first["next_cursor"]}, headers=theirs).json()
    assert first["items"][0]["id"] != second["items"][0]["id"]
