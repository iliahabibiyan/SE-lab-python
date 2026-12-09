import pytest

from tests.helpers import (
    NATIONAL_CODE,
    OTHER_NATIONAL_CODE,
    auth_header,
    register_other_user,
    register_user,
    token_for,
    update_user,
)

URL = "/api/v1/users"
NEW_DATA = {"phone_number": "09129998877", "address": "Tehran, Enghelab St., No. 5", "postal_code": "1946813561"}


@pytest.mark.parametrize("role", ["ADMIN", "MANAGER", "OFFICER"])
def test_staff_sees_another_profile_and_finds_users(client, role):
    register_user(client)
    other = register_other_user(client)
    update_user(NATIONAL_CODE, role=role)
    headers = auth_header(token_for(client))

    assert client.get(f"{URL}/{other['id']}", headers=headers).status_code == 200
    found = client.get(URL, params={"national_code": OTHER_NATIONAL_CODE}, headers=headers).json()["items"]
    assert [user["id"] for user in found] == [other["id"]]


@pytest.mark.parametrize("role", ["MANAGER", "OFFICER"])
def test_only_an_admin_edits_the_profile_of_another_user(client, role):
    register_user(client)
    other = register_other_user(client)
    update_user(NATIONAL_CODE, role=role)
    response = client.put(f"{URL}/{other['id']}", json=NEW_DATA, headers=auth_header(token_for(client)))
    assert response.status_code == 403


def test_a_normal_user_still_sees_only_himself(client):
    me = register_user(client)
    other = register_other_user(client)
    headers = auth_header(token_for(client))
    assert client.get(f"{URL}/{other['id']}", headers=headers).status_code == 403
    assert [user["id"] for user in client.get(URL, headers=headers).json()["items"]] == [me["id"]]
