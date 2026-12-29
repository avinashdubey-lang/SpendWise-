from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from sqlalchemy.exc import (
    OperationalError,
    IntegrityError,
    TimeoutError as SQLAlchemyTimeoutError,
)

from app import database
from app.core.exceptions import DatabaseUnavailableError


@pytest.fixture
def db_dependency():

    session = Mock()

    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                session_factory=lambda: session
            )
        )
    )

    dependency = database.get_db(request)

    assert next(dependency) is session

    try:
        yield dependency, session

    finally:
        dependency.close()


def test_normal_session_cleanup(db_dependency):
    dependency, session = db_dependency

    with pytest.raises(StopIteration):
        next(dependency)

    session.close.assert_called_once()
    session.rollback.assert_not_called()


def test_pool_timeout_translation(db_dependency):
    dependency, session = db_dependency

    original_error = SQLAlchemyTimeoutError(
        "Connection pool exhausted"
    )

    with pytest.raises(DatabaseUnavailableError) as caught:
        dependency.throw(original_error)

    assert caught.value.__cause__ is original_error

    session.rollback.assert_called_once()
    session.close.assert_called_once()


def test_invalidated_connection_translation(db_dependency):
    dependency, session = db_dependency

    original_error = OperationalError(
        "SELECT 1",
        {},
        Exception("Connection lost"),
        connection_invalidated=True,
    )

    with pytest.raises(DatabaseUnavailableError):
        dependency.throw(original_error)

    session.rollback.assert_called_once()
    session.close.assert_called_once()


def test_connection_sqlstate_translation(db_dependency):
    dependency, session = db_dependency

    class ConnectionFailure(Exception):
        pgcode = "08006"

    original_error = OperationalError(
        "SELECT 1",
        {},
        ConnectionFailure(),
    )

    with pytest.raises(DatabaseUnavailableError):
        dependency.throw(original_error)

    session.rollback.assert_called_once()
    session.close.assert_called_once()


def test_integrity_error_is_not_database_unavailability(
    db_dependency,
):
    dependency, session = db_dependency

    original_error = IntegrityError(
        "INSERT INTO users",
        {},
        Exception("Constraint violation"),
    )

    with pytest.raises(IntegrityError) as caught:
        dependency.throw(original_error)

    assert caught.value is original_error

    session.rollback.assert_called_once()
    session.close.assert_called_once()