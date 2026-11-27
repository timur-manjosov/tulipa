"""Goal module "1,000 € net per month" – sober arithmetic, no forecasts.

Shows which capital each monthly return would require, which return the current
capital would require (at 100 € that is +1,000 % per month), how costs and losses weigh,
and how far the *actual* paper results are from the goal. Below a minimum amount of data
it only says "not enough data".
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from core import clock
from core.money import ZERO
from trading.metrics import Metrics

TARGET_EUR = Decimal(1000)
MIN_TRADES = 30
MIN_DAYS = 7
RETURN_STEPS = [Decimal(x) for x in ("1", "2", "5", "10", "20", "50", "100")]


def capital_table(target: Decimal = TARGET_EUR) -> list[dict[str, str]]:
    return [
        {
            "monthly_return_pct": str(r),
            "capital_needed_eur": str((target / (r / 100)).quantize(Decimal(1))),
        }
        for r in RETURN_STEPS
    ]


def evaluate_goal(
    equity_eur: Decimal,
    start_capital_eur: Decimal,
    days_running: Decimal,
    m: Metrics,
    target: Decimal = TARGET_EUR,
) -> dict[str, Any]:
    required_pct = target / equity_eur * 100 if equity_eur > 0 else None
    enough = m.trades >= MIN_TRADES and days_running >= MIN_DAYS
    result: dict[str, Any] = {
        "target_eur": str(target),
        "equity_eur": str(equity_eur),
        "required_monthly_return_pct": str(required_pct) if required_pct is not None else None,
        "capital_table": capital_table(target),
        "enough_data": enough,
        "min_trades": MIN_TRADES,
        "min_days": MIN_DAYS,
        "trades": m.trades,
        "days_running": str(days_running),
        "net_profit_eur": str(m.net_pnl_eur),
        "costs_eur": str(m.fees_eur + m.slippage_eur),
        "gross_before_costs_eur": str(m.net_pnl_eur + m.fees_eur + m.slippage_eur),
        "losses_eur": str(m.gross_loss_eur),
        "monthly_net_eur": None,
        "actual_monthly_return_pct": None,
        "gap_eur": None,
        "factor_missing": None,
        "verdict": "insufficient_data",
    }
    if not enough or days_running <= 0:
        return result
    monthly_net = m.net_pnl_eur / days_running * 30
    actual_pct = monthly_net / start_capital_eur * 100
    result["monthly_net_eur"] = str(monthly_net)
    result["actual_monthly_return_pct"] = str(actual_pct)
    result["gap_eur"] = str(max(target - monthly_net, ZERO))
    if monthly_net <= 0:
        result["verdict"] = "negative"
    elif monthly_net >= target:
        result["verdict"] = "reached_on_paper"
    else:
        result["verdict"] = "far" if target / monthly_net > 10 else "below"
        result["factor_missing"] = str(target / monthly_net)
    return result


def days_since(iso_start: str) -> Decimal:
    delta = clock.now() - clock.parse_iso(iso_start)
    return Decimal(delta.total_seconds()) / 86400
