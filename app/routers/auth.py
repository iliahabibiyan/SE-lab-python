from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth_schemas import LoginRequest, RefreshRequest, TokenResponse
from app.database import get_db
from app.dependencies import get_current_user, unauthorized, user_of_token
from app.errors import ApiError
from app.lockout import client_address, forget_failures, login_keys, refuse_while_locked, register_failure
from app.models import UsedRefreshToken, User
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
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """US2: log in with national code + password and get a JWT access token (only ACTIVE users)."""
    # 1) temporarily locked after too many wrong passwords (app/lockout.py; the same for a code without a user)
    now = utcnow()
    keys = login_keys(body.national_code, client_address(request))
    refuse_while_locked(db, keys, now)

    # 2) check the password
    user = db.scalar(select(User).where(User.national_code == body.national_code))
    stored_hash = user.password_hash if user else None
    password_ok = verify_password(body.password, stored_hash or DUMMY_HASH)
    if user is None or stored_hash is None or not password_ok:
        register_failure(db, keys, now)
        raise ApiError(401, "UNAUTHORIZED", INVALID_CREDENTIALS)

    # 3) correct password: forget the failures of this address
    forget_failures(db, keys)

    # 4) only ACTIVE users get a token
    if user.status != "ACTIVE":
        raise ApiError(403, "FORBIDDEN", INACTIVE_MESSAGES.get(user.status, "Account is not active"))

    return build_tokens(user)


def end_all_sessions(db: Session, user_id: str) -> None:
    """Every access and refresh token of the user stops working."""
    db.execute(update(User).where(User.id == user_id).values(token_version=User.token_version + 1))
    db.commit()


@router.post("/logout", status_code=204)
def logout(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """End the session: the tokens of the user, on every device, stop working at once."""
    end_all_sessions(db, current_user.id)
    return Response(status_code=204)


@router.post("/refresh", response_model=TokenResponse)
def refresh(body: RefreshRequest, request: Request, db: Session = Depends(get_db)):
    """Exchange a valid refresh token for a new pair of tokens, without logging in again.

    A refresh token works once. A second use means that somebody else has a copy, so every session of the user ends.
    """
    user = user_of_token(request, db, body.refresh_token, "refresh")
    if user.status != "ACTIVE":  # blocked/inactive users can not extend their session
        raise ApiError(403, "FORBIDDEN", INACTIVE_MESSAGES.get(user.status, "Account is not active"))

    user_id = user.id
    claims = decode_token(body.refresh_token, "refresh")  # already checked above; read again for its id
    expires_at = datetime.fromtimestamp(claims["exp"], timezone.utc).replace(tzinfo=None)
    db.add(UsedRefreshToken(jti=claims["jti"], expires_at=expires_at))
    try:
        db.commit()
    except IntegrityError:  # exchanged before
        db.rollback()
        end_all_sessions(db, user_id)
        raise unauthorized(request, "reused_refresh_token") from None
    db.refresh(user)

    return build_tokens(user)


@router.get("/me", response_model=UserResponse)
def read_current_user(current_user: User = Depends(get_current_user)):
    """Profile of the logged-in user. Also the simplest example of a protected endpoint."""
    return current_user
