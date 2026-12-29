from fastapi import (
    APIRouter,
    Depends,
    Query,
)
from sqlalchemy.orm import Session

from app.database import get_db
from app.users.models import User
from app.auth.dependencies import get_current_user

from app.ai.schemas import (
    AIContext,
    AIChatRequest,
    AIChatResponse,
)

from app.ai.service import (
    build_ai_context,
    generate_ai_response,
)

from google import genai

from app.ai.dependencies import get_ai_client
from app.core.dependencies import get_app_settings
from app.core.config import Settings


router = APIRouter(
    prefix="/ai",
    tags=["AI"],
)


@router.get(
    "/context",
    response_model=AIContext,
)
def get_ai_context(
    month: int = Query(ge=1, le=12),
    year: int = Query(ge=2000, le=2100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return build_ai_context(
        db=db,
        user_id=current_user.id,
        month=month,
        year=year,
    )


@router.post(
    "/chat",
    response_model=AIChatResponse,
)
def chat_with_ai(
    chat_data: AIChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    ai_client: genai.Client = Depends(get_ai_client),
    settings: Settings = Depends(get_app_settings),
):
    response = generate_ai_response(
        db=db,
        user_id=current_user.id,
        month=chat_data.month,
        year=chat_data.year,
        question=chat_data.question,
        client=ai_client,
        settings=settings,
    )

    return {"response": response}