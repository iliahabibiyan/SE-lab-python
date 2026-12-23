import jwt
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth_schemas import LoginRequest, RefreshRequest, TokenResponse
from app.database import get_db
from app.dependencies import get_current_user
from app.errors import ApiError
from app.idempotency import fingerprint_of
from app.lockout import (
    refuse_while_locked,
    register_failed_attempt,
    register_unknown_attempt,
    unknown_locked_until,
)
from app.models import User
from app.schemas import UserResponse
from app.security import hash_password, verify_password
from app.tokens import ACCESS_TOKEN_MINUTES, create_access_token, create_refresh_token, decode_token
from app.utils import utcnow

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

INVALID_CREDENTIALS = "National code or password is wrong"
INACTIVE_MESSAGES = {
    "BLOCKED": "Account is blocked",
    "INACTIVE": "Account is inactive",
}
DUMMY_HASH = hash_password("dummy-password-for-timing")


def build_tokens(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user.id, user.token_version),
        refresh_token=create_refresh_token(user.id, user.token_version),
        expires_in=ACCESS_TOKEN_MINUTES * 60,
    )


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    """US2: log in with national code + password and get a JWT access token (only ACTIVE users)."""
    user = db.scalar(select(User).where(User.national_code == body.national_code))
    now = utcnow()

    # 1) temporarily locked after too many wrong passwords (also for a code without a user: no hint who exists)
    code_hash = fingerprint_of({"national_code": body.national_code})
    refuse_while_locked(user.locked_until if user else unknown_locked_until(db, code_hash), now)

    # 2) check the password
    stored_hash = user.password_hash if user else None
    password_ok = verify_password(body.password, stored_hash or DUMMY_HASH)
    if user is None or stored_hash is None or not password_ok:
        if user is not None:
            register_failed_attempt(db, user, now)
        else:
            register_unknown_attempt(db, code_hash, now)
        raise ApiError(401, "UNAUTHORIZED", INVALID_CREDENTIALS)

    # 3) correct password: reset the counter
    if user.failed_login_attempts or user.locked_until:
        user.failed_login_attempts = 0
        user.locked_until = None
        db.commit()

    # 4) only ACTIVE users get a token
    if user.status != "ACTIVE":
        raise ApiError(403, "FORBIDDEN", INACTIVE_MESSAGES.get(user.status, "Account is not active"))

    return build_tokens(user)


@router.post("/refresh", response_model=TokenResponse)
def refresh(body: RefreshRequest, db: Session = Depends(get_db)):
    """Exchange a valid refresh token for a new pair of tokens, without logging in again."""
    try:
        payload = decode_token(body.refresh_token, "refresh")
    except jwt.InvalidTokenError:
        raise ApiError(401, "UNAUTHORIZED", "Token is invalid or expired") from None

    user = db.get(User, payload["sub"])
    if user is None:
        raise ApiError(401, "UNAUTHORIZED", "Token is invalid")
    if payload.get("ver", 0) != user.token_version:  # revoked: the user was blocked/deactivated after login
        raise ApiError(401, "UNAUTHORIZED", "Token was revoked; log in again")
    if user.status != "ACTIVE":  # blocked/inactive users can not extend their session
        raise ApiError(403, "FORBIDDEN", INACTIVE_MESSAGES.get(user.status, "Account is not active"))
    return build_tokens(user)


@router.get("/me", response_model=UserResponse)
def read_current_user(current_user: User = Depends(get_current_user)):
    """Profile of the logged-in user. Also the simplest example of a protected endpoint."""
    return current_user
