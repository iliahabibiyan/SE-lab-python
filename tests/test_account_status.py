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


def set_stored_status(account_id: str, status: str) -> None:
    with SessionLocal() as db:
        db.get(Account, account_id).status = status
        db.commit()


def user_status(national_code: str) -> str:
    with SessionLocal() as db:
        return db.query(User).filter(User.national_code == national_code).one().status


def setup(client):
    """The customer (the other user) owns two accounts; the default user, who will be staff, owns one."""
    staff = register_user(client)
    customer = register_other_user(client)
    first = create_account(customer["id"], sheba=SHEBA_1)
    second = create_account(customer["id"], sheba=SHEBA_2)
    of_staff = create_account(staff["id"], sheba=SHEBA_3)
    return first, second, of_staff


def staff_headers(client, role: str = "ADMIN") -> dict:
    update_user(NATIONAL_CODE, role=role)
    return auth_header(token_for(client))


def customer_headers(client) -> dict:
    return auth_header(token_for(client, national_code=OTHER_NATIONAL_CODE))


def change(client, account_id: str, status: str, headers: dict):
    return client.patch(status_url(account_id), json={"status": status}, headers=headers)


# ---------- staff ----------
@pytest.mark.parametrize("role", ["ADMIN", "OFFICER"])
@pytest.mark.parametrize(
    "old,new",
    [
        ("ACTIVE", "INACTIVE"),
        ("ACTIVE", "BLOCKED"),
        ("INACTIVE", "ACTIVE"),
        ("INACTIVE", "BLOCKED"),
        ("BLOCKED", "ACTIVE"),
        ("BLOCKED", "INACTIVE"),
    ],
)
def test_staff_may_make_every_change(client, fake_s2, role, old, new):
    first, _, _ = setup(client)
    set_stored_status(first, old)
    response = change(client, first, new, staff_headers(client, role))
    assert_matches_contract(response, "updateAccountStatus", 200)
    assert response.json()["status"] == new
    assert stored_status(first) == new


def test_the_same_status_changes_nothing_and_tells_nobody(client, fake_s2):
    first, _, _ = setup(client)
    assert change(client, first, "ACTIVE", staff_headers(client)).status_code == 200
    assert fake_s2.status_calls == []


@pytest.mark.parametrize("other_role", ["ADMIN", "OFFICER"])
def test_an_officer_does_not_see_the_accounts_of_other_staff(client, fake_s2, other_role):
    first, _, _ = setup(client)
    update_user(OTHER_NATIONAL_CODE, role=other_role)  # the owner of `first` is staff now
    headers = staff_headers(client, "OFFICER")
    assert change(client, first, "BLOCKED", headers).status_code == 404
    assert client.get(f"{URL}/{first}", headers=headers).status_code == 404
    assert client.get(URL, params={"sheba_number": SHEBA_1}, headers=headers).json()["items"] == []
    assert stored_status(first) == "ACTIVE"


def test_staff_on_their_own_account_are_customers(client, fake_s2):
    _, _, of_staff = setup(client)
    headers = staff_headers(client, "OFFICER")
    assert change(client, of_staff, "BLOCKED", headers).status_code == 403
    set_stored_status(of_staff, "BLOCKED")
    assert change(client, of_staff, "ACTIVE", headers).status_code == 403
    assert stored_status(of_staff) == "BLOCKED"


# ---------- the owner ----------
def test_the_owner_switches_his_account_off_and_on(client, fake_s2):
    first, second, _ = setup(client)
    headers = customer_headers(client)

    off = change(client, first, "INACTIVE", headers)
    assert_matches_contract(off, "updateAccountStatus", 200)
    assert stored_status(first) == "INACTIVE"
    assert change(client, first, "ACTIVE", headers).status_code == 200
    assert stored_status(first) == "ACTIVE"
    assert stored_status(second) == "ACTIVE"
    assert [(call[0], call[1]) for call in fake_s2.status_calls] == [(first, False), (first, True)]


def test_the_owner_can_not_block_his_account(client, fake_s2):
    first, _, _ = setup(client)
    response = change(client, first, "BLOCKED", customer_headers(client))
    assert_matches_contract(response, "updateAccountStatus", 403)
    assert stored_status(first) == "ACTIVE"
    assert fake_s2.status_calls == []


