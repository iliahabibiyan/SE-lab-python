from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import func, select

from app.models import Account, User
from tests.helpers import auth_header, login, valid_payload

pytestmark = pytest.mark.postgres


def test_parallel_requests_with_one_key_create_one_user(pg_client, pg_session_factory):
    def register(_):
        return pg_client.post("/api/v1/users", json=valid_payload(), headers={"Idempotency-Key": "race-users"})

    with ThreadPoolExecutor(max_workers=6) as pool:
        responses = list(pool.map(register, range(6)))

    assert [response.status_code for response in responses] == [201] * 6
    assert len({response.json()["id"] for response in responses}) == 1  # everybody got the same user
    with pg_session_factory() as db:
        assert db.scalar(select(func.count()).select_from(User)) == 1


def test_parallel_requests_with_one_key_open_one_account(pg_client, pg_session_factory):
    user = pg_client.post("/api/v1/users", json=valid_payload()).json()
    headers = {**auth_header(login(pg_client).json()["access_token"]), "Idempotency-Key": "race-accounts"}

    def open_account(_):
        return pg_client.post("/api/v1/accounts", json={"user_id": user["id"]}, headers=headers)

    with ThreadPoolExecutor(max_workers=6) as pool:
        responses = list(pool.map(open_account, range(6)))

    assert [response.status_code for response in responses] == [201] * 6
    assert len({response.json()["id"] for response in responses}) == 1
    with pg_session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Account)) == 1
