"""Central configuration.

Values come from environment variables (written by ``install.sh`` into ``.env``).
The operator never edits these by hand; everything a non-programmer might want to
change at runtime (language, optional API keys, password) lives in the database
``settings`` table and is edited in the dashboard.
"""

from __future__ import annotations

from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

Language = Literal["de", "en"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TULIPA_", env_file=None, extra="ignore")

    # --- Paths -------------------------------------------------------------
    data_dir: Path = Path("./data")
    frontend_dir: Path = Path("../frontend/dist")

    # --- Operator / web ------------------------------------------------------
    language: Language = "de"
    domain: str = ""  # empty = no domain, plain HTTP via server IP
    session_secret: str = Field(default="", repr=False)
    session_hours: int = 24 * 7
    login_max_failures: int = 5
    login_window_minutes: int = 15

    # --- Paper trading (virtual money only – there is NO live mode) ---------
    start_capital_eur: Decimal = Decimal("100")
    max_risk_per_trade_pct: Decimal = Decimal("0.25")
    max_position_pct: Decimal = Decimal("2")
    daily_loss_limit_pct: Decimal = Decimal("1")
    max_open_positions: int = 5
    min_reward_risk: Decimal = Decimal("2")
    reentry_cooldown_hours: int = 24
    test_phase_days: int = 30

    # --- Agent loop -----------------------------------------------------------
    agents_enabled: bool = True
    scout_interval_s: int = 90
    monitor_interval_s: int = 20
    watch_minutes: int = 120  # how long an accepted token stays on the watchlist
    max_watchlist_per_chain: int = 60
    fill_latency_s: float = 2.0  # simulated delay between decision and fill
    max_data_age_s: int = 120  # older market data counts as stale
    max_price_conflict_pct: Decimal = Decimal("15")
    fx_max_age_hours: int = 96  # ECB publishes on working days only

    # --- Data maintenance -------------------------------------------------
    log_retention_days: int = 90
    backup_keep: int = 7

    # --- Cost model assumptions (see docs/DECISIONS.md D4) ----------------
    solana_priority_fee_sol: Decimal = Decimal("0.0002")
    evm_swap_gas_units: int = 180_000
    evm_priority_gwei_eth: Decimal = Decimal("0.05")
    evm_priority_gwei_base: Decimal = Decimal("0.001")

    @property
    def db_path(self) -> Path:
        return self.data_dir / "tulipa.db"

    @property
    def backup_dir(self) -> Path:
        return self.data_dir / "backups"

    @property
    def report_dir(self) -> Path:
        return self.data_dir / "reports"

    @property
    def https(self) -> bool:
        return bool(self.domain.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
