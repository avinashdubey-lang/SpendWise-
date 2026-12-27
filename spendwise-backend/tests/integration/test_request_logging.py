import asyncio
import logging

from uuid import UUID

import httpx
import pytest

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.core.request_context import get_request_id
from app.core.error_handlers import (
    register_exception_handlers,
)
from app.middleware.request_logging import (
    RequestLoggingMiddleware,
)

from fastapi.middleware.cors import CORSMiddleware
from starlette.types import Scope, Receive, Send


@pytest.fixture
def instrumented_app():

    api = FastAPI()

    register_exception_handlers(api)

    @api.get("/test")
    async def test_endpoint(request: Request):
        return {
            "context_id": get_request_id(),
            "state_id": request.state.request_id,
        }

    @api.get("/items/{item_id}")
    async def get_item(item_id: int):
        return {"item_id": item_id}

    @api.get("/failure")
    async def failure():
        raise RuntimeError("SECRET_TEST_VALUE")

    @api.get("/concurrent")
    async def concurrent():

        before = get_request_id()

        await asyncio.sleep(0.05)

        after = get_request_id()

        return {
            "before": before,
            "after": after,
        }

    return RequestLoggingMiddleware(api)


@pytest.fixture
def captured_records():

    records = []

    class CaptureHandler(logging.Handler):

        def emit(self, record):
            records.append(record)

    from app.core.logging import RequestContextFilter

    handler = CaptureHandler()
    handler.addFilter(RequestContextFilter())

    logger = logging.getLogger(
        "app.middleware.request_logging"
    )

    original_handlers = logger.handlers.copy()
    original_propagate = logger.propagate
    original_level = logger.level
    original_disabled = logger.disabled

    logger.handlers = [handler]
    logger.propagate = False
    logger.disabled = False

    logger.setLevel(logging.INFO)

    try:
        yield records

    finally:
        logger.handlers = original_handlers
        logger.propagate = original_propagate
        logger.disabled = original_disabled

        logger.setLevel(original_level)

        handler.close()


def test_request_id_is_valid_uuid(
    instrumented_app
):
    with TestClient(instrumented_app) as client:
        response = client.get("/test")

    assert response.status_code == 200

    request_id = response.headers["X-Request-ID"]

    assert UUID(request_id).version == 4


def test_request_id_consistency(
    instrumented_app
):
    with TestClient(instrumented_app) as client:
        response = client.get("/test")

    request_id = response.headers["X-Request-ID"]
    body = response.json()

    assert body["context_id"] == request_id
    assert body["state_id"] == request_id


def test_unique_request_ids(
    instrumented_app
):
    with TestClient(instrumented_app) as client:

        ids = {
            client.get("/test").headers[
                "X-Request-ID"
            ]
            for _ in range(10)
        }

    assert len(ids) == 10


def test_request_completion_log(
    instrumented_app, captured_records
):
    with TestClient(instrumented_app) as client:
        response = client.get("/test")

    assert len(captured_records) == 1

    record = captured_records[0]

    assert record.event == "request_completed"
    assert record.status_code == 200
    assert record.method == "GET"
    assert record.path == "/test"
    assert record.duration_ms >= 0

    assert (
        record.request_id
        == response.headers["X-Request-ID"]
    )


def test_parameterized_route_template(
    instrumented_app, captured_records
):
    with TestClient(instrumented_app) as client:
        response = client.get("/items/12345")

    assert response.status_code == 200
    assert len(captured_records) == 1

    assert (
        captured_records[0].path
        == "/items/{item_id}"
    )


def test_not_found_request_logging(
    instrumented_app, captured_records
):
    with TestClient(instrumented_app) as client:
        response = client.get("/missing")

    assert response.status_code == 404
    assert "X-Request-ID" in response.headers

    record = captured_records[0]

    assert record.status_code == 404
    assert record.path == "[unmatched]"


def test_unexpected_error_request_logging(
    instrumented_app, captured_records
):
    with TestClient(
        instrumented_app,
        raise_server_exceptions=False,
    ) as client:

        response = client.get("/failure")

    assert response.status_code == 500
    assert "X-Request-ID" in response.headers
    assert "SECRET_TEST_VALUE" not in response.text

    assert len(captured_records) == 1

    record = captured_records[0]

    assert record.status_code == 500

    assert (
        record.request_id
        == response.headers["X-Request-ID"]
    )


