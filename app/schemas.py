import os
from datetime import date, datetime, timezone
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

from app.iban import is_valid_sheba
from app.validators import (
    is_valid_national_code,
    is_valid_phone,
    is_valid_postal_code,
    normalize_digits,
    normalize_phone,
    normalize_text,
    password_problem,
)

MIN_CUSTOMER_AGE = int(os.getenv("MIN_CUSTOMER_AGE") or 18)


class UserCreate(BaseModel):
    """Request body of POST /api/v1/users (US1)."""

    model_config = ConfigDict(extra="forbid")

    national_code: str
    name: str = Field(min_length=1, max_length=100)
    birth_date: date
    phone_number: str
    address: str = Field(min_length=5, max_length=255)
    postal_code: str
    password: str = Field(min_length=8)

    # --- normalization (runs before the checks below) ---
    @field_validator("national_code", "postal_code", mode="before")
    @classmethod
    def clean_digits(cls, v):
        return normalize_digits(v) if isinstance(v, str) else v

    @field_validator("phone_number", mode="before")
    @classmethod
    def clean_phone(cls, v):
        return normalize_phone(v) if isinstance(v, str) else v

    @field_validator("name", "address", mode="before")
    @classmethod
    def clean_text(cls, v):
        return normalize_text(v) if isinstance(v, str) else v

    # --- validation ---
    @field_validator("national_code")
    @classmethod
    def check_national_code(cls, v: str) -> str:
        if not is_valid_national_code(v):
            raise ValueError("National code is not valid")
        return v

    @field_validator("phone_number")
    @classmethod
    def check_phone(cls, v: str) -> str:
        if not is_valid_phone(v):
            raise ValueError("Phone number is not valid")
        return v

    @field_validator("postal_code")
    @classmethod
    def check_postal_code(cls, v: str) -> str:
        if not is_valid_postal_code(v):
            raise ValueError("Postal code is not valid")
        return v

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        problem = password_problem(v)
        if problem:
            raise ValueError(problem)
        return v

    @field_validator("birth_date")
    @classmethod
    def check_birth_date(cls, v: date) -> date:
        today = date.today()
        if v > today:
            raise ValueError("Birth date can not be in the future")
        if today.year - v.year - ((today.month, today.day) < (v.month, v.day)) < MIN_CUSTOMER_AGE:
            raise ValueError(f"The customer must be at least {MIN_CUSTOMER_AGE} years old")
        return v


class UserUpdate(BaseModel):
    """Request body of PUT /api/v1/users/{user_id} (US4): the only fields a user may change."""

    model_config = ConfigDict(extra="forbid")

    phone_number: str
    address: str = Field(min_length=5, max_length=255)
    postal_code: str

    # --- normalization (runs before the checks below) ---
    @field_validator("postal_code", mode="before")
    @classmethod
    def clean_digits(cls, v):
        return normalize_digits(v) if isinstance(v, str) else v

    @field_validator("phone_number", mode="before")
    @classmethod
    def clean_phone(cls, v):
        return normalize_phone(v) if isinstance(v, str) else v

    @field_validator("address", mode="before")
    @classmethod
    def clean_text(cls, v):
        return normalize_text(v) if isinstance(v, str) else v

    # --- validation ---
    @field_validator("phone_number")
    @classmethod
    def check_phone(cls, v: str) -> str:
        if not is_valid_phone(v):
            raise ValueError("Phone number is not valid")
        return v

    @field_validator("postal_code")
    @classmethod
    def check_postal_code(cls, v: str) -> str:
        if not is_valid_postal_code(v):
            raise ValueError("Postal code is not valid")
        return v


class WithReason(BaseModel):
    """A change that may say why it is made; the reason is kept in the audit log."""

    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=255)

    @field_validator("reason", mode="before")
    @classmethod
    def clean_reason(cls, v):
        # extra spaces are removed; a reason with only spaces means "no reason"
        return (normalize_text(v) or None) if isinstance(v, str) else v


