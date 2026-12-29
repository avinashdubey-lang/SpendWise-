from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth.schemas import LoginRequest, TokenResponse
from app.auth.service import authenticate_user
from app.core.exceptions import InvalidCredentialsError
from app.core.config import Settings
from app.core.dependencies import get_app_settings


router = APIRouter(
    prefix="/auth",
    tags=["Auth"],
)


@router.post(
    "/login",
    response_model=TokenResponse,
)
def login(
    login_data: LoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
):
    access_token = authenticate_user(
        db=db,
        email=login_data.email,
        password=login_data.password,
        settings=settings,
    )

    if access_token is None:
        raise InvalidCredentialsError()

    return {
        "access_token": access_token,
        "token_type": "bearer",
    }