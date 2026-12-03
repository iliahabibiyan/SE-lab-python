import pytest

from app.iban import build_sheba
from tests.helpers import (
    NATIONAL_CODE,
    auth_header,
    make_admin,
    register_other_user,
    register_user,
    to_persian_digits,
    token_for,
)
from tests.test_get_account import create_account

URL = "/api/v1/accounts"
SHEBA_A = build_sheba("0000000000000000011")
SHEBA_B = build_sheba("0000000000000000012")
SHEBA_C = build_sheba("0000000000000000013")


def two_users_with_accounts(client):
    """The default user owns an ACTIVE account, the other user owns a BLOCKED one."""
    me = register_user(client)
    other = register_other_user(client)
    mine = create_account(me["id"], sheba=SHEBA_A)
    theirs = create_account(other["id"], status="BLOCKED", sheba=SHEBA_B)
    return me, other, mine, theirs


def staff_headers(client) -> dict:
    make_admin(NATIONAL_CODE)
    return auth_header(token_for(client))


def ids(response) -> list[str]:
    return [item["id"] for item in response.json()["items"]]


# ---------- find by Sheba number ----------
def test_customer_finds_his_account_by_sheba(client):
    me, _, mine, _ = two_users_with_accounts(client)
    response = client.get(URL, params={"sheba_number": SHEBA_A}, headers=auth_header(token_for(client)))
    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {
                "id": mine,
                "user_id": me["id"],
                "sheba_number": SHEBA_A,
                "status": "ACTIVE",
                "account_type": "CURRENT",
                "currency": "IRR",
            }
        ],
        "next_cursor": None,
    }


def test_staff_finds_a_blocked_account_and_sees_its_status(client):
    _, other, _, theirs = two_users_with_accounts(client)
    response = client.get(URL, params={"sheba_number": SHEBA_B}, headers=staff_headers(client))
    assert ids(response) == [theirs]
    assert response.json()["items"][0]["status"] == "BLOCKED"
    assert response.json()["items"][0]["user_id"] == other["id"]


def test_customer_does_not_find_the_account_of_somebody_else(client):
    two_users_with_accounts(client)
    response = client.get(URL, params={"sheba_number": SHEBA_B}, headers=auth_header(token_for(client)))
    assert response.status_code == 200
    assert response.json()["items"] == []  # same answer as for an unknown Sheba: no hint


def test_unknown_but_valid_sheba_gives_an_empty_list(client):
    two_users_with_accounts(client)
    response = client.get(URL, params={"sheba_number": SHEBA_C}, headers=staff_headers(client))
    assert response.status_code == 200
    assert response.json() == {"items": [], "next_cursor": None}


@pytest.mark.parametrize(
    "bad_sheba",
    ["", "IR12", "GB740990000000000000000001", "IR740990000000000000000002", "IR74099000000000000000000a"],
)
def test_invalid_sheba_is_rejected(client, bad_sheba):
    two_users_with_accounts(client)
    response = client.get(URL, params={"sheba_number": bad_sheba}, headers=auth_header(token_for(client)))
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.json()["errors"][0]["field"] == "sheba_number"


def test_sheba_with_persian_digits_or_lower_case_is_accepted(client):
    _, _, mine, _ = two_users_with_accounts(client)
    headers = auth_header(token_for(client))
    for written in (to_persian_digits(SHEBA_A), SHEBA_A.lower(), f"  {SHEBA_A}  "):
        assert ids(client.get(URL, params={"sheba_number": written}, headers=headers)) == [mine], written


# ---------- list and filter ----------
def test_customer_lists_only_his_accounts(client):
    _, _, mine, _ = two_users_with_accounts(client)
    assert ids(client.get(URL, headers=auth_header(token_for(client)))) == [mine]


def test_customer_can_not_use_the_user_id_filter_to_see_other_accounts(client):
    _, other, _, _ = two_users_with_accounts(client)
    response = client.get(URL, params={"user_id": other["id"]}, headers=auth_header(token_for(client)))
    assert response.json()["items"] == []


def test_staff_lists_all_accounts_and_can_filter_by_owner(client):
    _, other, mine, theirs = two_users_with_accounts(client)
    headers = staff_headers(client)
    assert set(ids(client.get(URL, headers=headers))) == {mine, theirs}
    assert ids(client.get(URL, params={"user_id": other["id"]}, headers=headers)) == [theirs]


def test_pagination_with_cursor(client):
    me = register_user(client)
    created = [create_account(me["id"], sheba=build_sheba(f"00000000000000001{n}0")) for n in range(3)]
    headers = staff_headers(client)

    first = client.get(URL, params={"limit": 2}, headers=headers).json()
    assert len(first["items"]) == 2
    assert first["next_cursor"] == first["items"][1]["id"]
    second = client.get(URL, params={"limit": 2, "cursor": first["next_cursor"]}, headers=headers).json()
    assert len(second["items"]) == 1
    assert second["next_cursor"] is None
    listed = [item["id"] for item in first["items"] + second["items"]]
    assert listed == sorted(listed)
    assert set(listed) == set(created)


def test_limit_must_be_between_1_and_200(client):
    register_user(client)
    headers = auth_header(token_for(client))
    for limit in (0, 201):
        response = client.get(URL, params={"limit": limit}, headers=headers)
        assert response.status_code == 400
        assert response.json()["errors"][0]["field"] == "limit"
    assert client.get(URL, params={"limit": 200}, headers=headers).status_code == 200


def test_account_search_requires_login(client):
    two_users_with_accounts(client)
    assert client.get(URL, params={"sheba_number": SHEBA_A}).status_code == 401
    assert client.get(URL, headers=auth_header("not-a-jwt")).status_code == 401
