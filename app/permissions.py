"""Who may do what: the roles and the status rules (docs/access-control.md).

Three roles. USER is a customer. OFFICER is a bank officer: he works for customers and does not see other staff.
ADMIN is the only administrator (the database allows one): he sees everybody and gives the roles.
Staff powers are never used on oneself: on his own profile and accounts a staff member is a customer.
"""

from app.dependencies import require_roles
from app.errors import ApiError
from app.models import User

USER = "USER"
OFFICER = "OFFICER"
ADMIN = "ADMIN"

# Bank staff: they act for customers, e.g. open an account for a customer.
STAFF_ROLES = (ADMIN, OFFICER)

# One rule for every endpoint (session 12): something that belongs to somebody else and that the caller can not see is
# 404, exactly like something that does not exist. 403 is for an action that the role does not allow.
USER_NOT_FOUND = "User not found"


def is_admin(user: User) -> bool:
    return user.role == ADMIN


def can_see_user(current_user: User, target: User) -> bool:
    """Everybody sees himself, an officer sees the customers, the admin sees everybody."""
    if current_user.id == target.id or current_user.role == ADMIN:
        return True
    return current_user.role == OFFICER and target.role == USER


def ensure_can_view_user(current_user: User, target_user_id: str) -> None:
    """Rule of US3, the part that needs no lookup: a customer can see only his own profile."""
    if current_user.id != target_user_id and current_user.role not in STAFF_ROLES:
        raise ApiError(404, "NOT_FOUND", USER_NOT_FOUND)


def ensure_can_edit_user(current_user: User, target_user_id: str) -> None:
    """Rule of US4: everybody can edit his own profile; only the ADMIN can edit other profiles."""
    if current_user.id != target_user_id and not is_admin(current_user):
        raise ApiError(403, "FORBIDDEN", "You are not allowed to edit this profile")


def ensure_can_set_account_status(current_user: User, owner_id: str, old_status: str, new_status: str) -> None:
    """Rule of US8. INACTIVE is a choice that can be undone by the owner; BLOCKED is a decision of the bank.

    Staff may make every change on the accounts of others (that they can see). The owner may only switch his account
    between ACTIVE and INACTIVE: he can not block it, and he can not move a BLOCKED account anywhere (not even to
    INACTIVE, which would be a way around the block).
    """
    if current_user.role in STAFF_ROLES and current_user.id != owner_id:
        return
    if old_status == "BLOCKED":
        raise ApiError(403, "FORBIDDEN", "This account is blocked by the bank; only the bank can change it")
    if new_status == "BLOCKED":
        raise ApiError(403, "FORBIDDEN", "Only the bank can block an account")


require_status_manager = require_roles(*STAFF_ROLES)
require_admin = require_roles(ADMIN)


def ensure_can_open_account(current_user: User, owner_user_id: str) -> None:
    """Rule of US6: a customer opens accounts only for himself; staff for others (an officer only for customers)."""
    if current_user.id != owner_user_id and current_user.role not in STAFF_ROLES:
        raise ApiError(404, "NOT_FOUND", USER_NOT_FOUND)
