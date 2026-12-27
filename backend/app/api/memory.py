
import csv
from datetime import date
from io import StringIO

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
)

from sqlalchemy.orm import Session

from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User

from app.schemas.memory import (
    APIResponse,
    MemoryCreate,
    MemoryResponse,
    MemoryAuditLogResponse,
)

from app.services.memory_service import (
    create_memory,
    get_user_memories,
    get_memories_by_type,
    update_memory,
    delete_memory,
)

from app.services.memory_audit_service import (
    get_user_memory_audit_logs,
    get_user_memory_audit_analytics,
    get_user_memory_audit_logs_for_export,
)


router = APIRouter(
    prefix="/memory",
    tags=["Memory"]
)


# --------------------------------------------------
# SHARED AUDIT FILTER VALIDATION
# --------------------------------------------------

ALLOWED_EVENT_TYPES = {
    "deletion_requested",
    "confirmation_rejected",
    "confirmation_expired",
    "memories_deleted",
    "deletion_failed",
}

ALLOWED_STATUSES = {
    "success",
    "failed",
    "expired",
}


def validate_audit_filters(
    start_date: date | None,
    end_date: date | None,
    event_type: str | None,
    status: str | None,
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=422,
            detail="start_date cannot be after end_date",
        )

    if event_type and event_type not in ALLOWED_EVENT_TYPES:
        raise HTTPException(
            status_code=422,
            detail="Invalid event_type",
        )

    if status and status not in ALLOWED_STATUSES:
        raise HTTPException(
            status_code=422,
            detail="Invalid status",
        )


# --------------------------------------------------
# CSV FORMULA INJECTION PROTECTION
# --------------------------------------------------

def safe_csv_value(value):
    """
    Prevent spreadsheet formula execution from text values.
    """

    if value is None:
        return ""

    value = str(value)

    if value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value

    return value


# --------------------------------------------------
# CREATE MEMORY
# --------------------------------------------------

