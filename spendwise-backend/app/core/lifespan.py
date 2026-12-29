import logging

from contextlib import asynccontextmanager, AsyncExitStack

from fastapi import FastAPI
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool

from app.database import (
    create_database_engine,
    create_session_factory,
)

from app.ai.client import create_ai_client


logger = logging.getLogger(__name__)


def verify_database_connection(engine):
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))


@asynccontextmanager
async def lifespan(app: FastAPI):

    settings = app.state.settings

    logger.info(
        "Application startup initiated",
        extra={"event": "application_starting"},
    )

    try:
        async with AsyncExitStack() as stack:

            engine = create_database_engine(settings)

            stack.push_async_callback(
                run_in_threadpool,
                engine.dispose,
            )

            await run_in_threadpool(
                verify_database_connection,
                engine,
            )

            app.state.engine = engine

            app.state.session_factory = (
                create_session_factory(engine)
            )

            logger.info(
                "Database initialized",
                extra={"event": "database_initialized"},
            )

            ai_client = create_ai_client(settings)

            stack.push_async_callback(
                run_in_threadpool,
                ai_client.close,
            )

            app.state.ai_client = ai_client

            logger.info(
                "AI client initialized",
                extra={"event": "ai_client_initialized"},
            )

            logger.info(
                "Application startup completed",
                extra={"event": "application_started"},
            )

            try:
                yield

            finally:
                logger.info(
                    "Application shutdown initiated",
                    extra={"event": "application_stopping"},
                )

    except Exception as exc:
        logger.error(
            "Application lifecycle failed",
            extra={
                "event": "application_lifecycle_failed",
                "error_type": type(exc).__name__,
            },
        )
        raise

    else:
        logger.info(
            "Application shutdown completed",
            extra={"event": "application_stopped"},
        )

    finally:
        app.state.engine = None
        app.state.session_factory = None
        app.state.ai_client = None