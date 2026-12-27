import logging

from time import perf_counter
from uuid import uuid4

from starlette.types import (
    ASGIApp,
    Scope,
    Receive,
    Send,
    Message,
)

from app.core.request_context import request_id_var


logger = logging.getLogger(__name__)


class RequestLoggingMiddleware:

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid4())
        token = request_id_var.set(request_id)

        start_time = perf_counter()

        status_code = None
        response_completed = False
        response_duration_ms = None

        scope.setdefault("state", {})[
            "request_id"
        ] = request_id

        async def send_wrapper(message: Message) -> None:

            nonlocal status_code
            nonlocal response_completed
            nonlocal response_duration_ms

            if message["type"] == "http.response.start":

                headers = [
                    (key, value)
                    for key, value in message.get("headers", [])
                    if key.lower() != b"x-request-id"
                ]

                headers.append(
                    (
                        b"x-request-id",
                        request_id.encode("ascii"),
                    )
                )

                message = {
                    **message,
                    "headers": headers,
                }

                await send(message)

                status_code = message["status"]
                return

            await send(message)

            if (
                message["type"] == "http.response.body"
                and not message.get("more_body", False)
            ):
                response_completed = True

                response_duration_ms = (
                    perf_counter() - start_time
                ) * 1000

        try:
            await self.app(
                scope,
                receive,
                send_wrapper,
            )

        finally:
            try:
                duration_ms = (
                    response_duration_ms
                    if response_duration_ms is not None
                    else (perf_counter() - start_time) * 1000
                )

                route = scope.get("route")

                route_path = getattr(
                    route,
                    "path",
                    "[unmatched]",
                )

                event = (
                    "request_completed"
                    if response_completed
                    else "request_incomplete"
                )

                logger.log(
                    logging.INFO
                    if response_completed
                    else logging.WARNING,
                    "HTTP request finished",
                    extra={
                        "event": event,
                        "method": scope["method"],
                        "path": route_path,
                        "status_code": status_code,
                        "duration_ms": round(
                            duration_ms, 2
                        ),
                    },
                )

            finally:
                request_id_var.reset(token)