@router.post(
    "/",
    response_model=APIResponse[MemoryResponse]
)
def create_new_memory(
    memory: MemoryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    created_memory = create_memory(
        db=db,
        user_id=current_user.id,
        memory_type=memory.memory_type,
        content=memory.content
    )

    return APIResponse(
        success=True,
        data=created_memory
    )


# --------------------------------------------------
# GET USER MEMORIES
# --------------------------------------------------

@router.get(
    "/user/{user_id}",
    response_model=APIResponse[list[MemoryResponse]]
)
def get_memories(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if user_id != current_user.id:
        raise HTTPException(
            status_code=404,
            detail="Memories not found"
        )

    memories = get_user_memories(
        db=db,
        user_id=current_user.id
    )

    return APIResponse(
        success=True,
        data=memories
    )


# --------------------------------------------------
# GET MEMORIES BY TYPE
# --------------------------------------------------

@router.get(
    "/user/{user_id}/{memory_type}",
    response_model=APIResponse[list[MemoryResponse]]
)
def get_memories_type(
    user_id: int,
    memory_type: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if user_id != current_user.id:
        raise HTTPException(
            status_code=404,
            detail="Memories not found"
        )

    memories = get_memories_by_type(
        db=db,
        user_id=current_user.id,
        memory_type=memory_type
    )

    return APIResponse(
        success=True,
        data=memories
    )


# --------------------------------------------------
# UPDATE MEMORY
# --------------------------------------------------

@router.put(
    "/{memory_id}",
    response_model=APIResponse[MemoryResponse]
)
def update_existing_memory(
    memory_id: int,
    memory: MemoryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    updated_memory = update_memory(
        db=db,
        memory_id=memory_id,
        user_id=current_user.id,
        memory_type=memory.memory_type,
        content=memory.content
    )

    if not updated_memory:
        raise HTTPException(
            status_code=404,
            detail="Memory not found"
        )

    return APIResponse(
        success=True,
        data=updated_memory
    )


# --------------------------------------------------
# DELETE MEMORY
# --------------------------------------------------

@router.delete(
    "/{memory_id}",
    response_model=APIResponse[MemoryResponse]
)
def delete_existing_memory(
    memory_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    deleted_memory = delete_memory(
        db=db,
        memory_id=memory_id,
        user_id=current_user.id
    )

    if not deleted_memory:
        raise HTTPException(
            status_code=404,
            detail="Memory not found"
        )

    return APIResponse(
        success=True,
        data=deleted_memory
    )


# --------------------------------------------------
# GET MEMORY AUDIT HISTORY WITH ADVANCED FILTERS
# --------------------------------------------------

@router.get(
    "/audit-logs",
    response_model=APIResponse[list[MemoryAuditLogResponse]]
)
def get_memory_audit_history(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),

    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),

    event_type: str | None = Query(
        default=None,
        min_length=1,
        max_length=50,
    ),

    status: str | None = Query(
        default=None,
        min_length=1,
        max_length=30,
    ),

    search: str | None = Query(
        default=None,
        max_length=100,
    ),

    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    validate_audit_filters(
        start_date=start_date,
        end_date=end_date,
        event_type=event_type,
        status=status,
    )

    audit_logs = get_user_memory_audit_logs(
        db=db,
        user_id=current_user.id,
        skip=skip,
        limit=limit,
        start_date=start_date,
        end_date=end_date,
        event_type=event_type,
        status=status,
        search=search,
    )

    return APIResponse(
        success=True,
        data=audit_logs
    )


# --------------------------------------------------
# EXPORT MEMORY AUDIT LOGS TO CSV
# --------------------------------------------------

@router.get(
    "/audit-logs/export",
    response_class=Response,
)
def export_memory_audit_logs(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),

    event_type: str | None = Query(
        default=None,
        min_length=1,
        max_length=50,
    ),

    status: str | None = Query(
        default=None,
        min_length=1,
        max_length=30,
    ),

    search: str | None = Query(
        default=None,
        max_length=100,
    ),

    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Export all matching audit records as a CSV file.

    Exports are:
    - Restricted to the authenticated user.
    - Filtered using the dashboard filters.
    - Not limited by pagination.
    - Free of private memory content.
    """

    validate_audit_filters(
        start_date=start_date,
        end_date=end_date,
        event_type=event_type,
        status=status,
    )

    audit_logs = get_user_memory_audit_logs_for_export(
        db=db,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        event_type=event_type,
        status=status,
        search=search,
    )

    output = StringIO(newline="")
    writer = csv.writer(output)

    # CSV column headings
    writer.writerow([
        "Audit ID",
        "Event Type",
        "Status",
        "Deleted Count",
        "Created At",
    ])

    # Export every matching record
    for log in audit_logs:
        writer.writerow([
            log.id,
            safe_csv_value(log.event_type),
            safe_csv_value(log.status),
            log.deleted_count,
            log.created_at.isoformat()
            if log.created_at else "",
        ])

    csv_content = "\ufeff" + output.getvalue()

    filename = (
        f"miraidesk_audit_logs_{date.today().isoformat()}.csv"
    )

    return Response(
        content=csv_content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{filename}"'
            ),
            "Cache-Control": "no-store",
        },
    )


# --------------------------------------------------
# GET MEMORY AUDIT ANALYTICS
# --------------------------------------------------

@router.get(
    "/audit-logs/analytics",
    response_model=APIResponse[dict]
)
def get_memory_audit_analytics(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),

    event_type: str | None = Query(
        default=None,
        min_length=1,
        max_length=50,
    ),

    status: str | None = Query(
        default=None,
        min_length=1,
        max_length=30,
    ),

    search: str | None = Query(
        default=None,
        max_length=100,
    ),

    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    validate_audit_filters(
        start_date=start_date,
        end_date=end_date,
        event_type=event_type,
        status=status,
    )

    analytics = get_user_memory_audit_analytics(
        db=db,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        event_type=event_type,
        status=status,
        search=search,
    )

    return APIResponse(
        success=True,
        data=analytics,
    )
