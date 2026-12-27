from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.exceptions import (
    ApplicationError,
    ExpenseNotFoundError,
    GoalNotFoundError,
    DuplicateEmailError,
    InvalidCredentialsError,
    InvalidGoalPriorityError,
    DatabaseUnavailableError,
    AIProviderError,
    AIProviderUnavailableError,
    AIProviderTimeoutError,
    InvalidAccessTokenError,
    AuthenticatedUserNotFoundError,
    FinancialGoalNotFoundError,
)

from app.analysis.exceptions import (
    FutureMonthAnalysisError,
    MonthlyFinanceNotFoundError,
)

from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder
import logging

from app.core.exceptions import InfrastructureError

logger = logging.getLogger(__name__)

ERROR_MAP = {
    ExpenseNotFoundError: (
        404,
        "EXPENSE_NOT_FOUND",
        "Expense not found",
    ),
    GoalNotFoundError: (
        404,
        "GOAL_NOT_FOUND",
        "Goal not found",
    ),
    DuplicateEmailError: (
        409,
        "EMAIL_ALREADY_REGISTERED",
        "Email already registered",
    ),
    InvalidCredentialsError: (
        401,
        "INVALID_CREDENTIALS",
        "Incorrect email or password",
    ),
    InvalidGoalPriorityError: (
        400,
        "INVALID_GOAL_PRIORITY",
        "Invalid goal or priority position",
    ),
    FutureMonthAnalysisError: (
        400,
        "FUTURE_MONTH_ANALYSIS",
        "Future month analysis is not available",
    ),
    MonthlyFinanceNotFoundError: (
        404,
        "MONTHLY_FINANCE_NOT_FOUND",
        "Monthly finance not found",
    ),
    DatabaseUnavailableError: (
        503,
        "DATABASE_UNAVAILABLE",
        "Database is temporarily unavailable",
    ),
    AIProviderError: (
        502,
        "AI_PROVIDER_ERROR",
        "Unable to process the AI request.",
    ),
    AIProviderUnavailableError: (
        503,
        "AI_PROVIDER_UNAVAILABLE",
        "AI service is temporarily unavailable. Please try again later.",
    ),
    AIProviderTimeoutError: (
        504,
        "AI_PROVIDER_TIMEOUT",
        "AI service request timed out.",
    ),
    InvalidAccessTokenError: (
        401,
        "INVALID_ACCESS_TOKEN",
        "Invalid or expired token",
    ),

    AuthenticatedUserNotFoundError: (
        401,
        "INVALID_ACCESS_TOKEN",
        "User not found",
    ),

    FinancialGoalNotFoundError: (
        404,
        "GOAL_NOT_FOUND",
        "Financial goal not found",
    ),
}


async def handle_application_error(
    request: Request,
    exc: ApplicationError,
):
    status_code, code, detail = ERROR_MAP.get(
        type(exc),
        (
            500,
            "INTERNAL_SERVER_ERROR",
            "An unexpected error occurred.",
        ),
    )

    if status_code >= 500:
        logger.error(
            "Application operation failed",
            extra={
                "event": "application_error",
                "error_code": code,
                "error_type": type(exc).__name__,
                "status_code": status_code,
            },
        )

    else:
        logger.debug(
            "Application request rejected",
            extra={
                "event": "application_error",
                "error_code": code,
                "error_type": type(exc).__name__,
                "status_code": status_code,
            },
        )

    return JSONResponse(
        status_code=status_code,
        content={
            "detail": detail,
            "code": code,
        },
        headers=(
            {"WWW-Authenticate": "Bearer"}
            if status_code == 401
            else None
        ),
    )

async def handle_http_error(
    request: Request,
    exc: StarletteHTTPException,
):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": jsonable_encoder(exc.detail),
            "code": f"HTTP_{exc.status_code}",
        },
        headers=exc.headers,
    )

async def handle_validation_error(
    request: Request,
    exc: RequestValidationError,
):
    errors = [
        {
            "loc": error["loc"],
            "msg": "Invalid or missing value",
            "type": error["type"],
        }
        for error in exc.errors()
    ]

    return JSONResponse(
        status_code=422,
        content={
            "detail": jsonable_encoder(errors),
            "code": "VALIDATION_ERROR",
        },
    )

async def handle_unexpected_error(
    request: Request,
    exc: Exception,
):
    logger.error(
        "Unexpected application failure",
        extra={
            "event": "unexpected_error",
            "error_code": "INTERNAL_SERVER_ERROR",
            "error_type": type(exc).__name__,
            "status_code": 500,
        },
    )

    return JSONResponse(
        status_code=500,
        content={
            "detail": "An unexpected error occurred.",
            "code": "INTERNAL_SERVER_ERROR",
        },
    )

def register_exception_handlers(app: FastAPI):
    app.add_exception_handler(
        ApplicationError,
        handle_application_error,
    )

    app.add_exception_handler(
        StarletteHTTPException,
        handle_http_error,
    )

    app.add_exception_handler(
        RequestValidationError,
        handle_validation_error,
    )

    app.add_exception_handler(
        Exception,
        handle_unexpected_error,
    )