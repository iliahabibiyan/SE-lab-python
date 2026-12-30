"""Who changed what, and why (tasks 4.5 and 5.6).

The row is added to the same transaction as the change, so there is never a change without its row.
The actions and their target: user_registered, user_status_changed, user_role_changed and contact_updated (a user),
account_opened, account_status_changed and transfer_limit_changed (an account).
"""

from sqlalchemy.orm import Session

from app.models import AuditEntry


def record(
    db: Session,
    actor_id: str,
    action: str,
    target_id: str,
    old_value: str,
    new_value: str,
    reason: str | None = None,
) -> None:
    db.add(
        AuditEntry(
            actor_id=actor_id,
            action=action,
            target_id=target_id,
            old_value=old_value,
            new_value=new_value,
            reason=reason,
        )
    )


def masked(fields: dict) -> dict:
    """Contact details as they are kept in the log: enough to recognise a change, not the whole value."""

    def hide(name: str, value: str) -> str:
        if name == "phone_number":
            return value[:4] + "*" * 5 + value[-2:]
        if name == "postal_code":
            return value[:2] + "*" * 8
        return "***"  # an address says where somebody lives

    return {name: hide(name, value) for name, value in fields.items()}
