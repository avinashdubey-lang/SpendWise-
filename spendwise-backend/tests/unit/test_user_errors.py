from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy.exc import IntegrityError

from app.users.service import create_user
from app.users.schemas import UserCreate
from app.core.exceptions import DuplicateEmailError


@pytest.mark.parametrize(
    "sqlstate, constraint, expected_exception",
    [
        (
            "23505",
            "users_email_key",
            DuplicateEmailError,
        ),
        (
            "23505",
            "users_pkey",
            IntegrityError,
        ),
        (
            "23502",
            None,
            IntegrityError,
        ),
    ],
)
def test_registration_integrity_error_translation(
    monkeypatch,
    sqlstate,
    constraint,
    expected_exception,
):
    db = Mock()

    monkeypatch.setattr(
        "app.users.service.User",
        Mock(),
    )

    db.query.return_value.filter.return_value.first.return_value = None

    monkeypatch.setattr(
        "app.users.service.hash_password",
        lambda password: "mocked-password-hash",
    )

    original_error = Exception("Database constraint violation")
    original_error.pgcode = sqlstate
    original_error.diag = SimpleNamespace(
        constraint_name=constraint,
    )

    integrity_error = IntegrityError(
        "INSERT INTO users",
        {},
        original_error,
    )

    db.commit.side_effect = integrity_error

    user_data = UserCreate(
        name="Test User",
        email="test@example.com",
        password="TestPassword123!",
    )

    with pytest.raises(expected_exception) as caught:
        create_user(db=db, user_data=user_data)

    db.rollback.assert_called_once()
    db.refresh.assert_not_called()

    if expected_exception is DuplicateEmailError:
        assert caught.value.__cause__ is integrity_error
    else:
        assert caught.value is integrity_error