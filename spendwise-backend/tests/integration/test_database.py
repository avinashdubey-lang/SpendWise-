import pytest
from sqlalchemy import text


@pytest.mark.integration
def test_database_connection(db_session):

    result = db_session.execute(
        text("SELECT current_database(), current_user")
    ).one()

    assert result[0] == "spendwise_test"
    assert result[1] == "spendwise_test_user"

@pytest.mark.integration
def test_database_schema(db_engine):

    from sqlalchemy import inspect

    inspector = inspect(db_engine)

    tables = set(inspector.get_table_names())

    expected_tables = {
        "users",
        "expenses",
        "monthly_finances",
        "financial_goals"
    }

    assert expected_tables.issubset(tables)

@pytest.mark.integration
def test_transaction_rollback(db_engine):
    from sqlalchemy.orm import Session
    from uuid import uuid4

    email = f"rollback-{uuid4().hex}@example.com"

    with db_engine.connect() as connection:
        transaction = connection.begin()

        session = Session(
            bind=connection,
            join_transaction_mode="create_savepoint"
        )

        try:
            session.execute(
                text("""
                    INSERT INTO users (name, email, password_hash)
                    VALUES (:name, :email, :password_hash)
                """),
                {
                    "name": "Rollback Test",
                    "email": email,
                    "password_hash": "dummy-hash"
                }
            )

            session.commit()

            count = session.execute(
                text("SELECT COUNT(*) FROM users WHERE email = :email"),
                {"email": email}
            ).scalar_one()

            assert count == 1
            assert transaction.is_active

        finally:
            try:
                session.close()
            finally:
                transaction.rollback()

    with db_engine.connect() as connection:
        count = connection.execute(
            text("SELECT COUNT(*) FROM users WHERE email = :email"),
            {"email": email}
        ).scalar_one()

        assert count == 0