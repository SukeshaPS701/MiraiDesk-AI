
from datetime import date, datetime, time, timedelta
from typing import Optional

from sqlalchemy import func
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


def _build_user_audit_query(
    db: Session,
    user_id: int,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    event_type: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
):
    """
    Build a filtered audit query scoped to one user.
    Shared by audit history, analytics, and CSV export.
    """

    query = db.query(MemoryAuditLog).filter(
        MemoryAuditLog.user_id == user_id
    )

    # Inclusive start date
    if start_date:
        start_datetime = datetime.combine(
            start_date,
            time.min,
        )

        query = query.filter(
            MemoryAuditLog.created_at >= start_datetime
        )

    # Inclusive end date
    if end_date:
        end_datetime = datetime.combine(
            end_date + timedelta(days=1),
            time.min,
        )

        query = query.filter(
            MemoryAuditLog.created_at < end_datetime
        )

    # Exact event type
    if event_type:
        query = query.filter(
            MemoryAuditLog.event_type == event_type
        )

    # Exact status
    if status:
        query = query.filter(
            MemoryAuditLog.status == status
        )

    # Search only event types, never memory content
    if search:
        search = search.strip()

        if search:
            query = query.filter(
                MemoryAuditLog.event_type.ilike(
                    f"%{search}%"
                )
            )

    return query


def get_user_memory_audit_logs(
    db: Session,
    user_id: int,
    skip: int = 0,
    limit: int = 20,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    event_type: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
):
    """
    Retrieve filtered audit records belonging only to the user.
    """

    skip = max(0, skip)
    limit = max(1, min(limit, 100))

    query = _build_user_audit_query(
        db=db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        event_type=event_type,
        status=status,
        search=search,
    )

    return (
        query
        .order_by(
            MemoryAuditLog.created_at.desc(),
            MemoryAuditLog.id.desc(),
        )
        .offset(skip)
        .limit(limit)
        .all()
    )


def get_user_memory_audit_logs_for_export(
    db: Session,
    user_id: int,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    event_type: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
):
    """
    Retrieve ALL matching audit records for CSV export.

    No pagination is applied.
    Only records belonging to the authenticated user are returned.
    """

    query = _build_user_audit_query(
        db=db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        event_type=event_type,
        status=status,
        search=search,
    )

    return (
        query
        .order_by(
            MemoryAuditLog.created_at.desc(),
            MemoryAuditLog.id.desc(),
        )
        .all()
    )


def get_user_memory_audit_analytics(
    db: Session,
    user_id: int,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    event_type: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
):
    """
    Calculate analytics across ALL matching audit records.

    No pagination is applied.

    Results:
    - Total audit events
    - Total memories deleted
    - Event type distribution
    - Status distribution

    All queries are scoped to the authenticated user.
    """

    query = _build_user_audit_query(
        db=db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        event_type=event_type,
        status=status,
        search=search,
    )

    # Total matching audit events
    total_events = query.count()

    # Total deleted memories across matching records
    total_deleted = (
        query.with_entities(
            func.coalesce(
                func.sum(MemoryAuditLog.deleted_count),
                0,
            )
        ).scalar()
        or 0
    )

    # Event type distribution
    event_rows = (
        query.with_entities(
            MemoryAuditLog.event_type,
            func.count(MemoryAuditLog.id),
        )
        .group_by(MemoryAuditLog.event_type)
        .all()
    )

    event_distribution = [
        {
            "event_type": event_name,
            "count": count,
        }
        for event_name, count in event_rows
    ]

    # Status distribution
    status_rows = (
        query.with_entities(
            MemoryAuditLog.status,
            func.count(MemoryAuditLog.id),
        )
        .group_by(MemoryAuditLog.status)
        .all()
    )

    status_distribution = [
        {
            "status": status_name,
            "count": count,
        }
        for status_name, count in status_rows
    ]

    return {
        "total_events": total_events,
        "total_deleted": int(total_deleted),
        "event_distribution": event_distribution,
        "status_distribution": status_distribution,
    }
