import json
import logging

from datetime import datetime

import pytest

from app.core.logging import (
    JSONFormatter,
    RequestContextFilter,
    ServerExceptionFilter,
)
from app.core.request_context import (
    request_id_var,
    get_request_id,
)


@pytest.fixture
def formatter():
    return JSONFormatter(
        service="spendwise-backend",
        environment="testing",
    )


@pytest.fixture
def record():
    return logging.LogRecord(
        name="app.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Test message",
        args=(),
        exc_info=None,
    )


def test_json_formatter_standard_fields(
    formatter, record
):
    result = json.loads(formatter.format(record))

    assert result["level"] == "INFO"
    assert result["service"] == "spendwise-backend"
    assert result["environment"] == "testing"
    assert result["logger"] == "app.test"
    assert result["message"] == "Test message"

    timestamp = datetime.fromisoformat(
        result["timestamp"]
    )

    assert timestamp.utcoffset().total_seconds() == 0


def test_json_formatter_allowed_extra_fields(
    formatter, record
):
    record.event = "request_completed"
    record.request_id = "request-123"
    record.method = "GET"
    record.path = "/expenses/"
    record.status_code = 200
    record.duration_ms = 12.5

    result = json.loads(formatter.format(record))

    assert result["event"] == "request_completed"
    assert result["request_id"] == "request-123"
    assert result["method"] == "GET"
    assert result["path"] == "/expenses/"
    assert result["status_code"] == 200
    assert result["duration_ms"] == 12.5


def test_json_formatter_excludes_sensitive_extras(
    formatter, record
):
    record.password = "secret-password"
    record.access_token = "secret-token"
    record.api_key = "secret-api-key"
    record.database_url = "secret-database-url"

    output = formatter.format(record)
    result = json.loads(output)

    assert "password" not in result
    assert "access_token" not in result
    assert "api_key" not in result
    assert "database_url" not in result

    assert "secret-password" not in output
    assert "secret-token" not in output
    assert "secret-api-key" not in output
    assert "secret-database-url" not in output


def test_json_formatter_preserves_zero(
    formatter, record
):
    record.duration_ms = 0

    result = json.loads(formatter.format(record))

    assert result["duration_ms"] == 0


def test_json_formatter_omits_none(
    formatter, record
):
    record.request_id = None
    record.status_code = None

    result = json.loads(formatter.format(record))

    assert "request_id" not in result
    assert "status_code" not in result


def test_json_formatter_parameterized_message(
    formatter, record
):
    record.msg = "Processed %s items"
    record.args = (5,)

    result = json.loads(formatter.format(record))

    assert result["message"] == "Processed 5 items"


def test_request_context_filter(record):
    context_filter = RequestContextFilter()

    token = request_id_var.set("request-123")

    try:
        assert context_filter.filter(record) is True
        assert record.request_id == "request-123"

    finally:
        request_id_var.reset(token)


def test_request_context_filter_without_context(
    record
):
    context_filter = RequestContextFilter()

    token = request_id_var.set(None)

    try:
        assert context_filter.filter(record) is True
        assert not hasattr(record, "request_id")

    finally:
        request_id_var.reset(token)


def test_request_context_restoration():
    original = get_request_id()

    outer_token = request_id_var.set("outer")

    try:
        inner_token = request_id_var.set("inner")

        try:
            assert get_request_id() == "inner"

        finally:
            request_id_var.reset(inner_token)

        assert get_request_id() == "outer"

    finally:
        request_id_var.reset(outer_token)

    assert get_request_id() == original


def test_server_exception_sanitization(
    formatter, record
):
    import sys

    try:
        raise RuntimeError("SECRET_TEST_VALUE")

    except RuntimeError:
        record.exc_info = sys.exc_info()

    record.msg = "Sensitive failure: %s"
    record.args = ("SECRET_TEST_VALUE",)
    record.exc_text = "Sensitive traceback"
    record.stack_info = "Sensitive stack"

    server_filter = ServerExceptionFilter()

    assert server_filter.filter(record) is True

    assert record.exc_info is None
    assert record.exc_text is None
    assert record.stack_info is None
    assert record.args == ()

    output = formatter.format(record)
    result = json.loads(output)

    assert result["event"] == "server_exception"
    assert result["error_type"] == "RuntimeError"
    assert result["message"] == "ASGI server exception"

    assert "SECRET_TEST_VALUE" not in output
    assert "Sensitive traceback" not in output


def test_server_filter_preserves_normal_logs(
    record
):
    server_filter = ServerExceptionFilter()

    assert server_filter.filter(record) is True
    assert record.getMessage() == "Test message"
    assert not hasattr(record, "error_type")

@pytest.mark.unit
def test_server_filter_sanitizes_formatted_traceback():

    import logging
    import json

    from app.core.logging import (
        ServerExceptionFilter,
        JSONFormatter,
    )

    record = logging.LogRecord(
        name="uvicorn.error",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg=(
            "Traceback (most recent call last):\n"
            "RuntimeError: sensitive-database-password"
        ),
        args=(),
        exc_info=None,
    )

    assert ServerExceptionFilter().filter(record)

    formatter = JSONFormatter(
        service="spendwise-backend",
        environment="testing",
    )

    output = formatter.format(record)
    data = json.loads(output)

    assert data["message"] == "ASGI server exception"
    assert data["event"] == "server_exception"
    assert data["error_type"] == "UnknownException"

    assert "sensitive-database-password" not in output
    assert "Traceback" not in output

@pytest.mark.unit
def test_server_filter_sanitizes_parameterized_traceback():

    import logging

    from app.core.logging import ServerExceptionFilter

    record = logging.LogRecord(
        name="uvicorn.error",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="%s",
        args=(
            "Traceback (most recent call last):\n"
            "RuntimeError: sensitive-value",
        ),
        exc_info=None,
    )

    assert ServerExceptionFilter().filter(record)

    assert record.getMessage() == "ASGI server exception"
    assert record.args == ()
    assert record.event == "server_exception"

@pytest.mark.unit
def test_server_filter_preserves_normal_message():

    import logging

    from app.core.logging import ServerExceptionFilter

    record = logging.LogRecord(
        name="uvicorn.error",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Application shutdown complete.",
        args=(),
        exc_info=None,
    )

    assert ServerExceptionFilter().filter(record)

    assert (
        record.getMessage()
        == "Application shutdown complete."
    )

    assert not hasattr(record, "error_type")
    assert not hasattr(record, "event")