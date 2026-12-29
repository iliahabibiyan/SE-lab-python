import os
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import func, select, text

from app.iban import build_sheba
from app.models import Account, User
from tests.helpers import NATIONAL_CODE, auth_header, login, valid_payload

pytestmark = pytest.mark.postgres

REPEAT = int(
    os.getenv("CONCURRENCY_REPEAT", "20")
)  # every scenario is run this many times (a race shows only sometimes)
WORKERS = 10


def fire(requests):
    """Run the requests at the same moment: a barrier holds every thread until all are ready. Returns the codes."""
    barrier = threading.Barrier(len(requests))

    def run(request):
        barrier.wait()
        return request().status_code

    with ThreadPoolExecutor(max_workers=len(requests)) as pool:
        return list(pool.map(run, requests))


def count_active(session_factory, user_id: str) -> int:
    with session_factory() as db:
        return db.scalar(
            select(func.count()).select_from(Account).where(Account.user_id == user_id, Account.status == "ACTIVE")
        )


def reset_accounts(session_factory, user_id: str, active: int, inactive: int = 0) -> list[str]:
    """Delete the accounts of the user and insert `active` ACTIVE and `inactive` INACTIVE ones.
    Returns the inactive ids."""
    with session_factory() as db:
        db.execute(text("DELETE FROM accounts WHERE user_id = :id"), {"id": user_id})
        statuses = ["ACTIVE"] * active + ["INACTIVE"] * inactive
        accounts = [
            Account(user_id=user_id, sheba_number=build_sheba(f"{n:019d}"), status=s) for n, s in enumerate(statuses)
        ]
        db.add_all(accounts)
        db.commit()
        return [a.id for a in accounts if a.status == "INACTIVE"]


def test_ten_parallel_requests_open_only_one_more_account(pg_client, pg_session_factory):
    """ACC-BR-03: at most five ACTIVE accounts. The customer has four; ten requests (ten keys) come together."""
    user = pg_client.post("/api/v1/users", json=valid_payload()).json()
    headers = auth_header(login(pg_client).json()["access_token"])
    for run in range(REPEAT):
        reset_accounts(pg_session_factory, user["id"], active=4)

        def open_account(n, run=run):
            return pg_client.post(
                "/api/v1/accounts",
                json={"user_id": user["id"]},
                headers={**headers, "Idempotency-Key": f"cap-{run}-{n}"},
            )

        codes = Counter(fire([lambda n=n: open_account(n) for n in range(WORKERS)]))
        assert codes == {201: 1, 409: WORKERS - 1}, f"run {run}: {dict(codes)}"
        assert count_active(pg_session_factory, user["id"]) == 5, f"run {run}"


def test_ten_parallel_registrations_with_one_national_code_create_one_user(pg_client, pg_session_factory):
    """ACC-FR-01: a national code is registered once. Ten requests (ten keys) with the same code come together."""
    for run in range(REPEAT):
        with pg_session_factory() as db:
            db.execute(text("DELETE FROM users WHERE national_code = :code"), {"code": NATIONAL_CODE})
            # every run makes 9 refused registrations; after 10 from one address the service stops them (429). That
            # limit has its own test (test_register_user), so each run starts from zero here
            db.execute(text("DELETE FROM login_attempts"))
            db.commit()

        def register(n, run=run):
            return pg_client.post("/api/v1/users", json=valid_payload(), headers={"Idempotency-Key": f"reg-{run}-{n}"})

        codes = Counter(fire([lambda n=n: register(n) for n in range(WORKERS)]))
        assert codes == {201: 1, 409: WORKERS - 1}, f"run {run}: {dict(codes)}"
        with pg_session_factory() as db:
            users = db.scalar(select(func.count()).select_from(User).where(User.national_code == NATIONAL_CODE))
        assert users == 1, f"run {run}"


def test_two_parallel_reactivations_do_not_pass_the_cap(pg_client, pg_session_factory):
    """The same rule through another door: four ACTIVE and two INACTIVE accounts; both INACTIVE ones are reactivated."""
    user = pg_client.post("/api/v1/users", json=valid_payload()).json()
    headers = auth_header(login(pg_client).json()["access_token"])  # the owner reactivates his own accounts
    for run in range(REPEAT):
        inactive = reset_accounts(pg_session_factory, user["id"], active=4, inactive=2)

        def reactivate(account_id):
            return pg_client.patch(f"/api/v1/accounts/{account_id}/status", json={"status": "ACTIVE"}, headers=headers)

        codes = Counter(fire([lambda a=a: reactivate(a) for a in inactive]))
        assert codes == {200: 1, 409: 1}, f"run {run}: {dict(codes)}"
        assert count_active(pg_session_factory, user["id"]) == 5, f"run {run}"
