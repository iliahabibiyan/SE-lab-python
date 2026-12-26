"""Attack tests (session 12). Each one checks the status code and that nothing changed or leaked.

The rows of docs/threat-model.md point here.
"""

import base64
import json
import logging

import jwt
import pytest

from app.database import SessionLocal
from app.iban import build_sheba
from app.models import Account, User
from app.tokens import get_secret
from tests.helpers import (
    NATIONAL_CODE,
    OTHER_NATIONAL_CODE,
    auth_header,
    login,
    register_other_user,
    register_user,
    token_for,
)
from tests.test_get_account import create_account

ACCOUNTS = "/api/v1/accounts"
USERS = "/api/v1/users"
ME = "/api/v1/auth/me"
VICTIM_SHEBA = build_sheba("0000000000000000071")
ATTACKER_SHEBA = build_sheba("0000000000000000072")


def victim_and_attacker(client) -> tuple[dict, str, dict]:
    """A victim with an account, and the headers of another customer who owns an account too."""
    victim = register_user(client)
    attacker = register_other_user(client)
    victim_account = create_account(victim["id"], sheba=VICTIM_SHEBA)
    create_account(attacker["id"], sheba=ATTACKER_SHEBA)
    return victim, victim_account, auth_header(token_for(client, national_code=OTHER_NATIONAL_CODE))


def stored(model, key):
    with SessionLocal() as db:
        return db.get(model, key)


# ---------- somebody else's objects (BOLA) ----------
def test_a_customer_can_not_touch_the_account_of_another_one(client):
    _, account_id, attacker = victim_and_attacker(client)

    assert client.get(f"{ACCOUNTS}/{account_id}", headers=attacker).status_code == 404
    assert client.get(f"{ACCOUNTS}/{account_id}/transfer-limit", headers=attacker).status_code == 404
    url = f"{ACCOUNTS}/{account_id}/status"
    assert client.patch(url, json={"status": "INACTIVE"}, headers=attacker).status_code == 404
    found = client.get(ACCOUNTS, params={"sheba_number": VICTIM_SHEBA}, headers=attacker).json()["items"]
    assert found == []
    assert stored(Account, account_id).status == "ACTIVE"


def test_a_customer_can_not_pay_from_the_account_of_another_one(client):
    _, _, attacker = victim_and_attacker(client)
    body = {"source_sheba": VICTIM_SHEBA, "destination_sheba": ATTACKER_SHEBA}

    response = client.post(f"{ACCOUNTS}/transfer-check", json=body, headers=attacker)

    assert response.status_code == 404
    assert "owner_id" not in response.text and "limit" not in response.text


def test_without_a_token_nobody_learns_which_sheba_exists(client):
    victim_and_attacker(client)
    for source in (VICTIM_SHEBA, build_sheba("0000000000000000079")):
        body = {"source_sheba": source, "destination_sheba": ATTACKER_SHEBA}
        assert client.post(f"{ACCOUNTS}/transfer-check", json=body).status_code == 401


def test_a_customer_can_not_read_or_edit_the_profile_of_another_one(client):
    victim, _, attacker = victim_and_attacker(client)
    change = {"phone_number": "09120000000", "address": "Attacker St., No. 1", "postal_code": "1946813561"}

    assert client.get(f"{USERS}/{victim['id']}", headers=attacker).status_code == 404
    assert client.put(f"{USERS}/{victim['id']}", json=change, headers=attacker).status_code == 404
    assert stored(User, victim["id"]).phone_number == victim["phone_number"]


# ---------- a customer on staff endpoints ----------
def test_a_customer_can_not_use_the_staff_endpoints(client):
    victim, account_id, attacker = victim_and_attacker(client)

    calls = [
        client.patch(f"{USERS}/{victim['id']}/status", json={"status": "BLOCKED"}, headers=attacker),
        client.patch(f"{USERS}/{victim['id']}/role", json={"role": "OFFICER"}, headers=attacker),
        client.put(f"{ACCOUNTS}/{account_id}/transfer-limit", json={"amount": 0}, headers=attacker),
    ]

    assert [response.status_code for response in calls] == [403, 403, 403]
    assert (stored(User, victim["id"]).status, stored(User, victim["id"]).role) == ("ACTIVE", "USER")
    assert stored(Account, account_id).transfer_limit == 50_000_000


# ---------- forged identities ----------
def _part(data: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()


def forged_tokens(user_id: str) -> dict[str, str]:
    claims = {
        "iss": "labbank-s1",
        "aud": "labbank",
        "sub": user_id,
        "type": "access",
        "ver": 0,
        "exp": 4102444800,
    }
    signed = jwt.encode(claims, get_secret(), algorithm="HS256")
    header, _, signature = signed.split(".")
    return {
        "alg none": f"{_part({'alg': 'none', 'typ': 'JWT'})}.{_part(claims)}.",
        "changed payload": f"{header}.{_part({**claims, 'ver': 1})}.{signature}",
        "another secret": jwt.encode(claims, "x" * 40, algorithm="HS256"),
        "another algorithm": jwt.encode(claims, get_secret(), algorithm="HS512"),
        "wrong issuer": jwt.encode({**claims, "iss": "somebody-else"}, get_secret(), algorithm="HS256"),
        "wrong audience": jwt.encode({**claims, "aud": "another-bank"}, get_secret(), algorithm="HS256"),
        "no issuer": jwt.encode({k: v for k, v in claims.items() if k != "iss"}, get_secret(), algorithm="HS256"),
        "no audience": jwt.encode({k: v for k, v in claims.items() if k != "aud"}, get_secret(), algorithm="HS256"),
        "no expiry": jwt.encode({k: v for k, v in claims.items() if k != "exp"}, get_secret(), algorithm="HS256"),
        "expired": jwt.encode({**claims, "exp": 1000}, get_secret(), algorithm="HS256"),
    }


def test_forged_and_expired_tokens_all_get_the_same_401(client, caplog):
    user = register_user(client)
    caplog.set_level(logging.WARNING, logger="labbank")
    answers = set()

    for name, token in forged_tokens(user["id"]).items():
        response = client.get(ME, headers=auth_header(token))
        assert response.status_code == 401, name
        answers.add((response.json()["code"], response.json()["detail"]))
        assert token not in caplog.text, name  # the token is never logged

    assert answers == {("UNAUTHORIZED", "Token is not valid")}  # the answer does not say what was wrong
    assert "ExpiredSignatureError" in caplog.text  # the log does


# ---------- guessing the password ----------
def test_guessing_a_password_locks_the_login(client):
    register_user(client)

    statuses = [login(client, national_code=NATIONAL_CODE, password="wrong-password").status_code for _ in range(5)]
    locked = login(client)  # even the right password has to wait now

    assert statuses == [401] * 5
    assert locked.status_code == 429
    assert int(locked.headers["Retry-After"]) > 0
    assert "access_token" not in locked.text


@pytest.mark.parametrize("path", [ME, ACCOUNTS, USERS])
def test_protected_endpoints_need_a_token(client, path):
    assert client.get(path).status_code == 401
