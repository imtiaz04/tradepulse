# ==========================================================
# TradePulse - Central Application Configuration
#
# Purpose:
# Load and validate environment variables for all modules.
#
# Safety:
# Reject unsafe trading configurations and invalid values.
# Protect sensitive credentials from accidental display.
#
# Future:
# All market data, strategies, intelligence, predictions,
# risk management and alert modules will use these settings.
# ==========================================================

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# Resolve the project directory dynamically.
# This avoids hardcoded laptop-specific paths.
PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Central validated configuration for TradePulse."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="forbid",
    )

    # ---------------- APPLICATION ----------------

    app_name: str = "TradePulse"
    app_version: str = "0.1.0"

    app_env: Literal[
        "development", "testing", "production"
    ] = "development"

    app_host: str = "127.0.0.1"
    app_port: int = Field(default=8095, ge=1024, le=65535)

    log_level: Literal[
        "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"
    ] = "INFO"

    # ---------------- DATABASE ----------------

    database_url: str = "sqlite:///./data/tradepulse.db"

    # ---------------- TRADING MODE ----------------

    trading_mode: Literal["paper", "research"] = "paper"

    auto_trade_enabled: bool = False
    live_trading_enabled: bool = False

    # ---------------- MARKET ASSETS ----------------

    supported_assets: list[str] = Field(
        default_factory=lambda: [
            "XAUUSD",
            "XAGUSD",
            "EURUSD",
            "GBPUSD",
            "USDJPY",
            "BTCUSD",
            "ETHUSD",
            "SPY",
            "QQQ",
        ],
        min_length=1,
    )

    # ---------------- MARKET DATA ----------------

    market_data_provider: str = "unconfigured"
    market_data_api_key: SecretStr = SecretStr("")

    market_poll_interval_seconds: int = Field(
        default=5, ge=1
    )

    max_data_age_seconds: int = Field(
        default=10, ge=1
    )

    # ---------------- TRADING SIGNALS ----------------

    buy_signals_enabled: bool = True
    sell_signals_enabled: bool = True
    hold_signals_enabled: bool = True
    exit_signals_enabled: bool = True
    no_trade_signals_enabled: bool = True

    signal_expiry_seconds: int = Field(
        default=30, ge=1
    )

    # ---------------- EARLY WARNING ----------------

    early_warning_enabled: bool = True

    # ---------------- PREDICTION ENGINE ----------------

    prediction_enabled: bool = False

    prediction_horizon_seconds: int = Field(
        default=20, ge=1
    )

    # ---------------- MARKET INTELLIGENCE ----------------

    news_analysis_enabled: bool = True
    economic_calendar_enabled: bool = True
    geopolitical_analysis_enabled: bool = True
    fundamental_analysis_enabled: bool = True
    sentiment_analysis_enabled: bool = True
    bull_bear_analysis_enabled: bool = True

    # ---------------- SIGNAL VALIDATION ----------------

    independent_validation_enabled: bool = True
    block_stale_data: bool = True
    block_conflicting_signals: bool = True
    block_unverified_signals: bool = True

    # ---------------- RISK MANAGEMENT ----------------

    risk_management_enabled: bool = True

    paper_account_balance: float = Field(
        default=10000, gt=0
    )

    max_risk_per_trade_percent: float = Field(
        default=0.5, gt=0, le=100
    )

    max_daily_loss_percent: float = Field(
        default=2.0, gt=0, le=100
    )

    max_consecutive_losses: int = Field(
        default=3, ge=1
    )

    max_open_positions: int = Field(
        default=2, ge=1
    )

    min_risk_reward_ratio: float = Field(
        default=2.0, ge=1
    )

    # ---------------- ECONOMIC NEWS PROTECTION ----------------

    high_impact_news_protection: bool = True

    news_blackout_before_minutes: int = Field(
        default=15, ge=0
    )

    news_blackout_after_minutes: int = Field(
        default=15, ge=0
    )

    # ---------------- TELEGRAM ALERTS ----------------

    telegram_enabled: bool = False
    telegram_bot_token: SecretStr = SecretStr("")
    telegram_chat_id: SecretStr = SecretStr("")

    # ---------------- ALERT MANAGEMENT ----------------

    duplicate_alert_protection: bool = True

    alert_cooldown_seconds: int = Field(
        default=60, ge=0
    )

    # ---------------- EMERGENCY PROTECTION ----------------

    emergency_stop_enabled: bool = False

    # ---------------- SAFETY VALIDATION ----------------

    @model_validator(mode="after")
    def validate_safety_settings(self):
        """Reject unsafe or inconsistent configurations."""

        # Automatic execution is prohibited at this stage.
        if self.auto_trade_enabled:
            raise ValueError(
                "Automatic trading is prohibited."
            )

        # Real-money signals require a future readiness review.
        if self.live_trading_enabled:
            raise ValueError(
                "Real-money trading mode is not approved yet."
            )

        # Mandatory capital protection.
        if not self.risk_management_enabled:
            raise ValueError(
                "Risk management cannot be disabled."
            )

        # Mandatory independent signal validation.
        if not self.independent_validation_enabled:
            raise ValueError(
                "Independent signal validation is required."
            )

        # Mandatory data and signal quality protections.
        if not all([
            self.block_stale_data,
            self.block_conflicting_signals,
            self.block_unverified_signals,
        ]):
            raise ValueError(
                "Mandatory signal protections cannot be disabled."
            )

        # Prevent inconsistent risk limits.
        if (
            self.max_risk_per_trade_percent
            > self.max_daily_loss_percent
        ):
            raise ValueError(
                "Risk per trade cannot exceed the daily loss limit."
            )

        # Telegram cannot be enabled without credentials.
        if self.telegram_enabled:
            if not self.telegram_bot_token.get_secret_value():
                raise ValueError(
                    "Telegram bot token is required."
                )

            if not self.telegram_chat_id.get_secret_value():
                raise ValueError(
                    "Telegram chat ID is required."
                )

        return self


# Cache validated settings to avoid repeatedly loading .env.
@lru_cache
def get_settings() -> Settings:
    """Return the validated application configuration."""

    return Settings()
