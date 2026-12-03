import hashlib
import hmac
import json

from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import IdempotencyKey
from app.tokens import get_secret


def fingerprint_of(payload: dict) -> str:
    """A keyed hash of the request body. The key is the signing secret, so the stored value says nothing about a
    password in the body (nobody can guess passwords from the table)."""
    data = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hmac.new(get_secret().encode(), data, hashlib.sha256).hexdigest()


def find_saved_answer(db: Session, scope: str, key: str, fingerprint: str) -> JSONResponse | None:
    """The first answer for this key (same body), None for a new key, 409 for the same key with another body."""
    row = db.get(IdempotencyKey, (scope, key))
    if row is None:
        return None
    if not hmac.compare_digest(row.request_hash, fingerprint):
        raise ApiError(409, "IDEMPOTENCY_KEY_REUSED", "This Idempotency-Key was used with a different request")
    return JSONResponse(
        status_code=row.status_code,
        content=json.loads(row.response_body),
        headers={"Idempotent-Replay": "true"},
    )


def remember_answer(db: Session, scope: str, key: str, fingerprint: str, status_code: int, body: dict) -> None:
    """Add the answer to the session; the caller commits it together with the thing that was created."""
    db.add(
        IdempotencyKey(
            scope=scope,
            idempotency_key=key,
            request_hash=fingerprint,
            status_code=status_code,
            response_body=json.dumps(body),
        )
    )