class UserStatusUpdate(WithReason):
    """Request body of PATCH /api/v1/users/{user_id}/status (US5)."""

    status: Literal["ACTIVE", "INACTIVE", "BLOCKED"]  # any other value is rejected (400)


class DeactivateRequest(WithReason):
    """Request body of POST /api/v1/users/me/deactivate: a customer switches his own profile off."""

    password: str  # asked again, so a stolen session can not lock the customer out


class UserRoleUpdate(BaseModel):
    """Request body of PATCH /api/v1/users/{user_id}/role. ADMIN can not be given: there is only one."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["USER", "OFFICER"]


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    national_code: str
    name: str
    birth_date: date
    status: str
    phone_number: str
    address: str
    postal_code: str
    role: str


class UserListResponse(BaseModel):
    items: list[UserResponse]
    next_cursor: str | None = None  # pass it as ?cursor=... to get the next page; null on the last page


class AccountCreate(BaseModel):
    """Request body of POST /api/v1/accounts (US6)."""

    model_config = ConfigDict(extra="forbid")
    user_id: UUID  # the owner
    account_type: Literal["CURRENT", "SAVINGS", "DEPOSIT"] = "CURRENT"  # current / savings / deposit


class AccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    sheba_number: str
    status: str
    account_type: str
    currency: str


class AccountListResponse(BaseModel):
    items: list[AccountResponse]
    next_cursor: str | None = None  # pass it as ?cursor=... for the next page; null on the last page


class AccountStatusUpdate(WithReason):
    """Request body of PATCH /api/v1/accounts/{account_id}/status (US8)."""

    status: Literal["ACTIVE", "INACTIVE", "BLOCKED"]


class MoneyResponse(BaseModel):
    """GEN-03: an amount is an integer number of Rial together with its currency."""

    amount: int
    currency: Literal["IRR"] = "IRR"


class TransferLimitUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: StrictInt = Field(ge=0, le=1_000_000_000_000)  # StrictInt: 5.5, "10" and true are refused


class TransferCheckRequest(BaseModel):
    """Request body of POST /api/v1/accounts/transfer-check (S3 asks before it moves money)."""

    model_config = ConfigDict(extra="forbid")

    source_sheba: str = Field(pattern=r"^IR[0-9]{24}$")
    destination_sheba: str = Field(pattern=r"^IR[0-9]{24}$")

    @field_validator("source_sheba", "destination_sheba", mode="before")
    @classmethod
    def clean_sheba(cls, v):
        return normalize_digits(v).upper() if isinstance(v, str) else v

    @field_validator("source_sheba", "destination_sheba")
    @classmethod
    def check_digits(cls, v):  # GEN-13: the two digits after IR must fit the rest (mod 97)
        if not is_valid_sheba(v):
            raise ValueError("Sheba number is not valid")
        return v


class SourceAccountInfo(BaseModel):
    account_id: UUID
    owner_id: UUID
    active: bool
    limit: MoneyResponse


class DestinationAccountInfo(BaseModel):
    found: bool
    account_id: UUID | None = None
    active: bool | None = None


class TransferCheckResult(BaseModel):
    source: SourceAccountInfo
    destination: DestinationAccountInfo


class PasswordChange(BaseModel):
    """Request body of POST /api/v1/users/me/password."""

    model_config = ConfigDict(extra="forbid")

    current_password: str
    new_password: str = Field(min_length=8)

    @field_validator("new_password")
    @classmethod
    def check_password(cls, v: str) -> str:
        problem = password_problem(v)
        if problem:
            raise ValueError(problem)
        return v


class AuditEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    actor_id: str
    action: str
    target_id: str
    old_value: str
    new_value: str
    reason: str | None = None

    @field_validator("created_at")
    @classmethod
    def in_utc(cls, v: datetime) -> datetime:
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)


class AuditListResponse(BaseModel):
    items: list[AuditEntryResponse]
    next_cursor: str | None = None
