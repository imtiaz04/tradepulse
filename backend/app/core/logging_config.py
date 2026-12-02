# ==========================================================
# TradePulse - Centralized Logging Infrastructure
#
# Purpose:
# Record application activity, market data events,
# trading signals, warnings and system errors.
#
# Safety:
# Mask configured credentials from log messages.
# Rotate log files to prevent unlimited disk consumption.
#
# Future:
# All trading, prediction, intelligence, risk management
# and Telegram modules will use centralized logging.
# ==========================================================

import logging
import time

from logging.handlers import RotatingFileHandler

from app.core.config import PROJECT_ROOT, get_settings


# Portable log directory.
LOG_DIR = PROJECT_ROOT / "logs"
LOG_FILE = LOG_DIR / "tradepulse.log"

# Limit disk consumption through automatic log rotation.
MAX_LOG_SIZE = 5 * 1024 * 1024
BACKUP_COUNT = 5


class SecretMaskingFilter(logging.Filter):
    """Mask configured credentials in formatted log messages."""

    def __init__(self):
        super().__init__()

        settings = get_settings()

        self.secrets = [
            settings.market_data_api_key.get_secret_value(),
            settings.telegram_bot_token.get_secret_value(),
            settings.telegram_chat_id.get_secret_value(),
        ]

        # Ignore empty credentials.
        self.secrets = sorted(
            [secret for secret in self.secrets if secret],
            key=len,
            reverse=True,
        )

    def filter(self, record):
        return True

    def redact(self, message):
        """Replace configured secret values."""

        for secret in self.secrets:
            message = message.replace(secret, "[REDACTED]")

        return message


class SafeUTCFormatter(logging.Formatter):
    """Format timestamps in UTC and redact configured secrets."""

    converter = time.gmtime

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.masker = SecretMaskingFilter()

    def format(self, record):
        message = super().format(record)
        return self.masker.redact(message)


def setup_logging():
    """Initialize TradePulse console and file logging."""

    settings = get_settings()

    # Create the log directory when required.
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("tradepulse")
    logger.setLevel(settings.log_level)

    # Prevent duplicate messages through the root logger.
    logger.propagate = False

    # Identify only handlers owned by TradePulse.
    # External frameworks such as pytest may attach their
    # own handlers, which must not prevent initialization.
    owned_handlers = [
        handler
        for handler in logger.handlers
        if getattr(handler, "_tradepulse_owned", False)
    ]

    # Avoid duplicate TradePulse handlers.
    if len(owned_handlers) == 2:
        return logger

    # Remove incomplete TradePulse handler configurations.
    for handler in owned_handlers:
        logger.removeHandler(handler)
        handler.close()

    formatter = SafeUTCFormatter(
        fmt=(
            "%(asctime)s UTC | %(levelname)s | "
            "%(name)s | %(message)s"
        ),
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Display application events in the terminal.
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    # Save application events to rotating log files.
    file_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=MAX_LOG_SIZE,
        backupCount=BACKUP_COUNT,
        encoding="utf-8",
    )

    file_handler.setFormatter(formatter)

    # Mark handlers as owned by TradePulse.
    console_handler._tradepulse_owned = True
    file_handler._tradepulse_owned = True

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    return logger


def get_logger(module_name):
    """Return a named logger for an application module."""

    setup_logging()

    return logging.getLogger(f"tradepulse.{module_name}")
