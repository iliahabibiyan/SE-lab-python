import pytest

from app.clients.s2_client import get_s2_client
from app.database import SessionLocal
from app.iban import build_sheba
from app.models import Account, User
from app.utils import new_id
from main import app
from tests.contract_helpers import assert_matches_contract
from tests.fake_s2 import FakeS2Client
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
SHEBA_1 = build_sheba("0000000000000000041")
SHEBA_2 = build_sheba("0000000000000000042")
SHEBA_3 = build_sheba("0000000000000000043")


@pytest.fixture
def fake_s2():
    fake = FakeS2Client()
    app.dependency_overrides[get_s2_client] = lambda: fake
    yield fake
    app.dependency_overrides.clear()


def status_url(account_id: str) -> str:
    return f"{URL}/{account_id}/status"


def stored_status(account_id: str) -> str:
    with SessionLocal() as db:
        return db.get(Account, account_id).status


def user_status(national_code: str) -> str:
    with SessionLocal() as db:
        return db.query(User).filter(User.national_code == national_code).one().status


def staff_headers(client, role: str = "ADMIN") -> dict:
    update_user(NATIONAL_CODE, role=role)
    return auth_header(token_for(client))


def setup(client):
    """The default user owns two accounts, the other user owns one. Returns their ids."""
    me = register_user(client)
    other = register_other_user(client)
    first = create_account(me["id"], sheba=SHEBA_1)
    second = create_account(me["id"], sheba=SHEBA_2)
    third = create_account(other["id"], sheba=SHEBA_3)
    return first, second, third


# ---------- the change ----------
@pytest.mark.parametrize("role", ["ADMIN", "MANAGER", "OFFICER"])
def test_staff_blocks_and_activates_an_account_again(client, fake_s2, role):
    first, _, _ = setup(client)
    headers = staff_headers(client, role)

    blocked = client.patch(status_url(first), json={"status": "BLOCKED"}, headers=headers)
    assert_matches_contract(blocked, "updateAccountStatus", 200)
    assert blocked.json()["status"] == "BLOCKED"
    assert blocked.json()["id"] == first
    assert stored_status(first) == "BLOCKED"
    assert client.get(f"{URL}/{first}", headers=headers).json()["status"] == "BLOCKED"  # the owner and staff see it

    active = client.patch(status_url(first), json={"status": "ACTIVE"}, headers=headers)
    assert active.status_code == 200
    assert stored_status(first) == "ACTIVE"


def test_an_account_can_be_made_inactive(client, fake_s2):
    first, _, _ = setup(client)
    response = client.patch(status_url(first), json={"status": "INACTIVE"}, headers=staff_headers(client))
    assert response.status_code == 200
    assert stored_status(first) == "INACTIVE"


def test_the_same_status_changes_nothing_and_tells_nobody(client, fake_s2):
    first, _, _ = setup(client)
    response = client.patch(status_url(first), json={"status": "ACTIVE"}, headers=staff_headers(client))
    assert response.status_code == 200
    assert fake_s2.status_calls == []


# ---------- isolation of the account ----------
def test_blocking_one_account_does_not_touch_the_other_accounts_or_the_users(client, fake_s2):
    first, second, third = setup(client)
    client.patch(status_url(first), json={"status": "BLOCKED"}, headers=staff_headers(client))
    assert stored_status(first) == "BLOCKED"
    assert stored_status(second) == "ACTIVE"  # another account of the same user
    assert stored_status(third) == "ACTIVE"  # an account of another user
    assert user_status(NATIONAL_CODE) == "ACTIVE"  # the owner himself
    assert user_status(OTHER_NATIONAL_CODE) == "ACTIVE"


def test_transfer_check_shows_a_blocked_account_and_its_return_to_active(client, fake_s2):
    first, _, _ = setup(client)
    headers = staff_headers(client)
    body = {"source_sheba": SHEBA_1, "destination_sheba": SHEBA_3}

    client.patch(status_url(first), json={"status": "BLOCKED"}, headers=headers)
    assert client.post(f"{URL}/transfer-check", json=body, headers=headers).json()["source"]["active"] is False

    client.patch(status_url(first), json={"status": "ACTIVE"}, headers=headers)
    assert client.post(f"{URL}/transfer-check", json=body, headers=headers).json()["source"]["active"] is True


# ---------- S2 is told ----------
def test_s2_is_told_the_new_status_as_a_boolean(client, fake_s2):
    first, _, _ = setup(client)
    headers = staff_headers(client)
    client.patch(status_url(first), json={"status": "BLOCKED"}, headers={**headers, "X-Correlation-ID": "corr-8"})
    client.patch(status_url(first), json={"status": "ACTIVE"}, headers=headers)
    client.patch(status_url(first), json={"status": "INACTIVE"}, headers=headers)
    assert [(call[0], call[1]) for call in fake_s2.status_calls] == [(first, False), (first, True), (first, False)]
    assert fake_s2.status_calls[0][2] == "corr-8"  # the correlation id is passed on


def test_the_change_stays_saved_when_s2_is_down(client, fake_s2):
    first, _, _ = setup(client)
    fake_s2.down = True
    response = client.patch(status_url(first), json={"status": "BLOCKED"}, headers=staff_headers(client))
    assert response.status_code == 200  # no 500
    assert stored_status(first) == "BLOCKED"
    assert len(fake_s2.status_calls) == 1


# ---------- who may change it, and bad input ----------
def test_a_customer_can_not_change_a_status_even_of_his_own_account(client, fake_s2):
    first, _, third = setup(client)
    headers = auth_header(token_for(client))
    for account_id in (first, third):
        response = client.patch(status_url(account_id), json={"status": "BLOCKED"}, headers=headers)
        assert_matches_contract(response, "updateAccountStatus", 403)
        assert response.json()["code"] == "FORBIDDEN"
    assert (stored_status(first), stored_status(third)) == ("ACTIVE", "ACTIVE")
    assert fake_s2.status_calls == []


def test_changing_a_status_needs_login(client, fake_s2):
    first, _, _ = setup(client)
    assert client.patch(status_url(first), json={"status": "BLOCKED"}).status_code == 401
    assert stored_status(first) == "ACTIVE"


def test_unknown_and_malformed_account_ids(client, fake_s2):
    setup(client)
    headers = staff_headers(client)
    response = client.patch(status_url(new_id()), json={"status": "BLOCKED"}, headers=headers)
    assert_matches_contract(response, "updateAccountStatus", 404)
    response = client.patch(status_url("not-a-uuid"), json={"status": "BLOCKED"}, headers=headers)
    assert_matches_contract(response, "updateAccountStatus", 400)


@pytest.mark.parametrize("bad_status", ["DELETED", "blocked", "", None, 5, ["BLOCKED"]])
def test_invalid_statuses_are_refused_and_nothing_changes(client, fake_s2, bad_status):
    first, _, _ = setup(client)
    response = client.patch(status_url(first), json={"status": bad_status}, headers=staff_headers(client))
    assert_matches_contract(response, "updateAccountStatus", 400)
    assert response.json()["errors"][0]["field"] == "status"
    assert stored_status(first) == "ACTIVE"
    assert fake_s2.status_calls == []


def test_missing_status_and_extra_fields_are_refused(client, fake_s2):
    first, _, _ = setup(client)
    headers = staff_headers(client)
    assert client.patch(status_url(first), json={}, headers=headers).status_code == 400
    response = client.patch(status_url(first), json={"status": "BLOCKED", "user_id": new_id()}, headers=headers)
    assert response.status_code == 400
    assert stored_status(first) == "ACTIVE"
