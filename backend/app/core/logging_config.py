
import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.core.request_context import RequestIdLogFilter


SUPPORTED_LOG_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}

LOG_FORMAT = (
    "%(asctime)s | %(levelname)s | "
    "%(name)s | request_id=%(request_id)s | %(message)s"
)

DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def configure_logging(log_level="INFO"):
    """Configure centralized application logging."""

    level_name = str(log_level or "INFO").strip().upper()

    if level_name not in SUPPORTED_LOG_LEVELS:
        raise ValueError(
            f"Invalid LOG_LEVEL={level_name!r}. "
            f"Choose one of: "
            f"{', '.join(SUPPORTED_LOG_LEVELS)}."
        )

    log_level_value = SUPPORTED_LOG_LEVELS[level_name]

    root_logger = logging.getLogger()

    # Avoid adding duplicate handlers on repeated configuration.
    if getattr(root_logger, "_mirai_logging_configured", False):
        root_logger.setLevel(log_level_value)
        return

    formatter = logging.Formatter(
        fmt=LOG_FORMAT,
        datefmt=DATE_FORMAT,
    )

    request_id_filter = RequestIdLogFilter()

    # Console handler.
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level_value)
    console_handler.setFormatter(formatter)
    console_handler.addFilter(request_id_filter)

    # Create log directory.
    log_directory = Path(__file__).resolve().parents[2] / "logs"
    log_directory.mkdir(parents=True, exist_ok=True)

    # Rotating file handler.
    log_file = log_directory / "miraidesk.log"

    file_handler = RotatingFileHandler(
        filename=log_file,
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )

    file_handler.setLevel(log_level_value)
    file_handler.setFormatter(formatter)
    file_handler.addFilter(request_id_filter)

    # Replace existing root handlers with our handlers.
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
        handler.close()

    root_logger.setLevel(log_level_value)
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    # Keep routine SQLAlchemy query logs suppressed.
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.WARNING
    )
    logging.getLogger("sqlalchemy.pool").setLevel(
        logging.WARNING
    )

    root_logger._mirai_logging_configured = True

    root_logger.info("Centralized logging initialized")
