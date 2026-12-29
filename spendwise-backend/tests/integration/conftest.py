import os
import pytest

from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.config import get_settings


@pytest.fixture(scope="session")
def db_engine():

    if os.getenv("APP_ENV") != "testing":
        pytest.fail("Integration tests require APP_ENV=testing")

    get_settings.cache_clear()
    settings = get_settings()

    if settings.app_env != "testing":
        pytest.fail("Unsafe application environment")

    from app.database import create_database_engine, Base

    engine = create_database_engine(settings)

    try:
        with engine.connect() as connection:
            database, user = connection.execute(
                text("SELECT current_database(), current_user")
            ).one()

            if database != "spendwise_test":
                pytest.fail("Unsafe database connection")

            if user != "spendwise_test_user":
                pytest.fail("Unsafe database user")

        from app.users import models as user_models
        from app.finances import models as finance_models
        from app.goals import models as goal_models
        from app.expenses import models as expense_models

        Base.metadata.create_all(bind=engine)

        yield engine

    finally:
        engine.dispose()

@pytest.fixture(scope="function")
def db_session(db_engine):

    connection = db_engine.connect()
    transaction = connection.begin()

    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint"
    )

    try:
        yield session

    finally:
        try:
            session.close()
        finally:
            try:
                transaction.rollback()
            finally:
                connection.close()

@pytest.fixture
def test_app(db_session, monkeypatch):

    from unittest.mock import Mock

    from app.factory import create_app
    from app.database import get_db

    monkeypatch.setattr(
        "app.core.lifespan.create_ai_client",
        lambda settings: Mock(),
    )

    app = create_app(get_settings())

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        yield app

    finally:
        app.dependency_overrides.clear()



@pytest.fixture(scope="function")
def client(db_session, monkeypatch):

    from unittest.mock import Mock
    from fastapi.testclient import TestClient

    from app.factory import create_app, wrap_application
    from app.database import get_db

    monkeypatch.setattr(
        "app.core.lifespan.create_ai_client",
        lambda settings: Mock(),
    )

    app = create_app(get_settings())

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(wrap_application(app)) as test_client:
            yield test_client

    finally:
        app.dependency_overrides.clear()

@pytest.fixture
def user_payload():
    from uuid import uuid4

    return {
        "name": "Test User",
        "email": f"test-{uuid4().hex}@example.com",
        "password": "TestPassword123!"
    }


@pytest.fixture
def registered_user(client, user_payload):
    response = client.post(
        "/users/register",
        json=user_payload
    )

    assert response.status_code == 201

    return {
        **user_payload,
        "id": response.json()["id"]
    }


@pytest.fixture
def auth_headers(client, registered_user):
    response = client.post(
        "/auth/login",
        json={
            "email": registered_user["email"],
            "password": registered_user["password"]
        }
    )

    assert response.status_code == 200

    token = response.json()["access_token"]

    return {
        "Authorization": f"Bearer {token}"
    }

@pytest.fixture
def second_user_headers(client):
    from uuid import uuid4

    payload = {
        "name": "Second Test User",
        "email": f"second-{uuid4().hex}@example.com",
        "password": "TestPassword123!"
    }

    response = client.post(
        "/users/register",
        json=payload
    )

    assert response.status_code == 201

    response = client.post(
        "/auth/login",
        json={
            "email": payload["email"],
            "password": payload["password"]
        }
    )

    assert response.status_code == 200

    return {
        "Authorization": (
            f"Bearer {response.json()['access_token']}"
        )
    }

@pytest.fixture
def expense_payload():
    from datetime import date

    return {
        "amount": "500.00",
        "description": "Test Expense",
        "category": "Food",
        "expense_date": date.today().isoformat()
    }


@pytest.fixture
def finance_payload():
    from datetime import date

    today = date.today()

    return {
        "month": today.month,
        "year": today.year,
        "available_money": "10000.00"
    }


@pytest.fixture
def goal_payload():
    from datetime import date, timedelta

    return {
        "name": "Laptop",
        "target_amount": "50000.00",
        "saved_amount": "5000.00",
        "deadline": (
            date.today() + timedelta(days=365)
        ).isoformat(),
        "reason": "Purchase a new laptop"
    }

@pytest.fixture
def mock_gemini(client):

    from unittest.mock import Mock
    from app.ai.dependencies import get_ai_client

    app = client.app.app.app

    mock_client = Mock()

    app.dependency_overrides[get_ai_client] = (
        lambda: mock_client
    )

    try:
        yield mock_client.models.generate_content

    finally:
        app.dependency_overrides.pop(
            get_ai_client,
            None,
        )

@pytest.fixture
def ai_chat_payload(
    client, auth_headers, finance_payload
):
    response = client.put(
        "/finances/monthly",
        json=finance_payload,
        headers=auth_headers
    )

    assert response.status_code == 200

    return {
        "month": finance_payload["month"],
        "year": finance_payload["year"],
        "question": "How can I improve my savings?"
    }