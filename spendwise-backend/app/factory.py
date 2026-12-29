from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp

from app.core.config import Settings, get_settings
from app.core.lifespan import lifespan
from app.core.error_handlers import register_exception_handlers

from app.middleware.request_logging import (
    RequestLoggingMiddleware,
)

# Register ORM models
from app.users import models as user_models
from app.finances import models as finance_models
from app.goals import models as goal_models
from app.expenses import models as expense_models

# Routers
from app.users.router import router as user_router
from app.expenses.router import router as expense_router
from app.auth.router import router as auth_router
from app.finances.router import router as finance_router
from app.goals.router import router as goal_router
from app.analysis.router import router as analysis_router
from app.insights.router import router as insights_router
from app.ai.router import router as ai_router
from app.dashboard.router import router as dashboard_router


def create_app(
    settings: Settings | None = None,
) -> FastAPI:

    if settings is None:
        settings = get_settings()

    app = FastAPI(
        debug=settings.debug,
        lifespan=lifespan,
    )

    app.state.settings = settings

    register_exception_handlers(app)

    app.include_router(user_router)
    app.include_router(expense_router)
    app.include_router(auth_router)
    app.include_router(finance_router)
    app.include_router(goal_router)
    app.include_router(analysis_router)
    app.include_router(insights_router)
    app.include_router(ai_router)
    app.include_router(dashboard_router)

    return app


def wrap_application(app: FastAPI) -> ASGIApp:

    settings = app.state.settings

    cors_application = CORSMiddleware(
        app,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    return RequestLoggingMiddleware(
        cors_application
    )