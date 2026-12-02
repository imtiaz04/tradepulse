# ==========================================================
# TradePulse - Automated Logging Tests
#
# Purpose:
# Verify centralized logging, credential protection,
# log rotation and logging reliability.
#
# Safety:
# Use temporary log files and dummy credentials.
# Never modify production logs or expose actual secrets.
#
# Future:
# These tests will run automatically through GitHub Actions.
# ==========================================================

import logging
import time

from logging.handlers import RotatingFileHandler

import pytest

from app.core.config import Settings
from app.core import logging_config


# Isolate logging tests from actual application logs.
@pytest.fixture
def isolated_logging(tmp_path, monkeypatch):

    logger = logging.getLogger("tradepulse")

    # Preserve existing application logger configuration.
    original_handlers = logger.handlers[:]
    original_level = logger.level
    original_propagate = logger.propagate

    for handler in original_handlers:
        logger.removeHandler(handler)

    # Use dummy credentials for security testing.
    settings = Settings(
        _env_file=None,
        log_level="INFO",
        market_data_api_key="dummy-market-api-key",
        telegram_bot_token="dummy-telegram-token",
        telegram_chat_id="dummy-chat-id",
    )

    monkeypatch.setattr(
        logging_config,
        "get_settings",
        lambda: settings,
    )

    monkeypatch.setattr(
        logging_config,
        "LOG_DIR",
        tmp_path,
    )

    monkeypatch.setattr(
        logging_config,
        "LOG_FILE",
        tmp_path / "tradepulse-test.log",
    )

    yield tmp_path

    # Close test handlers and restore original configuration.
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()

    for handler in original_handlers:
        logger.addHandler(handler)

    logger.setLevel(original_level)
    logger.propagate = original_propagate


# Verify that the main logger initializes correctly.
def test_logger_initialization(isolated_logging):

    logger = logging_config.setup_logging()

    assert logger.name == "tradepulse"
    assert logger.level == logging.INFO
    owned_handlers = [
        handler
        for handler in logger.handlers
        if getattr(handler, "_tradepulse_owned", False)
    ]

    assert len(owned_handlers) == 2

    assert sum(
        isinstance(handler, RotatingFileHandler)
        for handler in owned_handlers
    ) == 1

    assert sum(
        isinstance(handler, logging.StreamHandler)
        and not isinstance(handler, logging.FileHandler)
        for handler in owned_handlers
    ) == 1


# Verify module-specific logger naming.
def test_module_logger_name(isolated_logging):

    logger = logging_config.get_logger("market_data")

    assert logger.name == "tradepulse.market_data"


# Verify that messages are saved to a log file.
def test_log_file_creation(isolated_logging):

    logger = logging_config.get_logger("test")

    logger.info("TradePulse logging test")

    log_file = isolated_logging / "tradepulse-test.log"

    assert log_file.exists()
    assert "TradePulse logging test" in log_file.read_text()


# Verify logging levels.
def test_logging_levels(isolated_logging):

    logger = logging_config.get_logger("test")

    logger.debug("Hidden debug message")
    logger.info("Visible information message")
    logger.warning("Visible warning message")
    logger.error("Visible error message")

    contents = (
        isolated_logging / "tradepulse-test.log"
    ).read_text()

    assert "Hidden debug message" not in contents
    assert "Visible information message" in contents
    assert "Visible warning message" in contents
    assert "Visible error message" in contents


# Verify that repeated initialization does not add handlers.
def test_duplicate_handlers_prevented(isolated_logging):

    first_logger = logging_config.setup_logging()
    second_logger = logging_config.setup_logging()

    assert first_logger is second_logger
    owned_handlers = [
        handler
        for handler in second_logger.handlers
        if getattr(handler, "_tradepulse_owned", False)
    ]

    assert len(owned_handlers) == 2


# Verify that timestamps use UTC.
def test_utc_timestamp(isolated_logging):

    formatter = logging_config.SafeUTCFormatter()

    assert formatter.converter is time.gmtime


# Verify that configured credentials are masked.
@pytest.mark.parametrize(
    "secret",
    [
        "dummy-market-api-key",
        "dummy-telegram-token",
        "dummy-chat-id",
    ],
)
def test_secret_masking(isolated_logging, secret):

    logger = logging_config.get_logger("security")

    logger.info("Credential test: %s", secret)

    contents = (
        isolated_logging / "tradepulse-test.log"
    ).read_text()

    assert secret not in contents
    assert "[REDACTED]" in contents


# Verify that console output also masks credentials.
def test_console_secret_masking(isolated_logging, capsys):

    logger = logging_config.get_logger("security")

    logger.info("Token: dummy-telegram-token")

    captured = capsys.readouterr()

    assert "dummy-telegram-token" not in captured.err
    assert "[REDACTED]" in captured.err


# Verify log rotation configuration.
def test_log_rotation_configuration(isolated_logging):

    logger = logging_config.setup_logging()

    file_handler = next(
        handler
        for handler in logger.handlers
        if isinstance(handler, RotatingFileHandler)
    )

    assert file_handler.maxBytes == 5 * 1024 * 1024
    assert file_handler.backupCount == 5


# Verify that log rotation actually creates a backup file.
def test_log_rotation_execution(
    isolated_logging,
    monkeypatch,
):

    # Use a small limit to test rotation efficiently.
    monkeypatch.setattr(
        logging_config,
        "MAX_LOG_SIZE",
        256,
    )

    logger = logging_config.get_logger("rotation")

    for index in range(20):
        logger.info(
            "Rotation test %s: %s",
            index,
            "X" * 100,
        )

    backup_file = (
        isolated_logging / "tradepulse-test.log.1"
    )

    assert backup_file.exists()


# Verify exception logging and credential masking.
def test_exception_logging(isolated_logging):

    logger = logging_config.get_logger("exception")

    try:
        raise ValueError("dummy-market-api-key")
    except ValueError:
        logger.exception("Simulated exception")

    contents = (
        isolated_logging / "tradepulse-test.log"
    ).read_text()

    assert "Simulated exception" in contents
    assert "Traceback" in contents
    assert "ValueError" in contents
    assert "dummy-market-api-key" not in contents
    assert "[REDACTED]" in contents
