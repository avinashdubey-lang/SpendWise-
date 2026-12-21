import pytest


@pytest.mark.integration
def test_register_user(client, user_payload):
    response = client.post(
        "/users/register",
        json=user_payload
    )

    assert response.status_code == 201

    data = response.json()

    assert isinstance(data["id"], int)
    assert data["name"] == user_payload["name"]
    assert data["email"] == user_payload["email"]

    assert "password" not in data
    assert "password_hash" not in data

@pytest.mark.integration
def test_duplicate_registration(client, registered_user):
    response = client.post(
        "/users/register",
        json={
            "name": registered_user["name"],
            "email": registered_user["email"],
            "password": registered_user["password"]
        }
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Email already registered"

@pytest.mark.integration
def test_invalid_registration_email(client, user_payload):
    user_payload["email"] = "invalid-email"

    response = client.post(
        "/users/register",
        json=user_payload
    )

    assert response.status_code == 422

@pytest.mark.integration
def test_login_success(client, registered_user):
    response = client.post(
        "/auth/login",
        json={
            "email": registered_user["email"],
            "password": registered_user["password"]
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["token_type"] == "bearer"
    assert isinstance(data["access_token"], str)
    assert len(data["access_token"]) > 0

@pytest.mark.integration
@pytest.mark.parametrize(
    "invalid_field, invalid_value",
    [
        ("password", "incorrect-password"),
        ("email", "nonexistent@example.com")
    ]
)
def test_login_invalid_credentials(
    client, registered_user, invalid_field, invalid_value
):
    credentials = {
        "email": registered_user["email"],
        "password": registered_user["password"]
    }

    credentials[invalid_field] = invalid_value

    response = client.post(
        "/auth/login",
        json=credentials
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"

@pytest.mark.integration
def test_get_current_user(client, auth_headers, registered_user):
    response = client.get(
        "/users/me",
        headers=auth_headers
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == registered_user["id"]
    assert data["email"] == registered_user["email"]

@pytest.mark.integration
def test_invalid_access_token(client):
    response = client.get(
        "/users/me",
        headers={
            "Authorization": "Bearer invalid-token"
        }
    )

    assert response.status_code == 401

@pytest.mark.integration
def test_missing_access_token(client):
    response = client.get("/users/me")

    assert response.status_code in (401, 403)