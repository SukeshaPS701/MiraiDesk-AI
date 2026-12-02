
import secrets
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models.memory_deletion_request import MemoryDeletionRequest
from app.services.memory_service import delete_all_user_memories


# =========================================================
# CONFIGURATION
# =========================================================

CONFIRMATION_EXPIRY_MINUTES = 5

CONFIRMATION_PHRASE = "CONFIRM DELETE ALL"


# =========================================================
# CREATE CONFIRMATION REQUEST
# =========================================================

def create_memory_deletion_request(
    db: Session,
    user_id: int,
):
    """
    Create a user-specific, single-use confirmation request.

    Any previous unused requests for this user are invalidated.
    """

    try:
        # Invalidate previous pending requests.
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

        token = secrets.token_urlsafe(32)

        now = datetime.utcnow()

        request = MemoryDeletionRequest(
            user_id=user_id,
            confirmation_token=token,
            created_at=now,
            expires_at=now + timedelta(
                minutes=CONFIRMATION_EXPIRY_MINUTES
            ),
            is_used=False,
        )

        db.add(request)

        db.commit()
        db.refresh(request)

        return request

    except Exception:
        db.rollback()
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

    Security checks:
    1. Exact confirmation phrase.
    2. Valid confirmation token.
    3. User ownership.
    4. Expiration.
    5. Single-use confirmation.

    Memory deletion and confirmation usage are committed
    together in one database transaction.
    """

    # -----------------------------------------------------
    # VALIDATE CONFIRMATION PHRASE
    # -----------------------------------------------------

    if confirmation_phrase != CONFIRMATION_PHRASE:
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

            # Expired requests are consumed without
            # deleting any memories.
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
        # COMMIT BOTH OPERATIONS TOGETHER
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
        # If anything fails, undo both operations.
        db.rollback()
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

    Expired requests are intentionally included so
    the confirmation service can handle expiration.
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
