
import contextvars
import logging


# Holds the correlation ID for the current request.
request_id_context = contextvars.ContextVar(
    "request_id",
    default="-",
)


class RequestIdLogFilter(logging.Filter):
    """Attach the current request ID to every log record."""

    def filter(self, record):
        record.request_id = request_id_context.get()
        return True