def test_query_parameters_not_logged(
    instrumented_app, captured_records
):
    with TestClient(instrumented_app) as client:
        response = client.get(
            "/test?token=SECRET_TEST_VALUE"
        )

    assert response.status_code == 200

    record = captured_records[0]

    assert record.path == "/test"
    assert "SECRET_TEST_VALUE" not in str(
        record.__dict__
    )


def test_client_request_id_not_trusted(
    instrumented_app
):
    with TestClient(instrumented_app) as client:

        response = client.get(
            "/test",
            headers={
                "X-Request-ID": "untrusted-client-id"
            },
        )

    request_id = response.headers["X-Request-ID"]

    assert request_id != "untrusted-client-id"
    assert UUID(request_id).version == 4


def test_concurrent_request_context_isolation(
    instrumented_app
):
    async def run():

        transport = httpx.ASGITransport(
            app=instrumented_app
        )

        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:

            responses = await asyncio.gather(
                *[
                    client.get("/concurrent")
                    for _ in range(20)
                ]
            )

        ids = set()

        for response in responses:

            assert response.status_code == 200

            request_id = response.headers[
                "X-Request-ID"
            ]

            body = response.json()

            assert body["before"] == request_id
            assert body["after"] == request_id

            ids.add(request_id)

        assert len(ids) == 20
        assert get_request_id() is None

    asyncio.run(run())

def test_cors_exposes_request_id(client):

    from app.core.config import get_settings

    origin = get_settings().cors_origins[0]

    response = client.get(
        "/openapi.json",
        headers={"Origin": origin},
    )

    assert response.status_code == 200

    assert (
        response.headers["access-control-allow-origin"]
        == origin
    )

    exposed_headers = {
        header.strip().lower()
        for header in response.headers[
            "access-control-expose-headers"
        ].split(",")
    }

    assert "x-request-id" in exposed_headers
    assert "X-Request-ID" in response.headers

def test_cors_on_unexpected_error():

    api = FastAPI(debug=False)

    register_exception_handlers(api)

    @api.get("/failure")
    async def failure():
        raise RuntimeError("SECRET_TEST_VALUE")

    origin = "http://localhost:5173"

    cors_api = CORSMiddleware(
        api,
        allow_origins=[origin],
        expose_headers=["X-Request-ID"],
    )

    application = RequestLoggingMiddleware(
        cors_api
    )

    with TestClient(
        application,
        raise_server_exceptions=False,
    ) as client:

        response = client.get(
            "/failure",
            headers={"Origin": origin},
        )

    assert response.status_code == 500

    assert (
        response.headers["access-control-allow-origin"]
        == origin
    )

    assert "X-Request-ID" in response.headers

    assert "x-request-id" in response.headers[
        "access-control-expose-headers"
    ].lower()

    assert "SECRET_TEST_VALUE" not in response.text

def test_incomplete_response_logging(
    captured_records
):

    async def incomplete_app(
        scope: Scope,
        receive: Receive,
        send: Send,
    ):
        raise RuntimeError("Simulated failure")

    application = RequestLoggingMiddleware(
        incomplete_app
    )

    async def receive():
        return {"type": "http.disconnect"}

    async def send(message):
        pass

    async def run():

        scope = {
            "type": "http",
            "method": "GET",
            "path": "/failure",
            "headers": [],
        }

        with pytest.raises(RuntimeError):
            await application(
                scope,
                receive,
                send,
            )

        assert get_request_id() is None

    asyncio.run(run())

    assert len(captured_records) == 1

    record = captured_records[0]

    assert record.event == "request_incomplete"
    assert record.status_code is None
    assert record.levelno == logging.WARNING
    assert record.duration_ms >= 0

def test_cors_preflight_request(client):

    from app.core.config import get_settings

    origin = get_settings().cors_origins[0]

    response = client.options(
        "/ai/chat",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": (
                "authorization,content-type"
            ),
        },
    )

    assert response.status_code == 200

    assert (
        response.headers["access-control-allow-origin"]
        == origin
    )

    assert "X-Request-ID" in response.headers