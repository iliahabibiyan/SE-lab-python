import json
import logging
import os
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.clients.s2_client import S2Client, S2Unavailable, get_s2_client
from app.database import get_db
from app.dependencies import get_current_user, require_roles
from app.errors import ApiError
from app.events import add_event
from app.iban import generate_sheba, is_valid_sheba
from app.idempotency import find_saved_answer, fingerprint_of, remember_answer
from app.models import Account, User
from app.permissions import (
    OFFICER,
    STAFF_ROLES,
    USER,
    can_see_user,
    ensure_can_open_account,
    ensure_can_set_account_status,
)
from app.s2_sync import mark_pending, send_soon
from app.schemas import (
    AccountCreate,
    AccountListResponse,
    AccountResponse,
    AccountStatusUpdate,
    MoneyResponse,
    TransferLimitUpdate,
)
from app.validators import normalize_digits

router = APIRouter(prefix="/api/v1/accounts", tags=["accounts"])
logger = logging.getLogger("labbank")

MAX_ACCOUNTS_PER_USER = int(os.getenv("MAX_ACCOUNTS_PER_USER", "5"))

require_staff = require_roles(*STAFF_ROLES)  # ADMIN and OFFICER

ACCOUNT_NOT_FOUND = "Account not found"
USER_NOT_FOUND = "User not found"


def count_active_accounts(db: Session, owner_id: str) -> int:
    """ACC-BR-03: a customer has at most MAX_ACCOUNTS_PER_USER ACTIVE accounts (the others do not count)."""
    return db.scalar(
        select(func.count()).select_from(Account).where(Account.user_id == owner_id, Account.status == "ACTIVE")
    )


