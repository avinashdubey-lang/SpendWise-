import json
import logging

from datetime import datetime, timezone
from logging.config import dictConfig

from app.core.config import Settings
from app.core.request_context import get_request_id


ALLOWED_EXTRA_FIELDS = (
    "event",
    "request_id",
    "method",
    "path",
    "status_code",
    "duration_ms",
    "error_code",
    "error_type",
)

class RequestContextFilter(logging.Filter):

    def filter(self, record: logging.LogRecord) -> bool:

        request_id = get_request_id()

        if request_id is not None:
            record.request_id = request_id

        return True

class ServerExceptionFilter(logging.Filter):

    def filter(self, record: logging.LogRecord) -> bool:

        message = record.getMessage()

        has_traceback = (
            "Traceback (most recent call last):" in message
        )

        if record.exc_info or has_traceback:

            exception_type = (
                record.exc_info[0]
                if record.exc_info
                else None
            )

            record.error_type = (
                exception_type.__name__
                if exception_type is not None
                else "UnknownException"
            )

            record.msg = "ASGI server exception"
            record.args = ()
            record.exc_info = None
            record.exc_text = None
            record.stack_info = None

            record.event = "server_exception"

        return True

class JSONFormatter(logging.Formatter):

    def __init__(
        self,
        service: str,
        environment: str,
    ):
        super().__init__()

        self.service = service
        self.environment = environment

    def format(self, record: logging.LogRecord) -> str:

        log_data = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                tz=timezone.utc,
            ).isoformat(),

            "level": record.levelname,
            "service": self.service,
            "environment": self.environment,
            "logger": record.name,
            "message": record.getMessage(),
        }

        for field in ALLOWED_EXTRA_FIELDS:
            value = getattr(record, field, None)

            if value is not None:
                log_data[field] = value

        return json.dumps(
            log_data,
            ensure_ascii=True,
        )


def configure_logging(settings: Settings) -> None:

    config = {
        "version": 1,

        "disable_existing_loggers": False,

        "formatters": {
            "json": {
                "()": JSONFormatter,
                "service": "spendwise-backend",
                "environment": settings.app_env,
            },
        },

        "filters": {
            "request_context": {
                "()": RequestContextFilter,
            },

            "server_exception": {
                "()": ServerExceptionFilter,
            },
        },

        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "level": settings.log_level,
                "formatter": "json",
                "filters": ["request_context"],
                "stream": "ext://sys.stdout",
            },

            "server_console": {
                "class": "logging.StreamHandler",
                "level": "INFO",
                "formatter": "json",
                "filters": [
                    "request_context",
                    "server_exception",
                ],
                "stream": "ext://sys.stdout",
            },

            "discard": {
                "class": "logging.NullHandler",
            },
        },

        "loggers": {
            "app": {
                "level": settings.log_level,
                "handlers": ["console"],
                "propagate": False,
            },

            "uvicorn": {
                "level": "INFO",
                "handlers": ["server_console"],
                "propagate": False,
            },

            "uvicorn.error": {
                "level": "INFO",
                "handlers": ["server_console"],
                "propagate": False,
            },

            "uvicorn.access": {
                "level": "INFO",
                "handlers": ["discard"],
                "propagate": False,
            },
        },
    }

    dictConfig(config)