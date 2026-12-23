from fastapi import (
    APIRouter,
    Depends,
    Query,
)
from sqlalchemy.orm import Session

from app.database import get_db
from app.users.models import User
from app.auth.dependencies import get_current_user


from app.insights.schemas import MonthlyInsightsResponse
from app.insights.service import get_monthly_insights


router = APIRouter(
    prefix="/insights",
    tags=["Insights"],
)


@router.get(
    "/monthly",
    response_model=MonthlyInsightsResponse,
)
def monthly_insights(
    month: int = Query(ge=1, le=12),
    year: int = Query(ge=2000, le=2100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_monthly_insights(
        db=db,
        user_id=current_user.id,
        month=month,
        year=year,
    )
