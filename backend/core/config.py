"""Central configuration.

Values come from environment variables (written by ``install.sh`` into ``.env``).
The operator never edits these by hand; everything a non-programmer might want to
change at runtime (language, optional API keys, password) lives in the database
``settings`` table and is edited in the dashboard. Since v1.2.0 the trading profile
(start capital, goal, risk rules, chains, test days) lives in the database too
(``core/profile.py``) and is copied onto this object at startup – the fields below are
only the seeds for the very first start.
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
    # v1.2.0: goal and chains are part of the profile (core/profile.py). These env values are
    # only seeds for the very first start; afterwards the profile in the database wins.
    goal_net_eur: Decimal = Decimal("1000")  # 0 = no goal
    goal_days: int = 30
    chains: str = "solana,ethereum,base"  # comma-separated, at least one

    # --- Agent loop -----------------------------------------------------------
    agents_enabled: bool = True
    # v1.1: independent loops. Discovery has no fixed interval any more – it spreads the
    # GeckoTerminal budget evenly over the chains (see agents/scout.py).
    filter_interval_s: int = Field(default=10, ge=5, le=300)  # pause between FILTER passes
    security_workers: int = Field(default=3, ge=1, le=5)  # parallel security checks
    watch_interval_s: int = Field(default=45, ge=15, le=600)  # watchlist market data
    # Open positions: every 5 s (v1.0.0: 20 s). Budget: docs/PERFORMANCE.md.
    monitor_interval_s: int = Field(default=5, ge=3, le=60)
    watch_minutes: int = 120  # how long an accepted token stays on the watchlist
    # 90 per chain keeps DexScreener at <= ~56 % of Tulipa's own 120/min (PERFORMANCE.md).
    max_watchlist_per_chain: int = Field(default=90, ge=10, le=100)
    fill_latency_s: float = 2.0  # simulated delay between decision and fill
    max_data_age_s: int = 120  # older market data counts as stale
    max_price_conflict_pct: Decimal = Decimal("15")
    fx_max_age_hours: int = 96  # ECB publishes on working days only

    # --- Data maintenance -------------------------------------------------
    log_retention_days: int = Field(default=90, ge=1, le=3650)
    backup_keep: int = Field(default=7, ge=1, le=365)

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
    def chain_list(self) -> list[str]:
        return [c.strip() for c in self.chains.split(",") if c.strip()]

    @property
    def https(self) -> bool:
        return bool(self.domain.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
