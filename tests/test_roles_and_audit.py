"""Only the admin gives roles, there is one admin, and every change leaves a row in audit_log."""

import json

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import AuditEntry, User
from app.seed import USERS, seed_demo_data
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


def role_url(user_id: str) -> str:
    return f"/api/v1/users/{user_id}/role"


def stored_role(user_id: str) -> str:
    with SessionLocal() as db:
        return db.get(User, user_id).role


def audit_rows() -> list[tuple]:
    with SessionLocal() as db:
        rows = db.scalars(select(AuditEntry).order_by(AuditEntry.created_at))
        return [
            (r.action, r.actor_id, r.target_id, r.old_value, r.new_value, r.reason)
            for r in rows
            if r.action not in ("user_registered", "account_opened")  # they have their own tests (test_creation_events)
        ]


def admin_and_customer(client):
    admin = register_user(client)
    customer = register_other_user(client)
    update_user(NATIONAL_CODE, role="ADMIN")
    return admin, customer, auth_header(token_for(client))


def test_the_admin_makes_an_officer_and_takes_the_role_back(client):
    admin, customer, headers = admin_and_customer(client)
    officer = auth_header(token_for(client, national_code=OTHER_NATIONAL_CODE))

    response = client.patch(role_url(customer["id"]), json={"role": "OFFICER"}, headers=headers)
    assert response.status_code == 200
    assert response.json()["role"] == "OFFICER"
    # the same token: the role is read from the database at every request
    assert client.get(f"/api/v1/users/{admin['id']}", headers=officer).status_code == 404

    client.patch(role_url(customer["id"]), json={"role": "USER"}, headers=headers)
    status_url = f"/api/v1/users/{admin['id']}/status"  # a staff action: not allowed any more
    assert client.patch(status_url, json={"status": "BLOCKED"}, headers=officer).status_code == 403
    assert [row[0] for row in audit_rows()] == ["user_role_changed", "user_role_changed"]


@pytest.mark.parametrize("role", ["USER", "OFFICER"])
def test_nobody_else_gives_roles(client, role):
    register_user(client)
    other = register_other_user(client)
    update_user(NATIONAL_CODE, role=role)
    response = client.patch(role_url(other["id"]), json={"role": "OFFICER"}, headers=auth_header(token_for(client)))
    assert response.status_code == 403
    assert stored_role(other["id"]) == "USER"


def test_the_admin_keeps_his_role_and_can_not_make_a_second_admin(client):
    admin, customer, headers = admin_and_customer(client)
    assert client.patch(role_url(admin["id"]), json={"role": "USER"}, headers=headers).status_code == 409
    assert client.patch(role_url(customer["id"]), json={"role": "ADMIN"}, headers=headers).status_code == 400
    assert (stored_role(admin["id"]), stored_role(customer["id"])) == ("ADMIN", "USER")


def test_the_database_allows_only_one_admin(client):
    register_user(client)
    register_other_user(client)
    update_user(NATIONAL_CODE, role="ADMIN")
    with pytest.raises(IntegrityError):
        update_user(OTHER_NATIONAL_CODE, role="ADMIN")


def test_the_demo_data_does_not_add_a_second_admin(client):
    register_user(client)
    update_user(NATIONAL_CODE, role="ADMIN")
    seed_demo_data()
    with SessionLocal() as db:
        admins = list(db.scalars(select(User.national_code).where(User.role == "ADMIN")))
        demo_codes = set(db.scalars(select(User.national_code)))
    assert admins == [NATIONAL_CODE]
    assert {user["national_code"] for user in USERS} <= demo_codes  # the other demo users are there


def test_status_changes_keep_who_and_why(client):
    admin, customer, headers = admin_and_customer(client)
    account_id = create_account(customer["id"])

    url = f"/api/v1/users/{customer['id']}/status"
    client.patch(url, json={"status": "BLOCKED", "reason": " court order "}, headers=headers)
    url = f"/api/v1/accounts/{account_id}/status"
    client.patch(url, json={"status": "BLOCKED", "reason": "fraud"}, headers=headers)
    client.patch(url, json={"status": "BLOCKED"}, headers=headers)  # no change: no row
    client.put(f"/api/v1/accounts/{account_id}/transfer-limit", json={"amount": 5}, headers=headers)

    assert audit_rows() == [
        ("user_status_changed", admin["id"], customer["id"], "ACTIVE", "BLOCKED", "court order"),
        ("account_status_changed", admin["id"], account_id, "ACTIVE", "BLOCKED", "fraud"),
        ("transfer_limit_changed", admin["id"], account_id, "50000000", "5", None),
    ]


def test_a_contact_change_keeps_only_the_changed_fields(client):
    me = register_user(client)
    headers = auth_header(token_for(client))
    body = {"phone_number": "09129998877", "address": me["address"], "postal_code": me["postal_code"]}
    client.put(f"/api/v1/users/{me['id']}", json=body, headers=headers)
    client.put(f"/api/v1/users/{me['id']}", json=body, headers=headers)  # nothing changes the second time

    (row,) = audit_rows()
    assert row[:3] == ("contact_updated", me["id"], me["id"])
    assert json.loads(row[3]) == {"phone_number": "0912*****89"}  # masked (me: 09123456789)
    assert json.loads(row[4]) == {"phone_number": "0912*****77"}
