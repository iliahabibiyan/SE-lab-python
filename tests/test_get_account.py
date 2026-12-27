from app.database import SessionLocal
from app.iban import is_valid_sheba
from app.models import Account
from app.seed import ACCOUNTS, DEMO_PASSWORD, USERS, seed_demo_data
from tests.fake_s2 import FakeS2Client
from tests.helpers import auth_header, login, make_admin, register_other_user, register_user, token_for

URL = "/api/v1/accounts"
SHEBA = "IR740990000000000000000001"


def create_account(user_id: str, status: str = "ACTIVE", sheba: str = SHEBA) -> str:
    """Insert an account straight into the database and return its id."""
    with SessionLocal() as db:
        account = Account(user_id=user_id, sheba_number=sheba, status=status)
        db.add(account)
        db.commit()
        db.refresh(account)
        return account.id


def test_the_owner_gets_the_account(client):
    user = register_user(client)
    account_id = create_account(user["id"])
    response = client.get(f"{URL}/{account_id}", headers=auth_header(token_for(client)))
    assert response.status_code == 200
    assert response.json() == {
        "id": account_id,
        "user_id": user["id"],
        "sheba_number": SHEBA,
        "status": "ACTIVE",
        "account_type": "CURRENT",
        "currency": "IRR",
    }


def test_get_account_shows_the_status(client):
    user = register_user(client)
    account_id = create_account(user["id"], status="BLOCKED")
    response = client.get(f"{URL}/{account_id}", headers=auth_header(token_for(client)))
    assert response.json()["status"] == "BLOCKED"


def test_staff_can_get_the_account_of_a_customer(client):
    register_user(client)
    other = register_other_user(client)
    account_id = create_account(other["id"])
    make_admin()  # the first user becomes staff
    response = client.get(f"{URL}/{account_id}", headers=auth_header(token_for(client)))
    assert response.status_code == 200
    assert response.json()["user_id"] == other["id"]


def test_a_customer_gets_404_for_the_account_of_somebody_else(client):
    register_user(client)
    other = register_other_user(client)
    account_id = create_account(other["id"])
    response = client.get(f"{URL}/{account_id}", headers=auth_header(token_for(client)))
    assert response.status_code == 404  # the same answer as for an id that does not exist
    assert response.json()["code"] == "NOT_FOUND"


def test_get_account_needs_a_token(client):
    user = register_user(client)
    account_id = create_account(user["id"])
    response = client.get(f"{URL}/{account_id}")
    assert response.status_code == 401
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == "UNAUTHORIZED"


def test_get_account_not_found(client):
    register_user(client)
    response = client.get(f"{URL}/00000000-0000-7000-8000-000000000000", headers=auth_header(token_for(client)))
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == "NOT_FOUND"


def test_get_account_with_invalid_id(client):
    register_user(client)
    response = client.get(f"{URL}/not-a-uuid", headers=auth_header(token_for(client)))
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.json()["errors"][0]["field"] == "account_id"


def test_seed_creates_the_demo_accounts_and_can_run_twice(client):
    seed_demo_data()
    seed_demo_data()  # must not fail or duplicate anything
    admin = next(user for user in USERS if user.get("role") == "ADMIN")
    tokens = login(client, national_code=admin["national_code"], password=DEMO_PASSWORD).json()
    headers = auth_header(tokens["access_token"])
    for account in ACCOUNTS:
        response = client.get(f"{URL}/{account['id']}", headers=headers)
        assert response.status_code == 200
        assert response.json()["sheba_number"] == account["sheba_number"]
        assert response.json()["status"] == account["status"]


def test_seed_tells_s2_about_the_demo_accounts(client, monkeypatch):
    fake = FakeS2Client()
    monkeypatch.setenv("S2_BASE_URL", "http://s2.test")
    monkeypatch.setattr("app.seed.get_s2_client", lambda: fake)
    seed_demo_data()
    assert {call[0] for call in fake.calls} == {account["id"] for account in ACCOUNTS}
    blocked = [account["id"] for account in ACCOUNTS if account["status"] == "BLOCKED"]
    assert [(call[0], call[1]) for call in fake.status_calls] == [(account_id, False) for account_id in blocked]


def test_seed_still_works_when_s2_is_down(client, monkeypatch):
    fake = FakeS2Client(down=True)
    monkeypatch.setenv("S2_BASE_URL", "http://s2.test")
    monkeypatch.setattr("app.seed.get_s2_client", lambda: fake)
    seed_demo_data()  # must not raise
    assert len(fake.calls) == len(ACCOUNTS)


def test_seed_does_not_call_s2_when_it_is_not_configured(client, monkeypatch):
    fake = FakeS2Client()
    monkeypatch.delenv("S2_BASE_URL", raising=False)
    monkeypatch.setattr("app.seed.get_s2_client", lambda: fake)
    seed_demo_data()
    assert fake.calls == []


def test_seed_creates_an_admin_who_can_log_in(client):
    seed_demo_data()
    admins = [user for user in USERS if user.get("role") == "ADMIN"]
    assert len(admins) == 1
    tokens = login(client, national_code=admins[0]["national_code"], password=DEMO_PASSWORD)
    assert tokens.status_code == 200
    me = client.get("/api/v1/auth/me", headers=auth_header(tokens.json()["access_token"]))
    assert me.json()["role"] == "ADMIN"


def test_the_demo_data_has_two_active_accounts_of_two_customers(client):
    """An internal transfer needs a source and a destination that are both ACTIVE (milestone M7)."""
    active = [account for account in ACCOUNTS if account["status"] == "ACTIVE"]
    assert len(active) >= 2
    assert len({account["user_id"] for account in active}) >= 2
    assert all(is_valid_sheba(account["sheba_number"]) for account in ACCOUNTS)
