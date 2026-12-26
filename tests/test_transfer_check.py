from datetime import timedelta
from types import SimpleNamespace

import pytest

from app.database import SessionLocal
from app.iban import build_sheba
from app.models import Account
from app.tokens import _create_token, create_access_token, create_refresh_token
from app.utils import new_id
from tests.contract_helpers import assert_matches_contract
from tests.helpers import (
    NATIONAL_CODE,
    OTHER_NATIONAL_CODE,
    auth_header,
    make_admin,
    register_other_user,
    register_user,
    to_persian_digits,
    token_for,
    update_user,
)
from tests.test_get_account import create_account

URL = "/api/v1/accounts/transfer-check"
SOURCE = build_sheba("0000000000000000031")
DESTINATION = build_sheba("0000000000000000032")
UNKNOWN_LABBANK = build_sheba("0000000000000000039")
EXTERNAL = "IR850170000000000000000033"  # bank code 017: another bank
NOT_FOUND = {"found": False, "account_id": None, "active": None}
DEFAULT_LIMIT = {"amount": 50_000_000, "currency": "IRR"}


def setup(client, destination_status="ACTIVE") -> SimpleNamespace:
    """The default user owns the source account, the other user owns the destination account."""
    me = register_user(client)
    other = register_other_user(client)
    return SimpleNamespace(
        me=me,
        other=other,
        source_id=create_account(me["id"], sheba=SOURCE),
        destination_id=create_account(other["id"], status=destination_status, sheba=DESTINATION),
    )


def check(client, source=SOURCE, destination=DESTINATION, headers=None):
    body = {"source_sheba": source, "destination_sheba": destination}
    return client.post(URL, json=body, headers=headers if headers is not None else auth_header(token_for(client)))


# ---------- success ----------
def test_both_accounts_found(client):
    s = setup(client)
    response = check(client)
    assert_matches_contract(response, "checkTransferAccounts", 200)
    assert response.json() == {
        "source": {"account_id": s.source_id, "owner_id": s.me["id"], "active": True, "limit": DEFAULT_LIMIT},
        "destination": {"found": True, "account_id": s.destination_id, "active": True},
    }


def test_destination_not_found_still_answers_about_the_source(client):
    s = setup(client)
    response = check(client, destination=UNKNOWN_LABBANK)
    assert_matches_contract(response, "checkTransferAccounts", 200)
    assert response.json() == {
        "source": {"account_id": s.source_id, "owner_id": s.me["id"], "active": True, "limit": DEFAULT_LIMIT},
        "destination": NOT_FOUND,
    }


def test_the_source_always_names_its_real_owner(client):
    s = setup(client)
    assert check(client).json()["source"]["owner_id"] == s.me["id"]  # destination found
    assert check(client, destination=UNKNOWN_LABBANK).json()["source"]["owner_id"] == s.me["id"]  # not found
    assert check(client, destination=EXTERNAL).json()["source"]["owner_id"] == s.me["id"]  # another bank


def test_destination_in_another_bank_is_not_found(client):
    setup(client)
    assert check(client, destination=EXTERNAL).json()["destination"] == NOT_FOUND


def test_the_limit_of_the_source_is_returned(client):
    s = setup(client)
    with SessionLocal() as db:
        db.get(Account, s.source_id).transfer_limit = 123
        db.commit()
    assert check(client).json()["source"]["limit"] == {"amount": 123, "currency": "IRR"}


@pytest.mark.parametrize("status", ["BLOCKED", "INACTIVE"])
def test_destination_that_is_not_active_is_found_but_not_active(client, status):
    s = setup(client, destination_status=status)
    assert check(client).json()["destination"] == {"found": True, "account_id": s.destination_id, "active": False}


def test_destination_with_an_owner_that_is_not_active_is_not_active(client):
    s = setup(client)
    headers = auth_header(token_for(client))
    update_user(OTHER_NATIONAL_CODE, status="BLOCKED")
    destination = check(client, headers=headers).json()["destination"]
    assert destination == {"found": True, "account_id": s.destination_id, "active": False}


def test_source_account_that_is_not_active_is_reported_not_active(client):
    s = setup(client)
    with SessionLocal() as db:
        db.get(Account, s.source_id).status = "BLOCKED"
        db.commit()
    assert check(client).json()["source"]["active"] is False