@router.get("", response_model=AccountListResponse)
def list_accounts(
    sheba_number: str | None = Query(None, description="exact Sheba number"),
    user_id: UUID | None = Query(None, description="owner of the accounts"),
    limit: int = Query(50, ge=1, le=200),
    cursor: str | None = Query(None, description="next_cursor of the previous page"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """US7: find accounts by Sheba number and/or owner.

    A customer sees his own accounts, an officer those of the customers (and his own), the admin all.
    """
    query = select(Account).order_by(Account.id).limit(limit + 1)  # one extra row tells us if there is a next page
    if current_user.role not in STAFF_ROLES:
        query = query.where(Account.user_id == current_user.id)
    elif current_user.role == OFFICER:
        customers = select(User.id).where(User.role == USER)
        query = query.where(or_(Account.user_id == current_user.id, Account.user_id.in_(customers)))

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
def get_account(
    account_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Details and status of an account: for its owner and for staff (an officer: accounts of customers).

    A customer gets 404 for the account of somebody else, so nobody can find out which account ids exist.
    """
    return visible_account(db, account_id, current_user)


@router.post("", response_model=AccountResponse, status_code=201)
def create_account(
    body: AccountCreate,
    request: Request,
    idempotency_key: str | None = Header(None, alias="Idempotency-Key", min_length=1, max_length=255),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    s2: S2Client = Depends(get_s2_client),
):
    """US6: open a new account for an ACTIVE user. A customer opens it for himself; staff for others.

    With an Idempotency-Key a repeated request gets the first answer again (header Idempotent-Replay: true).
    """
    owner_id = str(body.user_id)
    ensure_can_open_account(current_user, owner_id)  # before the lookup: no hint whether the id exists

    # with_for_update locks the row of the owner (PostgreSQL): two requests that open an account for the same user
    # at the same time wait for each other, so both can not pass the limit check below together.
    owner = db.get(User, owner_id, with_for_update=True)

    # after the lock: a parallel request with the same key has finished by now, and its answer is the answer
    scope = f"POST /api/v1/accounts:{current_user.id}"  # the keys of one caller are separate from other callers
    fingerprint = fingerprint_of(body.model_dump(mode="json"))
    if idempotency_key and (saved := find_saved_answer(db, scope, idempotency_key, fingerprint)):
        return saved

    if owner is None or not can_see_user(current_user, owner):
        raise ApiError(404, "NOT_FOUND", USER_NOT_FOUND)
    if owner.status != "ACTIVE":
        raise ApiError(400, "USER_NOT_ACTIVE", "The owner of the account must be an ACTIVE user")

    if count_active_accounts(db, owner_id) >= MAX_ACCOUNTS_PER_USER:
        raise ApiError(409, "CONFLICT", f"A user can have at most {MAX_ACCOUNTS_PER_USER} active accounts")

    for _ in range(5):  # a Sheba collision is practically impossible, but the database would refuse it
        account = Account(user_id=owner_id, sheba_number=generate_sheba(), account_type=body.account_type)
        db.add(account)
        try:
            db.flush()  # the id of the account is created here
            if idempotency_key:
                answer = AccountResponse.model_validate(account).model_dump(mode="json")
                remember_answer(db, scope, idempotency_key, fingerprint, 201, answer)
            # saved with the account: if the call below fails, or the service stops now, S2 is still told (later)
            mark_pending(db, account.id, request.state.correlation_id, send_create=True)
            audit.record(db, current_user.id, "account_opened", account.id, "", account.account_type)
            data = {
                "account_id": account.id,
                "user_id": account.user_id,
                "account_type": account.account_type,
                "currency": account.currency,
                "status": account.status,
            }
            add_event(db, "AccountOpened", account.id, data, request.state.correlation_id)
            db.commit()
        except IntegrityError:
            db.rollback()
            if idempotency_key and (saved := find_saved_answer(db, scope, idempotency_key, fingerprint)):
                return saved
            continue
        db.refresh(account)
        try:
            send_soon(db, s2, account.id)
        except S2Unavailable as error:  # S2 must not break opening an account (BO-05); the relay tries again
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
        db.refresh(account)
        return account
    raise ApiError(503, "SERVICE_UNAVAILABLE", "Could not generate a Sheba number; try again")


def may_see_account(db: Session, current_user: User, account: Account) -> bool:
    if account.user_id == current_user.id:
        return True
    if current_user.role not in STAFF_ROLES:
        return False
    return can_see_user(current_user, db.get(User, account.user_id))


def visible_account(db: Session, account_id: UUID, current_user: User) -> Account:
    """The account if the user may see it, otherwise 404 (the same answer as for an unknown id: no hint)."""
    account = db.get(Account, str(account_id))
    if account is None or not may_see_account(db, current_user, account):
        raise ApiError(404, "NOT_FOUND", ACCOUNT_NOT_FOUND)
    return account


@router.get("/{account_id}/transfer-limit", response_model=MoneyResponse)
def get_transfer_limit(
    account_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The transfer limit of an account: for its owner and for staff."""
    account = visible_account(db, account_id, current_user)
    return MoneyResponse(amount=account.transfer_limit)


@router.put("/{account_id}/transfer-limit", response_model=MoneyResponse)
def set_transfer_limit(
    account_id: UUID,
    body: TransferLimitUpdate,
    current_user: User = Depends(require_staff),  # only ADMIN or OFFICER
    db: Session = Depends(get_db),
):
    """Staff set the daily transfer limit of an account of somebody else (S3 enforces it)."""
    account = visible_account(db, account_id, current_user)
    if account.user_id == current_user.id:
        raise ApiError(403, "FORBIDDEN", "You can not change the limit of your own account")
    if account.transfer_limit != body.amount:
        audit.record(
            db,
            current_user.id,
            "transfer_limit_changed",
            account.id,
            str(account.transfer_limit),
            str(body.amount),
        )
        account.transfer_limit = body.amount
    db.commit()
    return MoneyResponse(amount=account.transfer_limit)


@router.patch("/{account_id}/status", response_model=AccountResponse)
def set_account_status(
    account_id: UUID,
    body: AccountStatusUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    s2: S2Client = Depends(get_s2_client),
):
    """US8: change the status of ONE account. The owner and his other accounts are not touched.

    Who may make which change: app/permissions.py (ensure_can_set_account_status).
    """
    # Locks, always in this order: the owner row first, then the account row (create_account locks only the owner).
    account = visible_account(db, account_id, current_user)  # a plain read: may he see it, and who is the owner
    db.get(User, account.user_id, with_for_update=True)  # the cap is checked under the lock of the owner
    account = db.get(Account, str(account_id), with_for_update=True, populate_existing=True)  # locked and fresh
    # the rule is checked on the locked row: the bank may have blocked the account a moment ago
    ensure_can_set_account_status(current_user, account.user_id, account.status, body.status)
    if account.status == body.status:
        return account  # nothing to change, nothing to tell S2
    if body.status == "ACTIVE" and count_active_accounts(db, account.user_id) >= MAX_ACCOUNTS_PER_USER:
        raise ApiError(409, "CONFLICT", f"A user can have at most {MAX_ACCOUNTS_PER_USER} active accounts")

    old_status = account.status
    account.status = body.status
    add_event(
        db,
        "AccountStatusChanged",
        account.id,
        {"account_id": account.id, "user_id": account.user_id, "old_status": old_status, "new_status": body.status},
        request.state.correlation_id,
    )
    audit.record(db, current_user.id, "account_status_changed", account.id, old_status, body.status, body.reason)
    mark_pending(db, account.id, request.state.correlation_id)
    db.commit()
    db.refresh(account)
    logger.info(
        json.dumps(
            {
                "level": "INFO",
                "service": "S1-ACC",
                "event": "account_status_changed",
                "account_id": account.id,
                "old_status": old_status,
                "new_status": account.status,
                "changed_by": current_user.id,
                "reason": body.reason,
                "correlation_id": request.state.correlation_id,
            }
        )
    )
    try:
        send_soon(db, s2, account.id)
    except S2Unavailable as error:  # S2 must not undo a status change that is saved; the relay tries again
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
    db.refresh(account)
    return account
