# ==========================================================
# TradePulse - Configuration Safety Tests
#
# Purpose:
# Verify that valid configurations are accepted and unsafe
# trading configurations are rejected.
#
# Future:
# These tests will run automatically through GitHub Actions
# to prevent configuration safety regressions.
# ==========================================================

import pytest
from pydantic import ValidationError

from app.core.config import Settings


# Verify that the default configuration loads correctly.
def test_default_configuration():
    settings = Settings(_env_file=None)

    assert settings.app_name == "TradePulse"
    assert settings.trading_mode == "paper"
    assert settings.auto_trade_enabled is False
    assert settings.live_trading_enabled is False
    assert settings.risk_management_enabled is True
    assert settings.independent_validation_enabled is True
    assert settings.buy_signals_enabled is True
    assert settings.sell_signals_enabled is True


# Reject automatic order execution.
def test_automatic_trading_blocked():
    with pytest.raises(
        ValidationError,
        match="Automatic trading is prohibited",
    ):
        Settings(_env_file=None, auto_trade_enabled=True)


# Reject premature real-money trading activation.
def test_live_trading_blocked():
    with pytest.raises(
        ValidationError,
        match="Real-money trading mode is not approved",
    ):
        Settings(_env_file=None, live_trading_enabled=True)


# Prevent disabling mandatory risk management.
def test_risk_management_required():
    with pytest.raises(
        ValidationError,
        match="Risk management cannot be disabled",
    ):
        Settings(_env_file=None, risk_management_enabled=False)


# Prevent disabling independent signal validation.
def test_independent_validation_required():
    with pytest.raises(
        ValidationError,
        match="Independent signal validation is required",
    ):
        Settings(
            _env_file=None,
            independent_validation_enabled=False,
        )


# Reject disabling mandatory signal protections.
@pytest.mark.parametrize(
    "setting",
    [
        "block_stale_data",
        "block_conflicting_signals",
        "block_unverified_signals",
    ],
)
def test_signal_protections_required(setting):
    with pytest.raises(
        ValidationError,
        match="Mandatory signal protections cannot be disabled",
    ):
        Settings(_env_file=None, **{setting: False})


# Reject inconsistent risk limits.
def test_invalid_risk_limits():
    with pytest.raises(
        ValidationError,
        match="Risk per trade cannot exceed",
    ):
        Settings(
            _env_file=None,
            max_risk_per_trade_percent=3.0,
            max_daily_loss_percent=2.0,
        )


# Reject invalid numerical configuration values.
@pytest.mark.parametrize(
    "invalid_setting",
    [
        {"paper_account_balance": 0},
        {"max_risk_per_trade_percent": -1},
        {"market_poll_interval_seconds": 0},
        {"max_data_age_seconds": 0},
        {"prediction_horizon_seconds": 0},
        {"signal_expiry_seconds": 0},
        {"max_open_positions": 0},
        {"max_consecutive_losses": 0},
        {"app_port": 99999},
        {"supported_assets": []},
    ],
)
def test_invalid_configuration_values(invalid_setting):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **invalid_setting)


# Reject Telegram activation without a bot token.
def test_telegram_requires_token():
    with pytest.raises(
        ValidationError,
        match="Telegram bot token is required",
    ):
        Settings(
            _env_file=None,
            telegram_enabled=True,
            telegram_bot_token="",
            telegram_chat_id="123456",
        )


# Reject Telegram activation without a chat ID.
def test_telegram_requires_chat_id():
    with pytest.raises(
        ValidationError,
        match="Telegram chat ID is required",
    ):
        Settings(
            _env_file=None,
            telegram_enabled=True,
            telegram_bot_token="dummy-test-token",
            telegram_chat_id="",
        )


# Accept a complete Telegram configuration.
# Dummy credentials are used; no network request is made.
def test_valid_telegram_configuration():
    settings = Settings(
        _env_file=None,
        telegram_enabled=True,
        telegram_bot_token="dummy-test-token",
        telegram_chat_id="123456",
    )

    assert settings.telegram_enabled is True


# Verify that credentials are masked in settings output.
def test_credentials_are_masked():
    settings = Settings(
        _env_file=None,
        market_data_api_key="dummy-private-api-key",
        telegram_bot_token="dummy-private-bot-token",
    )

    assert "dummy-private-api-key" not in repr(settings)
    assert "dummy-private-bot-token" not in repr(settings)
