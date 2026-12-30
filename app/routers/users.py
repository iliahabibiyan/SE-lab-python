import json
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.database import get_db
from app.dependencies import get_current_user
from app.errors import ApiError
from app.events import add_event
from app.idempotency import find_saved_answer, fingerprint_of, remember_answer
from app.lockout import (
    client_address,
    login_keys,
    refuse_while_locked,
    register_failure,
    registration_keys,
)
from app.models import User
from app.permissions import (
    OFFICER,
    STAFF_ROLES,
    USER,
    can_see_user,
    ensure_can_edit_user,
    ensure_can_view_user,
    require_admin,
    require_status_manager,
)
from app.schemas import (
    DeactivateRequest,
    PasswordChange,
    UserCreate,
    UserListResponse,
    UserResponse,
    UserRoleUpdate,
    UserStatusUpdate,
    UserUpdate,
)
from app.security import hash_password, verify_password
from app.utils import utcnow
from app.validators import is_valid_national_code, normalize_digits

router = APIRouter(prefix="/api/v1/users", tags=["users"])
logger = logging.getLogger("labbank")

# does not say which value was taken: the answer must not tell who is a customer of the bank
REGISTRATION_REFUSED = (
    "The registration can not be completed. If you are already a customer, log in or ask your branch."
)
TOO_MANY_REGISTRATIONS = "Too many registrations were refused; try again later"
PHONE_NOT_USABLE = "This phone number can not be used"


