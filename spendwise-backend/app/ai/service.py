from sqlalchemy.orm import Session

from app.ai.schemas import AIContext
import httpx

from app.analysis.service import get_monthly_analysis
from app.insights.service import get_monthly_insights
from app.goals.service import get_goal_analysis
from app.expenses.service import get_recent_expenses


from app.ai.prompts import (
    SPENDWISE_SYSTEM_PROMPT,
    build_user_prompt,
)

from app.core.exceptions import (
    AIProviderError,
    AIProviderUnavailableError,
    AIProviderTimeoutError,
)


from google.genai.errors import (
    ServerError,
    ClientError,
)

import logging

from google.genai import types
from time import perf_counter

from google import genai
from app.core.config import Settings

logger = logging.getLogger(__name__)

def build_ai_context(
    db: Session,
    user_id: int,
    month: int,
    year: int,
):
    analysis = get_monthly_analysis(
        db=db,
        user_id=user_id,
        month=month,
        year=year,
    )

    insights = get_monthly_insights(
        db=db,
        user_id=user_id,
        month=month,
        year=year,
    )

    goal_analysis = get_goal_analysis(
        db=db,
        user_id=user_id,
    )

    recent_expenses = get_recent_expenses(
        db=db,
        user_id=user_id,
    )

    return AIContext(
        analysis=analysis,
        insights=insights,
        goal_analysis=goal_analysis,
        recent_expenses=recent_expenses,
    )


def generate_ai_response(
    db: Session,
    user_id: int,
    month: int,
    year: int,
    question: str,
    client: genai.Client,
    settings: Settings,
):
    context = build_ai_context(
        db=db,
        user_id=user_id,
        month=month,
        year=year,
    )

    user_prompt = build_user_prompt(
        context=context,
        question=question,
    )

    try:
        provider_start_time = perf_counter()
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=SPENDWISE_SYSTEM_PROMPT,
            ),
        )


        logger.info(
            "AI provider call completed",
            extra={
                "event": "ai_provider_completed",
                "duration_ms": round(
                    (perf_counter() - provider_start_time) * 1000,
                    2,
                ),
            },
        )

        return response.text

    except ServerError as exc:
        raise AIProviderUnavailableError() from exc

    except ClientError as exc:
        raise AIProviderError() from exc

    except (TimeoutError, httpx.TimeoutException) as exc:
        raise AIProviderTimeoutError() from exc

    except httpx.ConnectError as exc:
        raise AIProviderUnavailableError() from exc