def test_source_with_an_owner_that_is_not_active_is_reported_not_active(client):
    setup(client)
    headers = auth_header(token_for(client))
    update_user(NATIONAL_CODE, status="BLOCKED")  # blocked directly in the database; his token is still valid
    assert check(client, headers=headers).json()["source"]["active"] is False


# ---------- the order of the checks ----------
def test_who_asks_is_checked_before_the_source(client):
    setup(client)
    for headers in ({}, {"Authorization": "Bearer not-a-jwt"}):
        for source in (SOURCE, UNKNOWN_LABBANK):  # without a token nothing is said about the account
            response = check(client, source=source, headers=headers)
            assert_matches_contract(response, "checkTransferAccounts", 401)


def test_unknown_source_is_404(client):
    setup(client)
    response = check(client, source=UNKNOWN_LABBANK)
    assert_matches_contract(response, "checkTransferAccounts", 404)
    assert response.json()["code"] == "NOT_FOUND"


def test_source_in_another_bank_is_404(client):
    setup(client)
    assert check(client, source=EXTERNAL).status_code == 404


def test_a_missing_or_bad_token_is_401(client):
    s = setup(client)
    expired = _create_token(s.me["id"], "access", timedelta(seconds=-60))
    for header in (
        None,
        "Bearer not-a-jwt",
        "Basic dXNlcjpwYXNz",
        f"Bearer {expired}",
        f"Bearer {create_refresh_token(s.me['id'])}",  # a refresh token is not an access token
        f"Bearer {create_access_token(new_id())}",  # a user that does not exist
    ):
        headers = {} if header is None else {"Authorization": header}
        response = check(client, headers=headers)
        assert response.status_code == 401, header
        assert response.json()["code"] == "UNAUTHORIZED"
    assert_matches_contract(check(client, headers={}), "checkTransferAccounts", 401)


def test_the_token_of_somebody_else_is_404(client):
    setup(client)
    other_token = token_for(client, national_code=OTHER_NATIONAL_CODE)
    response = check(client, headers=auth_header(other_token))
    assert response.status_code == 404
    assert response.json()["detail"] == check(client, source=UNKNOWN_LABBANK).json()["detail"]


def test_a_staff_token_is_not_enough_for_the_account_of_a_customer(client):
    setup(client)
    make_admin(OTHER_NATIONAL_CODE)  # the other user becomes staff, but the source account is not his
    staff_token = token_for(client, national_code=OTHER_NATIONAL_CODE)
    assert check(client, headers=auth_header(staff_token)).status_code == 404


def test_a_revoked_token_is_401(client):
    setup(client)
    headers = auth_header(token_for(client))
    update_user(NATIONAL_CODE, token_version=1)  # what blocking a user does: all old tokens die
    assert check(client, headers=headers).status_code == 401


# ---------- bad input ----------
@pytest.mark.parametrize("bad_sheba", ["", "IR12", "GB740990000000000000000001", "IR74099000000000000000000a", 5, None])
def test_bad_shebas_are_400_before_anything_else(client, bad_sheba):
    setup(client)
    for body in (
        {"source_sheba": bad_sheba, "destination_sheba": DESTINATION},
        {"source_sheba": SOURCE, "destination_sheba": bad_sheba},
    ):
        response = client.post(URL, json=body, headers={})  # not even a token: the input is checked first
        assert_matches_contract(response, "checkTransferAccounts", 400)
        assert response.json()["code"] == "VALIDATION_ERROR"


def test_missing_fields_and_extra_fields_are_400(client):
    setup(client)
    headers = auth_header(token_for(client))
    assert client.post(URL, json={}, headers=headers).status_code == 400
    assert client.post(URL, json={"source_sheba": SOURCE}, headers=headers).status_code == 400
    body = {"source_sheba": SOURCE, "destination_sheba": DESTINATION, "amount": 5}
    assert client.post(URL, json=body, headers=headers).status_code == 400


def test_sheba_with_persian_digits_lower_case_or_spaces_is_accepted(client):
    setup(client)
    headers = auth_header(token_for(client))
    for written in (to_persian_digits(SOURCE), SOURCE.lower(), f"  {SOURCE}  "):
        assert check(client, source=written, headers=headers).status_code == 200, written
