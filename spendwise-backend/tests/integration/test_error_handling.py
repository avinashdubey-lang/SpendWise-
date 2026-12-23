from app.core.exceptions import ApplicationError
from app.core.error_handlers import register_exception_handlers

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient


def test_unknown_route_error_contract(client):
    response = client.get("/nonexistent-endpoint")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Not Found",
        "code": "HTTP_404",
    }


def test_duplicate_email_error_contract(client, user_payload):
    first = client.post("/users/register", json=user_payload)
    assert first.status_code == 201

    second = client.post("/users/register", json=user_payload)

    assert second.status_code == 409
    assert second.json() == {
        "detail": "Email already registered",
        "code": "EMAIL_ALREADY_REGISTERED",
    }


def test_validation_error_redacts_input(client):
    sensitive_input = "private-invalid-email-value"

    response = client.post(
        "/users/register",
        json={
            "name": "Test User",
            "email": sensitive_input,
            "password": "TestPassword123!",
        },
    )

    assert response.status_code == 422

    body = response.json()

    assert body["code"] == "VALIDATION_ERROR"
    assert isinstance(body["detail"], list)
    assert sensitive_input not in response.text

    for error in body["detail"]:
        assert set(error) == {"loc", "msg", "type"}


def test_invalid_token_error_contract(client):
    response = client.get(
        "/users/me",
        headers={
            "Authorization": "Bearer invalid-token",
        },
    )

    assert response.status_code == 401
    assert response.json()["code"] == "INVALID_ACCESS_TOKEN"
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_http_exception_preserves_headers():
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/protected")
    def protected():
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    with TestClient(app) as client:
        response = client.get("/protected")

    assert response.status_code == 401
    assert response.json()["code"] == "HTTP_401"
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_unexpected_error_does_not_leak_details():
    app = FastAPI(debug=False)
    register_exception_handlers(app)

    @app.get("/failure")
    def failure():
        raise RuntimeError("Sensitive internal information")

    with TestClient(
        app,
        raise_server_exceptions=False,
    ) as client:
        response = client.get("/failure")

    assert response.status_code == 500
    assert response.json() == {
        "detail": "An unexpected error occurred.",
        "code": "INTERNAL_SERVER_ERROR",
    }

    assert "Sensitive internal information" not in response.text


def test_unmapped_application_error():
    app = FastAPI(debug=False)
    register_exception_handlers(app)

    @app.get("/failure")
    def failure():
        raise ApplicationError("Internal application details")

    with TestClient(app) as client:
        response = client.get("/failure")

    assert response.status_code == 500
    assert response.json() == {
        "detail": "An unexpected error occurred.",
        "code": "INTERNAL_SERVER_ERROR",
    }