import json
import logging
import os
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.clients.s2_client import S2Client, S2Unavailable, get_s2_client
from app.database import get_db
from app.dependencies import get_current_user
from app.errors import ApiError
from app.iban import generate_sheba
from app.models import Account, User
from app.permissions import ensure_can_open_account
from app.schemas import AccountCreate, AccountResponse
from fastapi import APIRouter, Depends, Query, Request          # Query اضافه شود
from app.iban import generate_sheba, is_valid_sheba             # is_valid_sheba اضافه شود
from app.permissions import STAFF_ROLES, ensure_can_open_account  # STAFF_ROLES اضافه شود
from app.schemas import AccountCreate, AccountListResponse, AccountResponse  # AccountListResponse اضافه شود
from app.validators import normalize_digits                     # جدید (بعد از خط from app.schemas)

router = APIRouter(prefix="/api/v1/accounts", tags=["accounts"])
logger = logging.getLogger("labbank")

MAX_ACCOUNTS_PER_USER = int(os.getenv("MAX_ACCOUNTS_PER_USER", "5"))

ACCOUNT_NOT_FOUND = "Account not found"
USER_NOT_FOUND = "User not found"

@router.get("", response_model=AccountListResponse)
def list_accounts(
    sheba_number: str | None = Query(None, description="exact Sheba number"),
    user_id: UUID | None = Query(None, description="owner of the accounts"),
    limit: int = Query(50, ge=1, le=200),
    cursor: str | None = Query(None, description="next_cursor of the previous page"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """US7: find accounts by Sheba number and/or owner. A customer sees only his own accounts; staff see all."""
    query = select(Account).order_by(Account.id).limit(limit + 1)  # one extra row tells us if there is a next page
    if current_user.role not in STAFF_ROLES:
        query = query.where(Account.user_id == current_user.id)

    if sheba_number is not None:
        sheba = normalize_digits(sheba_number).upper()
        if not is_valid_sheba(sheba):
            raise ApiError(
                400,
                "VALIDATION_ERROR",
                "Invalid or incomplete input",
                extra={"errors": [{"field": "sheba_number", "message": "Sheba number is not valid"}]},
            )
        query = query.where(Account.sheba_number == sheba)
    if user_id is not None:
        query = query.where(Account.user_id == str(user_id))
    if cursor:
        query = query.where(Account.id > cursor)

    rows = db.scalars(query).all()
    next_cursor = rows[limit - 1].id if len(rows) > limit else None
    items = [AccountResponse.model_validate(account) for account in rows[:limit]]
    return AccountListResponse(items=items, next_cursor=next_cursor)


@router.get("/{account_id}", response_model=AccountResponse)
def get_account(account_id: UUID, db: Session = Depends(get_db)):
    """Details and status of an account. Service to service call (for example S2): no user token."""
    account = db.get(Account, str(account_id))
    if account is None:
        raise ApiError(404, "NOT_FOUND", ACCOUNT_NOT_FOUND)
    return account


@router.post("", response_model=AccountResponse, status_code=201)
def create_account(
    body: AccountCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    s2: S2Client = Depends(get_s2_client),
):
    """US6: open a new account for an ACTIVE user. A customer opens it for himself; staff for anybody."""
    owner_id = str(body.user_id)
    ensure_can_open_account(current_user, owner_id)  # before the lookup: no hint whether the id exists

    # with_for_update locks the row of the owner (PostgreSQL): two requests that open an account for the same user
    # at the same time wait for each other, so both can not pass the limit check below together.
    owner = db.get(User, owner_id, with_for_update=True)

    if owner is None:
        raise ApiError(404, "NOT_FOUND", USER_NOT_FOUND)
    if owner.status != "ACTIVE":
        raise ApiError(400, "USER_NOT_ACTIVE", "The owner of the account must be an ACTIVE user")

    accounts_of_owner = db.scalar(select(func.count()).select_from(Account).where(Account.user_id == owner_id))
    if accounts_of_owner >= MAX_ACCOUNTS_PER_USER:
        raise ApiError(409, "CONFLICT", f"A user can have at most {MAX_ACCOUNTS_PER_USER} accounts")

    for _ in range(5):  # a Sheba collision is practically impossible, but the database would refuse it
        account = Account(user_id=owner_id, sheba_number=generate_sheba(), account_type=body.account_type)
        db.add(account)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            continue
        db.refresh(account)
        try:
            s2.account_created(account.id, request.state.correlation_id)
        except S2Unavailable as error:  # S2 must not break opening an account (BO-05); retrying later is another task
            logger.warning(
                json.dumps(
                    {
                        "level": "WARNING",
                        "service": "S1-ACC",
                        "event": "s2_unavailable",
                        "correlation_id": request.state.correlation_id,
                        "account_id": account.id,
                        "error": str(error),
                    }
                )
            )
        return account
    raise ApiError(503, "SERVICE_UNAVAILABLE", "Could not generate a Sheba number; try again")
