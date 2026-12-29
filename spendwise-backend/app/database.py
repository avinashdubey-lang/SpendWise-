from fastapi import Request

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker, declarative_base

from sqlalchemy.exc import (
    SQLAlchemyError,
    DBAPIError,
    TimeoutError as SQLAlchemyTimeoutError,
)

from app.core.config import Settings
from app.core.exceptions import DatabaseUnavailableError


Base = declarative_base()


def create_database_engine(settings: Settings) -> Engine:
    return create_engine(
        settings.database_url.get_secret_value(),
        hide_parameters=True,
        pool_pre_ping=True,
    )


def create_session_factory(engine: Engine):
    return sessionmaker(bind=engine)


def get_db(request: Request):

    session_factory = request.app.state.session_factory

    db = session_factory()

    try:
        yield db

    except SQLAlchemyTimeoutError as exc:
        db.rollback()
        raise DatabaseUnavailableError() from exc

    except DBAPIError as exc:
        db.rollback()

        sqlstate = getattr(exc.orig, "pgcode", None)

        if (
            exc.connection_invalidated
            or (sqlstate and sqlstate.startswith("08"))
        ):
            raise DatabaseUnavailableError() from exc

        raise

    except SQLAlchemyError:
        db.rollback()
        raise

    finally:
        db.close()