
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.memory import APIResponse


class FeedbackCreate(BaseModel):
    rating: Literal["helpful", "not_helpful"]

    comment: str | None = Field(
        default=None,
        max_length=1000,
    )

    @field_validator("comment")
    @classmethod
    def validate_comment(cls, value):
        if value is None:
            return None

        cleaned = value.strip()

        return cleaned or None


class FeedbackResponse(BaseModel):
    id: int
    user_id: int
    message_id: int
    rating: Literal["helpful", "not_helpful"]
    comment: str | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class FeedbackAnalytics(BaseModel):
    total_feedback: int
    helpful: int
    not_helpful: int


FeedbackAPIResponse = APIResponse[FeedbackResponse]
FeedbackAnalyticsAPIResponse = APIResponse[FeedbackAnalytics]
