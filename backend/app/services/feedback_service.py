
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.models.conversation import Conversation
from app.models.message import Message
from app.models.response_feedback import ResponseFeedback


def get_owned_assistant_message(
    db: Session,
    message_id: int,
    user_id: int,
):
    """Return an assistant message belonging to this user."""

    return (
        db.query(Message)
        .join(
            Conversation,
            Message.conversation_id == Conversation.id,
        )
        .filter(
            Message.id == message_id,
            Conversation.user_id == user_id,
            Message.role == "assistant",
        )
        .first()
    )


def submit_feedback(
    db: Session,
    user_id: int,
    message_id: int,
    rating: str,
    comment: str | None = None,
):
    """
    Create or update feedback for an owned assistant message.

    Returns None if the message does not exist, is not an
    assistant response, or does not belong to the user.
    """

    message = get_owned_assistant_message(
        db=db,
        message_id=message_id,
        user_id=user_id,
    )

    if not message:
        return None

    feedback = (
        db.query(ResponseFeedback)
        .filter(
            ResponseFeedback.user_id == user_id,
            ResponseFeedback.message_id == message_id,
        )
        .first()
    )

    try:
        if feedback:
            feedback.rating = rating
            feedback.comment = comment
        else:
            feedback = ResponseFeedback(
                user_id=user_id,
                message_id=message_id,
                rating=rating,
                comment=comment,
            )
            db.add(feedback)

        db.commit()
        db.refresh(feedback)

        return feedback

    except Exception:
        db.rollback()
        raise


def get_feedback_for_message(
    db: Session,
    user_id: int,
    message_id: int,
):
    """Retrieve the current user's feedback for an assistant message."""

    message = get_owned_assistant_message(
        db=db,
        message_id=message_id,
        user_id=user_id,
    )

    if not message:
        return None

    return (
        db.query(ResponseFeedback)
        .filter(
            ResponseFeedback.user_id == user_id,
            ResponseFeedback.message_id == message_id,
        )
        .first()
    )


def get_feedback_analytics(
    db: Session,
    user_id: int,
):
    """Return feedback counts belonging only to this user."""

    result = (
        db.query(
            func.count(ResponseFeedback.id).label("total_feedback"),
            func.sum(
                case(
                    (ResponseFeedback.rating == "helpful", 1),
                    else_=0,
                )
            ).label("helpful"),
            func.sum(
                case(
                    (ResponseFeedback.rating == "not_helpful", 1),
                    else_=0,
                )
            ).label("not_helpful"),
        )
        .filter(ResponseFeedback.user_id == user_id)
        .one()
    )

    return {
        "total_feedback": result.total_feedback or 0,
        "helpful": result.helpful or 0,
        "not_helpful": result.not_helpful or 0,
    }
