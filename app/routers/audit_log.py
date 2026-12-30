"""Reading the audit log (only the ADMIN). Newest first."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditEntry, User
from app.permissions import require_admin
from app.schemas import AuditListResponse

router = APIRouter(prefix="/api/v1/audit-log", tags=["audit"])


@router.get("", response_model=AuditListResponse)
def list_audit_log(
    target_id: UUID | None = None,
    limit: int = Query(50, ge=1, le=200),
    cursor: UUID | None = None,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Who changed what, and why. `target_id` is a user or an account; the next page starts after `next_cursor`."""
    query = select(AuditEntry).order_by(AuditEntry.id.desc()).limit(limit + 1)  # the ids are ordered by time
    if target_id is not None:
        query = query.where(AuditEntry.target_id == str(target_id))
    if cursor is not None:
        query = query.where(AuditEntry.id < str(cursor))
    rows = db.scalars(query).all()
    next_cursor = rows[limit - 1].id if len(rows) > limit else None
    return {"items": rows[:limit], "next_cursor": next_cursor}
