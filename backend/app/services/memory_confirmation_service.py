
import secrets
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models.memory_deletion_request import MemoryDeletionRequest
from app.services.memory_service import delete_all_user_memories
from app.services.memory_audit_service import create_memory_audit_log


# =========================================================
# CONFIGURATION
# =========================================================

CONFIRMATION_EXPIRY_MINUTES = 5
CONFIRMATION_PHRASE = "CONFIRM DELETE ALL"


# =========================================================
# BEST-EFFORT FAILURE AUDIT
# =========================================================

def _record_audit_best_effort(
    db: Session,
    user_id: int,
    event_type: str,
    status: str,
    deleted_count: int = 0,
):
    """
    Attempt to record an audit event without hiding
    the original operation's exception.
    """

    try:
        create_memory_audit_log(
            db=db,
            user_id=user_id,
            event_type=event_type,
            status=status,
            deleted_count=deleted_count,
            commit=True,
        )
    except Exception:
        db.rollback()


# =========================================================
# CREATE CONFIRMATION REQUEST
# =========================================================

def create_memory_deletion_request(
    db: Session,
    user_id: int,
):
    """
    Create a user-specific, single-use confirmation request.

    Previous unused requests are invalidated.
    Request creation and its audit event share one transaction.
    """

    try:
        (
            db.query(MemoryDeletionRequest)
            .filter(
                MemoryDeletionRequest.user_id == user_id,
                MemoryDeletionRequest.is_used.is_(False),
            )
            .update(
                {"is_used": True},
                synchronize_session=False,
            )
        )

        now = datetime.utcnow()

        request = MemoryDeletionRequest(
            user_id=user_id,
            confirmation_token=secrets.token_urlsafe(32),
            created_at=now,
            expires_at=now + timedelta(
                minutes=CONFIRMATION_EXPIRY_MINUTES
            ),
            is_used=False,
        )

        db.add(request)

        create_memory_audit_log(
            db=db,
            user_id=user_id,
            event_type="deletion_requested",
            status="success",
            commit=False,
        )

        db.commit()
        db.refresh(request)

        return request

    except Exception:
        db.rollback()

        _record_audit_best_effort(
            db=db,
            user_id=user_id,
            event_type="deletion_failed",
            status="failed",
        )

        raise


# =========================================================
# CONFIRM AND DELETE ALL MEMORIES
# =========================================================

def confirm_memory_deletion(
    db: Session,
    user_id: int,
    confirmation_token: str,
    confirmation_phrase: str,
):
    """
    Validate a pending confirmation and delete only
    the current user's memories.

    Memory deletion, confirmation consumption, and
    successful audit logging share one transaction.
    """

    # -----------------------------------------------------
    # VALIDATE CONFIRMATION PHRASE
    # -----------------------------------------------------

    if confirmation_phrase != CONFIRMATION_PHRASE:
        create_memory_audit_log(
            db=db,
            user_id=user_id,
            event_type="confirmation_rejected",
            status="failed",
        )

        return {
            "success": False,
            "status": "invalid_confirmation",
            "deleted_count": 0,
            "response": (
                "Confirmation phrase is incorrect. "
                "No memories were deleted."
            ),
        }

    # -----------------------------------------------------
    # VALIDATE TOKEN
    # -----------------------------------------------------

    if not confirmation_token:
        create_memory_audit_log(
            db=db,
            user_id=user_id,
            event_type="confirmation_rejected",
            status="failed",
        )

        return {
            "success": False,
            "status": "invalid_confirmation",
            "deleted_count": 0,
            "response": (
                "No valid confirmation request was supplied. "
                "Please request bulk deletion again."
            ),
        }

    try:
        now = datetime.utcnow()

        # -------------------------------------------------
        # FIND AND LOCK CONFIRMATION REQUEST
        # -------------------------------------------------

        request = (
            db.query(MemoryDeletionRequest)
            .filter(
                MemoryDeletionRequest.user_id == user_id,
                MemoryDeletionRequest.confirmation_token
                == confirmation_token,
                MemoryDeletionRequest.is_used.is_(False),
            )
            .with_for_update()
            .first()
        )

        # -------------------------------------------------
        # REQUEST NOT FOUND OR ALREADY USED
        # -------------------------------------------------

        if not request:
            create_memory_audit_log(
                db=db,
                user_id=user_id,
                event_type="confirmation_rejected",
                status="failed",
            )

            return {
                "success": False,
                "status": "not_found",
                "deleted_count": 0,
                "response": (
                    "No active confirmation request was found. "
                    "Please request bulk deletion again."
                ),
            }

        # -------------------------------------------------
        # CHECK EXPIRATION
        # -------------------------------------------------

        if request.expires_at <= now:
            request.is_used = True

            create_memory_audit_log(
                db=db,
                user_id=user_id,
                event_type="confirmation_expired",
                status="expired",
                commit=False,
            )

            db.commit()

            return {
                "success": False,
                "status": "expired",
                "deleted_count": 0,
                "response": (
                    "Your confirmation request has expired. "
                    "No memories were deleted. "
                    "Please request bulk deletion again."
                ),
            }

        # -------------------------------------------------
        # DELETE USER MEMORIES WITHOUT COMMITTING
        # -------------------------------------------------

        deleted_count = delete_all_user_memories(
            db=db,
            user_id=user_id,
            commit=False,
        )

        # -------------------------------------------------
        # MARK CONFIRMATION AS USED
        # -------------------------------------------------

        request.is_used = True

        # -------------------------------------------------
        # CREATE SUCCESS AUDIT EVENT
        # -------------------------------------------------

        create_memory_audit_log(
            db=db,
            user_id=user_id,
            event_type="memories_deleted",
            status="success",
            deleted_count=deleted_count,
            commit=False,
        )

        # -------------------------------------------------
        # COMMIT ALL OPERATIONS TOGETHER
        # -------------------------------------------------

        db.commit()

        return {
            "success": True,
            "status": "success",
            "deleted_count": deleted_count,
            "response": (
                "Bulk memory deletion completed successfully. "
                f"{deleted_count} saved memories were deleted."
            ),
        }

    except Exception:
        db.rollback()

        _record_audit_best_effort(
            db=db,
            user_id=user_id,
            event_type="deletion_failed",
            status="failed",
        )

        raise


# =========================================================
# GET PENDING MEMORY DELETION REQUEST
# =========================================================

def get_pending_memory_deletion_request(
    db: Session,
    user_id: int,
):
    """
    Retrieve the latest unused deletion request
    belonging to the specified user.
    """

    return (
        db.query(MemoryDeletionRequest)
        .filter(
            MemoryDeletionRequest.user_id == user_id,
            MemoryDeletionRequest.is_used.is_(False),
        )
        .order_by(
            MemoryDeletionRequest.created_at.desc()
        )
        .first()
    )
