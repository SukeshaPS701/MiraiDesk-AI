
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from app.database.database import Base


class ResponseFeedback(Base):
    __tablename__ = "response_feedback"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "message_id",
            name="uq_response_feedback_user_message",
        ),
        CheckConstraint(
            "rating IN ('helpful', 'not_helpful')",
            name="ck_response_feedback_rating",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    message_id = Column(
        Integer,
        ForeignKey("messages.id"),
        nullable=False,
        index=True,
    )

    rating = Column(
        String(20),
        nullable=False,
    )

    comment = Column(
        Text,
        nullable=True,
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )
