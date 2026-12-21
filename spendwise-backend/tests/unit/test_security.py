import pytest
import jwt

from datetime import datetime, timezone, timedelta


@pytest.fixture
def security_module():
    from app.auth import security
    return security


@pytest.mark.unit
def test_access_token_payload(security_module):
    token = security_module.create_access_token(42)

    payload = jwt.decode(
        token,
        security_module.SECRET_KEY,
        algorithms=[security_module.ALGORITHM]
    )

    assert payload["sub"] == "42"
    assert "exp" in payload


@pytest.mark.unit
def test_access_token_expiration(security_module):
    before = datetime.now(timezone.utc).timestamp()

    token = security_module.create_access_token(42)

    after = datetime.now(timezone.utc).timestamp()

    payload = jwt.decode(
        token,
        security_module.SECRET_KEY,
        algorithms=[security_module.ALGORITHM]
    )

    lifetime = (
        security_module.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )

    assert int(before + lifetime) <= payload["exp"]
    assert payload["exp"] <= int(after + lifetime)


@pytest.mark.unit
def test_expired_access_token(security_module):
    payload = {
        "sub": "42",
        "exp": datetime.now(timezone.utc) - timedelta(minutes=1)
    }

    token = jwt.encode(
        payload,
        security_module.SECRET_KEY,
        algorithm=security_module.ALGORITHM
    )

    with pytest.raises(jwt.ExpiredSignatureError):
        jwt.decode(
            token,
            security_module.SECRET_KEY,
            algorithms=[security_module.ALGORITHM]
        )


@pytest.mark.unit
def test_invalid_signing_key(security_module):
    token = security_module.create_access_token(42)

    wrong_key = security_module.SECRET_KEY + "-wrong"

    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(
            token,
            wrong_key,
            algorithms=[security_module.ALGORITHM]
        )


@pytest.mark.unit
def test_tampered_access_token(security_module):
    import base64
    import json

    token = security_module.create_access_token(42)

    header, payload, signature = token.split(".")

    modified_payload = {
        "sub": "999",
        "exp": int(
            datetime.now(timezone.utc).timestamp()
        ) + 3600
    }

    encoded_payload = base64.urlsafe_b64encode(
        json.dumps(modified_payload).encode()
    ).decode().rstrip("=")

    tampered_token = (
        f"{header}.{encoded_payload}.{signature}"
    )

    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(
            tampered_token,
            security_module.SECRET_KEY,
            algorithms=[security_module.ALGORITHM]
        )


@pytest.mark.unit
def test_password_hashing(security_module):
    password = "TestPassword123!"

    hashed = security_module.hash_password(password)

    assert hashed != password

    assert security_module.verify_password(
        password, hashed
    )


@pytest.mark.unit
def test_incorrect_password(security_module):
    hashed = security_module.hash_password(
        "TestPassword123!"
    )

    assert not security_module.verify_password(
        "WrongPassword", hashed
    )


@pytest.mark.unit
def test_password_hash_randomization(security_module):
    password = "TestPassword123!"

    first_hash = security_module.hash_password(password)
    second_hash = security_module.hash_password(password)

    assert first_hash != second_hash

    assert security_module.verify_password(
        password, first_hash
    )

    assert security_module.verify_password(
        password, second_hash
    )