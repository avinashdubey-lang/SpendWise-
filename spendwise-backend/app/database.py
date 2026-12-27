from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from app.core.config import get_settings
from sqlalchemy.exc import (
    SQLAlchemyError,
    DBAPIError,
    TimeoutError as SQLAlchemyTimeoutError,
)

from app.core.exceptions import DatabaseUnavailableError
settings = get_settings()
DATABASE_URL = settings.database_url.get_secret_value()

engine = create_engine(
    DATABASE_URL,
    hide_parameters=True,
)

SessionLocal = sessionmaker(bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()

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