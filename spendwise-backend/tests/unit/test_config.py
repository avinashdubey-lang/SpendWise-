import pytest
from pydantic import ValidationError
from app.core.config import Settings, get_settings
import app.core.config as config_module

@pytest.fixture
def valid_config():
    return {
        "app_env": "development",
        "debug": False,
        "jwt_secret_key": "a" * 64,
        "access_token_expire_minutes": 30,
        "database_url": "postgresql://dummy:dummy@localhost/test",
        "gemini_api_key": "dummy-api-key",
        "gemini_model": "dummy-model",
        "cors_origins": ["http://localhost:5173"]
    }

@pytest.fixture
def clean_settings_cache():
    get_settings.cache_clear()

    yield

    get_settings.cache_clear()


@pytest.mark.unit
def test_missing_app_env(monkeypatch, clean_settings_cache):
    monkeypatch.delenv("APP_ENV", raising=False)

    with pytest.raises(ValueError) as exc:
        get_settings()

    assert "Invalid or missing APP_ENV" in str(exc.value)

@pytest.mark.unit
def test_valid_development_settings(valid_config):
    settings = Settings(_env_file=None, **valid_config)


    # Assert
    assert settings.app_env == "development"
    assert settings.debug is False
    assert settings.access_token_expire_minutes == 30

@pytest.mark.unit
@pytest.mark.parametrize(
    "field, value, expected_error",
    [
        ("jwt_secret_key", "weak-secret", "too_short"),
        ("app_env", "staging", "literal_error"),
        ("access_token_expire_minutes", -10, "greater_than"),
        ("access_token_expire_minutes", 0, "greater_than"),
        ("cors_origins", [], "too_short"),
    ]
)

def test_invalid_settings(valid_config, field, value, expected_error):
    # Arrange
    valid_config[field] = value

    # Act
    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None, **valid_config)

    # Assert
    error = exc.value.errors()[0]

    assert error["loc"] == (field,)
    assert error["type"] == expected_error

@pytest.mark.unit
def test_production_debug_rejected(valid_config):
    valid_config["app_env"] = "production"
    valid_config["debug"] = True

    # Act
    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None, **valid_config)

    # Assert
    assert "Debug mode cannot be enabled" in str(exc.value)

@pytest.mark.unit
def test_invalid_app_env(monkeypatch, clean_settings_cache):
    monkeypatch.setenv("APP_ENV", "staging")

    with pytest.raises(ValueError) as exc:
        get_settings()

    assert "Invalid or missing APP_ENV" in str(exc.value)


@pytest.mark.unit
def test_environment_precedence(valid_config, monkeypatch, tmp_path):
    env_file = tmp_path / ".env"

    env_file.write_text(
        "ACCESS_TOKEN_EXPIRE_MINUTES=30\n",
        encoding="utf-8"
    )

    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")

    del valid_config["access_token_expire_minutes"]

    settings = Settings(_env_file=env_file, **valid_config)

    assert settings.access_token_expire_minutes == 60


@pytest.mark.unit
def test_settings_caching(
    valid_config, monkeypatch, clean_settings_cache
):
    monkeypatch.setenv("APP_ENV", "development")

    monkeypatch.setattr(
        config_module,
        "Settings",
        lambda **kwargs: Settings(_env_file=None, **valid_config)
    )

    first = get_settings()
    second = get_settings()

    assert first is second
    assert get_settings.cache_info().hits == 1
    assert get_settings.cache_info().misses == 1

@pytest.mark.unit
def test_valid_testing_database(valid_config):
    valid_config["app_env"] = "testing"
    valid_config["database_url"] = (
        "postgresql://spendwise_test_user:dummy"
        "@127.0.0.1:5432/spendwise_test"
    )

    settings = Settings(_env_file=None, **valid_config)

    assert settings.app_env == "testing"

@pytest.mark.unit
@pytest.mark.parametrize(
    "database_url, expected_error",
    [
        (
            "sqlite:///test.db",
            "Testing environment requires PostgreSQL"
        ),
        (
            "postgresql://spendwise_test_user:dummy@remote.example.com:5432/spendwise_test",
            "Testing database must be hosted locally"
        ),
        (
            "postgresql://spendwise_test_user:dummy@127.0.0.1:5433/spendwise_test",
            "Testing database must use port 5432"
        ),
        (
            "postgresql://spendwise_test_user:dummy@127.0.0.1:5432/spendwise_test?sslmode=require",
            "Testing database URL must not contain query parameters"
        ),
        (
            "invalid-url",
            "Invalid testing database URL"
        ),
        (
            "postgresql://spendwise_test_user:dummy@127.0.0.1:5432/spendwise",
            "Testing database must use spendwise_test database"
        ),
        (
            "postgresql://postgres:dummy@127.0.0.1:5432/spendwise_test",
            "Testing database must use spendwise_test_user as a user"
        ),
    ]
)
def test_unsafe_testing_database_rejected(
    valid_config, database_url, expected_error
):
    valid_config["app_env"] = "testing"
    valid_config["database_url"] = database_url

    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None, **valid_config)

    assert expected_error in str(exc.value)
