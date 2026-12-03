
from sqlalchemy.orm import Session

from app.models.memory_audit_log import MemoryAuditLog


def create_memory_audit_log(
    db: Session,
    user_id: int,
    event_type: str,
    status: str,
    deleted_count: int = 0,
    commit: bool = True,
):
    """
    Create an audit record without storing private memory data.

    The caller can control transaction commits when
    audit logging must be atomic with another operation.
    """

    audit_log = MemoryAuditLog(
        user_id=user_id,
        event_type=event_type,
        status=status,
        deleted_count=deleted_count,
    )

    try:
        db.add(audit_log)

        if commit:
            db.commit()
            db.refresh(audit_log)

        return audit_log

    except Exception:
        db.rollback()
        raise


def get_user_memory_audit_logs(
    db: Session,
    user_id: int,
    skip: int = 0,
    limit: int = 20,
):
    """
    Retrieve audit records belonging only to the specified user.
    """

    if skip < 0:
        skip = 0

    if limit < 1:
        limit = 1

    if limit > 100:
        limit = 100

    return (
        db.query(MemoryAuditLog)
        .filter(
            MemoryAuditLog.user_id == user_id
        )
        .order_by(
            MemoryAuditLog.created_at.desc(),
            MemoryAuditLog.id.desc(),
        )
        .offset(skip)
        .limit(limit)
        .all()
    )