@router.post("", response_model=UserResponse, status_code=201)
def register_user(
    body: UserCreate,
    request: Request,
    idempotency_key: str | None = Header(None, alias="Idempotency-Key", min_length=1, max_length=255),
    db: Session = Depends(get_db),
):
    """US1: register a new user. Status is ACTIVE by default.

    With an Idempotency-Key a repeated request gets the first answer again (header Idempotent-Replay: true).
    """
    scope = "POST /api/v1/users"
    fingerprint = fingerprint_of(body.model_dump(mode="json"))
    if idempotency_key and (saved := find_saved_answer(db, scope, idempotency_key, fingerprint)):
        return saved

    # somebody who registers one code after the other to learn which are taken is stopped after a few refusals
    keys = registration_keys(client_address(request))
    refuse_while_locked(db, keys, message=TOO_MANY_REGISTRATIONS)

    # a national code and a phone number belong to one customer each
    taken = or_(User.national_code == body.national_code, User.phone_number == body.phone_number)
    exists = db.scalar(select(User.id).where(taken).limit(1))
    if exists:
        # the first request with this key may have finished a moment ago: then its answer is the answer
        if idempotency_key and (saved := find_saved_answer(db, scope, idempotency_key, fingerprint)):
            return saved
        register_failure(db, keys, utcnow())
        raise ApiError(409, "CONFLICT", REGISTRATION_REFUSED)

    user = User(**body.model_dump(exclude={"password"}), password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.flush()  # the id of the user is created here
        # the audit row and the event are saved by the same commit as the user
        audit.record(db, user.id, "user_registered", user.id, "", "ACTIVE")
        add_event(db, "UserRegistered", user.id, {"user_id": user.id, "status": "ACTIVE"}, request.state.correlation_id)
        if idempotency_key:
            answer = UserResponse.model_validate(user).model_dump(mode="json")
            remember_answer(db, scope, idempotency_key, fingerprint, 201, answer)
        db.commit()
    except IntegrityError:  # two requests at the same time: the same national code or the same key
        db.rollback()
        if idempotency_key and (saved := find_saved_answer(db, scope, idempotency_key, fingerprint)):
            return saved
        raise ApiError(409, "CONFLICT", REGISTRATION_REFUSED) from None
    db.refresh(user)
    return user


@router.get("", response_model=UserListResponse)
def search_users(
    national_code: str | None = Query(None, description="exact national code to look for"),
    limit: int = Query(50, ge=1, le=200),
    cursor: str | None = Query(None, description="next_cursor of the previous page"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """US3: list/search users. Cursor pagination (GEN-09): results are ordered by id."""
    query = select(User).order_by(User.id).limit(limit + 1)  # one extra row tells us if there is a next page

    if national_code is not None:
        code = normalize_digits(national_code)
        if not is_valid_national_code(code):
            raise ApiError(
                400,
                "VALIDATION_ERROR",
                "Invalid or incomplete input",
                extra={"errors": [{"field": "national_code", "message": "National code is not valid"}]},
            )
        query = query.where(User.national_code == code)
    if cursor:
        query = query.where(User.id > cursor)

    if current_user.role not in STAFF_ROLES:  # a normal user can only "see" his own record
        query = query.where(User.id == current_user.id)
    elif current_user.role == OFFICER:  # an officer sees the customers (and himself), not the other staff
        query = query.where(or_(User.role == USER, User.id == current_user.id))

    rows = db.scalars(query).all()
    next_cursor = rows[limit - 1].id if len(rows) > limit else None
    items = [UserResponse.model_validate(user) for user in rows[:limit]]
    return UserListResponse(items=items, next_cursor=next_cursor)


USER_NOT_FOUND = "User not found"


@router.get("/{user_id}", response_model=UserResponse)
def get_user(
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """US3: profile of one user: own, or a customer for an officer, or anybody for the admin."""
    key = str(user_id)
    ensure_can_view_user(current_user, key)  # before the lookup: a customer never reaches the database with it

    user = db.get(User, key)
    if user is None or not can_see_user(current_user, user):  # the same answer: staff stay unknown to an officer
        raise ApiError(404, "NOT_FOUND", USER_NOT_FOUND)
    return user


def log_change(event: str, request: Request, **fields) -> None:
    logger.info(
        json.dumps(
            {
                "level": "INFO",
                "service": "S1-ACC",
                "event": event,
                **fields,
                "correlation_id": request.state.correlation_id,
            }
        )
    )


@router.post("/me/deactivate", response_model=UserResponse)
def deactivate_own_profile(
    body: DeactivateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """A customer switches his own profile to INACTIVE. All his tokens stop working; only the bank can undo it.

    The password is asked again. A wrong one is 400 (not 401: the session itself is fine) and counts for the lock.
    """
    if current_user.role != USER:  # the staff would lock themselves out; another one changes their status
        raise ApiError(409, "CONFLICT", "Bank staff can not deactivate their own profile")

    now = utcnow()
    keys = login_keys(current_user.national_code, client_address(request))  # the same count as at the login
    refuse_while_locked(db, keys, now)
    if not verify_password(body.password, current_user.password_hash or ""):
        register_failure(db, keys, now)
        raise ApiError(
            400,
            "VALIDATION_ERROR",
            "Invalid or incomplete input",
            extra={"errors": [{"field": "password", "message": "Password is wrong"}]},
        )

    user = db.get(User, current_user.id, with_for_update=True, populate_existing=True)
    if user.status != "ACTIVE":  # the bank was faster (for example it blocked the user a moment ago)
        raise ApiError(403, "FORBIDDEN", "Account is not active")
    user.status = "INACTIVE"
    user.token_version += 1
    audit.record(db, user.id, "user_status_changed", user.id, "ACTIVE", "INACTIVE", body.reason)
    db.commit()
    db.refresh(user)
    log_change(
        "user_status_changed",
        request,
        user_id=user.id,
        old_status="ACTIVE",
        new_status="INACTIVE",
        changed_by=user.id,
        reason=body.reason,
    )
    return user


@router.put("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: UUID,
    body: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """US4: update the phone number, address and postal code (own profile, or any profile for the ADMIN)."""
    key = str(user_id)
    ensure_can_view_user(current_user, key)  # a customer: 404 for everybody else

    user = db.get(User, key, with_for_update=True, populate_existing=True)  # two edits wait for each other
    if user is None or not can_see_user(current_user, user):
        raise ApiError(404, "NOT_FOUND", USER_NOT_FOUND)
    ensure_can_edit_user(current_user, key)  # an officer sees a customer but may not edit him: 403

    new = body.model_dump()
    old = {name: getattr(user, name) for name in new}
    changed = [name for name in new if old[name] != new[name]]
    if "phone_number" in changed:
        other = select(User.id).where(User.phone_number == new["phone_number"], User.id != key).limit(1)
        if db.scalar(other):
            raise ApiError(409, "CONFLICT", PHONE_NOT_USABLE)
    if changed:
        for name in changed:
            setattr(user, name, new[name])
        audit.record(
            db,
            current_user.id,
            "contact_updated",
            key,
            json.dumps(audit.masked({name: old[name] for name in changed})),
            json.dumps(audit.masked({name: new[name] for name in changed})),
        )
    try:
        db.commit()
    except IntegrityError:  # somebody took the number at the same moment
        db.rollback()
        raise ApiError(409, "CONFLICT", PHONE_NOT_USABLE) from None
    db.refresh(user)
    return user


@router.post("/me/password", status_code=204)
def change_own_password(
    body: PasswordChange,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Change the own password. Every session ends, also the one that asks: log in again with the new password.

    A wrong current password is 400 (the session itself is fine) and counts for the login lock.
    """
    now = utcnow()
    keys = login_keys(current_user.national_code, client_address(request))
    refuse_while_locked(db, keys, now)

    def refuse(field: str, message: str) -> ApiError:
        errors = [{"field": field, "message": message}]
        return ApiError(400, "VALIDATION_ERROR", "Invalid or incomplete input", extra={"errors": errors})

    if not verify_password(body.current_password, current_user.password_hash or ""):
        register_failure(db, keys, now)
        raise refuse("current_password", "Password is wrong")
    if body.new_password == body.current_password:
        raise refuse("new_password", "The new password must be different")

    user = db.get(User, current_user.id, with_for_update=True, populate_existing=True)
    user.password_hash = hash_password(body.new_password)
    user.token_version += 1
    audit.record(db, user.id, "password_changed", user.id, "", "")  # never the passwords
    db.commit()
    return Response(status_code=204)


@router.patch("/{user_id}/status", response_model=UserResponse)
def update_user_status(
    user_id: UUID,
    body: UserStatusUpdate,
    request: Request,
    current_user: User = Depends(require_status_manager),  # only ADMIN or OFFICER
    db: Session = Depends(get_db),
):
    """US5: staff change the status of a user (ACTIVE, INACTIVE or BLOCKED). His accounts are not touched."""
    key = str(user_id)
    if key == current_user.id:  # rule: staff do not change their own status (they must not lock themselves out)
        raise ApiError(409, "CONFLICT", "You can not change your own status")

    user = db.get(User, key, with_for_update=True)  # the customer may be deactivating himself at the same moment
    if user is None or not can_see_user(current_user, user):
        raise ApiError(404, "NOT_FOUND", USER_NOT_FOUND)

    if user.status == body.status:  # nothing to change: answer 200 and do nothing else
        return user

    old_status = user.status
    user.status = body.status
    if body.status in ("INACTIVE", "BLOCKED"):
        user.token_version += 1  # revokes every access and refresh token the user has now
    audit.record(db, current_user.id, "user_status_changed", key, old_status, body.status, body.reason)
    db.commit()
    db.refresh(user)
    log_change(
        "user_status_changed",
        request,
        user_id=key,
        old_status=old_status,
        new_status=user.status,
        changed_by=current_user.id,
        reason=body.reason,
    )
    return user


@router.patch("/{user_id}/role", response_model=UserResponse)
def update_user_role(
    user_id: UUID,
    body: UserRoleUpdate,
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """The admin makes a customer an officer, or an officer a customer again. It works from the next request on."""
    key = str(user_id)
    if key == current_user.id:  # there is one admin: he can not stop being it through the API
        raise ApiError(409, "CONFLICT", "You can not change your own role")

    user = db.get(User, key, with_for_update=True)
    if user is None:
        raise ApiError(404, "NOT_FOUND", USER_NOT_FOUND)
    if user.role == body.role:
        return user

    old_role = user.role
    user.role = body.role
    audit.record(db, current_user.id, "user_role_changed", key, old_role, body.role)
    db.commit()
    db.refresh(user)
    log_change(
        "user_role_changed", request, user_id=key, old_role=old_role, new_role=user.role, changed_by=current_user.id
    )
    return user
