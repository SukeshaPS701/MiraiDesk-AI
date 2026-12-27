
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User

from app.schemas.feedback import (
    FeedbackCreate,
    FeedbackResponse,
    FeedbackAnalytics,
)
from app.schemas.memory import APIResponse

from app.services.feedback_service import (
    submit_feedback,
    get_feedback_for_message,
    get_feedback_analytics,
)


router = APIRouter(
    prefix="/feedback",
    tags=["Feedback"],
)


@router.post(
    "/{message_id}",
    response_model=APIResponse[FeedbackResponse],
)
def create_or_update_feedback(
    message_id: int,
    feedback: FeedbackCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    saved_feedback = submit_feedback(
        db=db,
        user_id=current_user.id,
        message_id=message_id,
        rating=feedback.rating,
        comment=feedback.comment,
    )

    if not saved_feedback:
        raise HTTPException(
            status_code=404,
            detail="Assistant message not found",
        )

    return APIResponse(
        success=True,
        data=saved_feedback,
    )


@router.get(
    "/{message_id}",
    response_model=APIResponse[FeedbackResponse | None],
)
def retrieve_feedback(
    message_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    feedback = get_feedback_for_message(
        db=db,
        user_id=current_user.id,
        message_id=message_id,
    )

    if feedback is None:
        # Distinguish an unowned or invalid message from
        # an owned message that has not yet been rated.
        from app.services.feedback_service import (
            get_owned_assistant_message,
        )

        message = get_owned_assistant_message(
            db=db,
            message_id=message_id,
            user_id=current_user.id,
        )

        if not message:
            raise HTTPException(
                status_code=404,
                detail="Assistant message not found",
            )

    return APIResponse(
        success=True,
        data=feedback,
    )


@router.get(
    "/analytics/summary",
    response_model=APIResponse[FeedbackAnalytics],
)
def retrieve_feedback_analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analytics = get_feedback_analytics(
        db=db,
        user_id=current_user.id,
    )

    return APIResponse(
        success=True,
        data=analytics,
    )
