
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.service import AIService
from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.services.conversation_search_service import (
    search_user_conversations,
    ConversationSearchError,
)


router = APIRouter(
    prefix="/conversations",
    tags=["Conversation Search"],
)


class ConversationSearchRequest(BaseModel):
    query: str = Field(
        min_length=2,
        max_length=500,
    )

    limit: int = Field(
        default=10,
        ge=1,
        le=10,
    )

    page: int = Field(
        default=1,
        ge=1,
    )

    role: str = Field(
        default="all",
    )

    start_date: date | None = None

    end_date: date | None = None


@router.post("/search")
def search_conversations(
    request: ConversationSearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ai_service = AIService()

    if ai_service.client is None:
        raise HTTPException(
            status_code=503,
            detail="Conversation search is temporarily unavailable.",
        )

    try:
        results = search_user_conversations(
            db=db,
            user_id=current_user.id,
            query=request.query,
            ai_client=ai_service.client,
            limit=request.limit,
            role=request.role,
            start_date=request.start_date,
            end_date=request.end_date,
            page=request.page,
            include_metadata=True,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from None

    except ConversationSearchError:
        raise HTTPException(
            status_code=503,
            detail="Conversation search is temporarily unavailable.",
        ) from None

    return {
        "success": True,
        "data": results["data"],
        "count": len(results["data"]),
        "pagination": results["pagination"],
    }
