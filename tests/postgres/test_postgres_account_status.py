from concurrent.futures import ThreadPoolExecutor

import pytest

from app.clients.s2_client import get_s2_client
from app.iban import build_sheba
from app.models import Account, User
from main import app
from tests.fake_s2 import FakeS2Client
from tests.helpers import NATIONAL_CODE, OTHER_NATIONAL_CODE, auth_header, login, valid_payload

pytestmark = pytest.mark.postgres

SHEBA = build_sheba("0000000000000000051")


def test_parallel_status_changes_are_serialized_and_s2_is_told_once(pg_client, pg_session_factory):
    """Eight requests block the same account at the same moment. The row lock lets them run one after the other:
    the first one changes the status and tells S2, the other seven find BLOCKED already and change nothing."""
    fake = FakeS2Client()
    app.dependency_overrides[get_s2_client] = lambda: fake
    try:
        pg_client.post("/api/v1/users", json=valid_payload())  # the admin
        customer_data = valid_payload(national_code=OTHER_NATIONAL_CODE, phone_number="09121234567")
        customer = pg_client.post("/api/v1/users", json=customer_data).json()
        with pg_session_factory() as db:
            db.query(User).filter(User.national_code == NATIONAL_CODE).one().role = "ADMIN"
            account = Account(user_id=customer["id"], sheba_number=SHEBA)
            db.add(account)
            db.commit()
            account_id = account.id
        headers = auth_header(login(pg_client).json()["access_token"])

        def block(_):
            url = f"/api/v1/accounts/{account_id}/status"
            return pg_client.patch(url, json={"status": "BLOCKED"}, headers=headers).status_code

        with ThreadPoolExecutor(max_workers=8) as pool:
            codes = list(pool.map(block, range(8)))

        assert codes == [200] * 8
        assert len(fake.status_calls) == 1  # without the lock several requests would all see ACTIVE and tell S2
        with pg_session_factory() as db:
            assert db.get(Account, account_id).status == "BLOCKED"
    finally:
        app.dependency_overrides.pop(get_s2_client, None)