@pytest.mark.parametrize("wanted", ["ACTIVE", "INACTIVE", "BLOCKED"])
def test_the_owner_can_not_move_a_blocked_account_anywhere(client, fake_s2, wanted):
    # INACTIVE is refused too: BLOCKED -> INACTIVE -> ACTIVE would be a way around the block
    first, _, _ = setup(client)
    set_stored_status(first, "BLOCKED")
    response = change(client, first, wanted, customer_headers(client))
    assert response.status_code == 403
    assert "blocked by the bank" in response.json()["detail"]
    assert stored_status(first) == "BLOCKED"
    assert fake_s2.status_calls == []


def test_a_customer_gets_404_for_the_account_of_somebody_else(client, fake_s2):
    _, _, of_staff = setup(client)
    response = change(client, of_staff, "INACTIVE", customer_headers(client))
    assert_matches_contract(response, "updateAccountStatus", 404)
    assert stored_status(of_staff) == "ACTIVE"


# ---------- isolation of the account ----------
def test_blocking_one_account_does_not_touch_the_other_accounts_or_the_users(client, fake_s2):
    first, second, of_staff = setup(client)
    change(client, first, "BLOCKED", staff_headers(client))
    assert stored_status(first) == "BLOCKED"
    assert stored_status(second) == "ACTIVE"  # another account of the same user
    assert stored_status(of_staff) == "ACTIVE"  # an account of another user
    assert user_status(NATIONAL_CODE) == "ACTIVE"
    assert user_status(OTHER_NATIONAL_CODE) == "ACTIVE"  # the owner himself


def test_transfer_check_shows_a_blocked_account_and_its_return_to_active(client, fake_s2):
    first, _, _ = setup(client)
    owner = customer_headers(client)  # transfer-check needs the token of the owner of the source
    staff = staff_headers(client)
    body = {"source_sheba": SHEBA_1, "destination_sheba": SHEBA_3}

    change(client, first, "BLOCKED", staff)
    assert client.post(f"{URL}/transfer-check", json=body, headers=owner).json()["source"]["active"] is False
    change(client, first, "ACTIVE", staff)
    assert client.post(f"{URL}/transfer-check", json=body, headers=owner).json()["source"]["active"] is True


# ---------- S2 is told ----------
def test_s2_is_told_the_new_status_as_a_boolean(client, fake_s2):
    first, _, _ = setup(client)
    headers = staff_headers(client)
    change(client, first, "BLOCKED", {**headers, "X-Correlation-ID": "corr-8"})
    change(client, first, "ACTIVE", headers)
    change(client, first, "INACTIVE", headers)
    assert [(call[0], call[1]) for call in fake_s2.status_calls] == [(first, False), (first, True), (first, False)]
    assert fake_s2.status_calls[0][2] == "corr-8"  # the correlation id is passed on


def test_the_change_stays_saved_when_s2_is_down(client, fake_s2):
    first, _, _ = setup(client)
    fake_s2.down = True
    response = change(client, first, "BLOCKED", staff_headers(client))
    assert response.status_code == 200  # no 500
    assert stored_status(first) == "BLOCKED"
    assert len(fake_s2.status_calls) == 1


# ---------- bad input ----------
def test_changing_a_status_needs_login(client, fake_s2):
    first, _, _ = setup(client)
    assert client.patch(status_url(first), json={"status": "BLOCKED"}).status_code == 401
    assert stored_status(first) == "ACTIVE"


def test_unknown_and_malformed_account_ids(client, fake_s2):
    setup(client)
    headers = staff_headers(client)
    assert_matches_contract(change(client, new_id(), "BLOCKED", headers), "updateAccountStatus", 404)
    assert_matches_contract(change(client, "not-a-uuid", "BLOCKED", headers), "updateAccountStatus", 400)


@pytest.mark.parametrize("bad_status", ["DELETED", "blocked", "", None, 5, ["BLOCKED"]])
def test_invalid_statuses_are_refused_and_nothing_changes(client, fake_s2, bad_status):
    first, _, _ = setup(client)
    response = change(client, first, bad_status, staff_headers(client))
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
