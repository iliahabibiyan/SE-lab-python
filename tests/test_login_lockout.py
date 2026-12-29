import ipaddress
from datetime import timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import update

import app.lockout as lockout
from app.database import SessionLocal
from app.lockout import MAX_FAILED_ATTEMPTS
from app.models import LoginAttempt
from app.utils import utcnow
from tests.helpers import login, register_user

UNKNOWN = "0499370899"


@pytest.fixture
def from_address(monkeypatch):
    """Call it to say from which address the next requests come."""
    current = {"address": "10.0.0.1"}
    monkeypatch.setattr("app.routers.auth.client_address", lambda request: current["address"])
    return lambda address: current.update(address=address)


def fail_login(client, times: int, **kwargs) -> list[int]:
    return [login(client, password="wrong-password", **kwargs).status_code for _ in range(times)]


def test_login_is_locked_after_5_wrong_passwords(client):
    register_user(client)
    assert MAX_FAILED_ATTEMPTS == 5
    assert fail_login(client, 5) == [401] * 5

    response = login(client)  # even the correct password is refused while locked
    assert response.status_code == 429
    body = response.json()
    assert body["code"] == "LOGIN_TEMPORARILY_LOCKED"
    assert body["retry_after_seconds"] > 0
    assert int(response.headers["Retry-After"]) == body["retry_after_seconds"]
    assert response.headers["content-type"].startswith("application/problem+json")


def test_a_stranger_does_not_lock_the_customer_out(client, from_address):
    register_user(client)
    from_address("203.0.113.9")  # the stranger
    assert fail_login(client, 6) == [401] * 5 + [429]
    from_address("10.0.0.1")  # the customer
    assert login(client).status_code == 200


def test_guessing_from_many_addresses_locks_the_code(client, from_address, monkeypatch):
    monkeypatch.setattr(lockout, "MAX_FAILED_PER_CODE", 6)
    register_user(client)
    for address in ("203.0.113.1", "203.0.113.2"):
        from_address(address)
        assert fail_login(client, 3) == [401] * 3
    from_address("203.0.113.3")
    assert login(client).status_code == 429


def test_successful_login_resets_the_counter(client):
    register_user(client)
    assert fail_login(client, 4) == [401] * 4
    assert login(client).status_code == 200
    assert fail_login(client, 4) == [401] * 4  # counting started again from zero
    assert login(client).status_code == 200


def test_lock_expires(client):
    register_user(client)
    fail_login(client, 5)
    assert login(client).status_code == 429
    with SessionLocal() as db:  # simulate 15 minutes later
        db.execute(update(LoginAttempt).values(locked_until=utcnow() - timedelta(minutes=1)))
        db.commit()
    assert login(client).status_code == 200


def test_an_unknown_national_code_answers_like_a_known_one(client):
    register_user(client)
    known = fail_login(client, 7)
    unknown = fail_login(client, 7, national_code=UNKNOWN)
    assert known == unknown == [401] * 5 + [429] * 2  # the lock does not tell which code is registered


def test_other_users_are_not_affected(client):
    register_user(client)
    register_user(client, national_code=UNKNOWN, phone_number="09121234567")
    fail_login(client, 5)
    assert login(client).status_code == 429
    assert login(client, national_code=UNKNOWN).status_code == 200


@pytest.mark.parametrize(
    "peer,expected", [("172.18.0.5", "203.0.113.7"), ("198.51.100.4", "198.51.100.4"), ("testclient", "testclient")]
)
def test_only_a_trusted_proxy_may_name_the_address(monkeypatch, peer, expected):
    monkeypatch.setattr(lockout, "TRUSTED_PROXIES", [ipaddress.ip_network("172.16.0.0/12")])
    request = SimpleNamespace(client=SimpleNamespace(host=peer), headers={"X-Real-IP": "203.0.113.7"})
    assert lockout.client_address(request) == expected
