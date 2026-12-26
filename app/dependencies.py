import json
import logging

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import ApiError
from app.models import User
from app.tokens import decode_token

logger = logging.getLogger("labbank")

# auto_error=False: a missing header is reported by us, in the standard problem+json format
bearer_scheme = HTTPBearer(auto_error=False)

NOT_AUTHENTICATED = "Token is not valid"


def unauthorized(request: Request, reason: str) -> ApiError:
    """The same answer for every reason (missing, expired, forged, revoked, ...): the caller learns nothing about
    what was wrong. Only the log says it, and it never holds the token."""
    logger.warning(
        json.dumps(
            {
                "level": "WARNING",
                "service": "S1-ACC",
                "event": "authentication_failed",
                "reason": reason,
                "path": request.url.path,
                "correlation_id": getattr(request.state, "correlation_id", None),
            }
        )
    )
    return ApiError(401, "UNAUTHORIZED", NOT_AUTHENTICATED)


def user_of_token(request: Request, db: Session, token: str | None, token_type: str = "access") -> User:
    """The user a token of this service belongs to; 401 when it is not good. The status is not checked here."""
    if not token:
        raise unauthorized(request, "missing_token")
    try:
        payload = decode_token(token, token_type)
    except jwt.InvalidTokenError as error:
        raise unauthorized(request, type(error).__name__) from None

    user = db.get(User, payload["sub"])
    if user is None:
        raise unauthorized(request, "unknown_user")
    if payload.get("ver", 0) != user.token_version:  # the user was blocked/deactivated after the token was issued
        raise unauthorized(request, "revoked")
    return user


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Use it in any endpoint that needs a logged-in user: `user: User = Depends(get_current_user)`."""
    user = user_of_token(request, db, credentials.credentials if credentials else None)

    if user.status != "ACTIVE":  # e.g. blocked directly in the database
        raise ApiError(403, "FORBIDDEN", "Account is not active")

    return user


def require_roles(*roles: str):
    """Dependency factory: only logged-in users with one of `roles` may call the endpoint (403 for the others)."""

    def checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise ApiError(403, "FORBIDDEN", "You are not allowed to do this")
        return current_user

    return checker
