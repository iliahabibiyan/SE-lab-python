import jwt
from fastapi import APIRouter, Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import ApiError
from app.iban import is_labbank_sheba
from app.models import Account, User
from app.schemas import (
    DestinationAccountInfo,
    MoneyResponse,
    SourceAccountInfo,
    TransferCheckRequest,
    TransferCheckResult,
)
from app.tokens import decode_token

router = APIRouter(prefix="/api/v1/accounts", tags=["accounts"])

SOURCE_NOT_FOUND = "Source account not found"
INVALID_TOKEN = "Token is not valid for the source account"


def is_active(account: Account, owner: User | None) -> bool:
    """An account can take part in a transfer when the account and its owner are both ACTIVE."""
    return account.status == "ACTIVE" and owner is not None and owner.status == "ACTIVE"


def user_of_token(db: Session, authorization: str | None) -> User:
    """The user of a valid access token. Anything else is 401 (missing, forged, expired, revoked, a refresh token)."""
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise ApiError(401, "UNAUTHORIZED", INVALID_TOKEN)
    try:
        payload = decode_token(token, "access")
    except jwt.InvalidTokenError:
        raise ApiError(401, "UNAUTHORIZED", INVALID_TOKEN) from None
    user = db.get(User, payload["sub"])
    if user is None or payload.get("ver", 0) != user.token_version:
        raise ApiError(401, "UNAUTHORIZED", INVALID_TOKEN)
    return user


@router.post("/transfer-check", response_model=TransferCheckResult)
def check_transfer(
    body: TransferCheckRequest,
    authorization: str | None = Header(None),
    db: Session = Depends(get_db),
):
    """S3 asks before it moves money. The order matters: the source exists (404), the token belongs to the
    owner of the source (401), then the destination (a missing destination is not an error)."""
    source = db.scalar(select(Account).where(Account.sheba_number == body.source_sheba))
    if source is None:
        raise ApiError(404, "NOT_FOUND", SOURCE_NOT_FOUND)

    owner = user_of_token(db, authorization)
    if owner.id != source.user_id:
        raise ApiError(401, "UNAUTHORIZED", INVALID_TOKEN)
    source_info = SourceAccountInfo(
        account_id=source.id,
        owner_id=source.user_id,
        active=is_active(source, owner),
        limit=MoneyResponse(amount=source.transfer_limit),
    )

    destination = None
    if is_labbank_sheba(body.destination_sheba):  # an external bank is never found here
        destination = db.scalar(select(Account).where(Account.sheba_number == body.destination_sheba))
    if destination is None:
        return TransferCheckResult(source=source_info, destination=DestinationAccountInfo(found=False))

    destination_owner = db.get(User, destination.user_id)
    return TransferCheckResult(
        source=source_info,
        destination=DestinationAccountInfo(
            found=True,
            account_id=destination.id,
            active=is_active(destination, destination_owner),
        ),
    )
