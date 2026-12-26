import os
from datetime import datetime, timedelta, timezone

import jwt

ALGORITHM = "HS256"  # the only algorithm that is accepted: "none" and every other one are refused
ISSUER = "labbank-s1"  # who made the token
AUDIENCE = "labbank"  # for whom it was made
ACCESS_TOKEN_MINUTES = int(os.getenv("ACCESS_TOKEN_MINUTES", "15"))
REFRESH_TOKEN_DAYS = int(os.getenv("REFRESH_TOKEN_DAYS", "7"))


def get_secret() -> str:
    secret = os.getenv("JWT_SECRET", "")
    if len(secret) < 16:
        raise RuntimeError("JWT_SECRET is not set (it must have at least 16 characters)")
    return secret


def _create_token(user_id: str, token_type: str, lifetime: timedelta, token_version: int = 0) -> str:
    now = datetime.now(timezone.utc)
    # "ver" is the token_version of the user: when the user is blocked it grows and all older tokens die
    payload = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": user_id,
        "type": token_type,
        "ver": token_version,
        "iat": now,
        "exp": now + lifetime,
    }
    return jwt.encode(payload, get_secret(), algorithm=ALGORITHM)


def create_access_token(user_id: str, token_version: int = 0) -> str:
    return _create_token(user_id, "access", timedelta(minutes=ACCESS_TOKEN_MINUTES), token_version)


def create_refresh_token(user_id: str, token_version: int = 0) -> str:
    return _create_token(user_id, "refresh", timedelta(days=REFRESH_TOKEN_DAYS), token_version)


def decode_token(token: str, token_type: str = "access") -> dict:
    """The payload of a token of this service, or jwt.InvalidTokenError."""
    payload = jwt.decode(
        token,
        get_secret(),
        algorithms=[ALGORITHM],
        issuer=ISSUER,
        audience=AUDIENCE,
        options={"require": ["exp", "sub", "iss", "aud"]},
    )
    if payload.get("type") != token_type:
        raise jwt.InvalidTokenError("wrong token type")
    return payload
