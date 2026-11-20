
import logging

import pytest

from app.core.logging_config import (
    SUPPORTED_LOG_LEVELS,
    configure_logging,
)


def test_supported_log_levels():
    """All expected logging levels should be supported."""

    assert "DEBUG" in SUPPORTED_LOG_LEVELS
    assert "INFO" in SUPPORTED_LOG_LEVELS
    assert "WARNING" in SUPPORTED_LOG_LEVELS
    assert "ERROR" in SUPPORTED_LOG_LEVELS
    assert "CRITICAL" in SUPPORTED_LOG_LEVELS


def test_invalid_log_level_raises_error():
    """Invalid log levels should be rejected."""

    with pytest.raises(ValueError):
        configure_logging("INVALID")


def test_configure_logging_creates_handlers():
    """Centralized logging should configure root handlers."""

    configure_logging("INFO")

    root_logger = logging.getLogger()

    assert root_logger.level == logging.INFO
    assert len(root_logger.handlers) >= 2


def test_configure_logging_accepts_debug_level():
    """The logging level should be configurable."""

    configure_logging("DEBUG")

    root_logger = logging.getLogger()

    assert root_logger.level == logging.DEBUG
