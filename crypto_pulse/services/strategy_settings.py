"""Per-user strategy settings (Minimum Target Profit, order amount, fee).

These are the numbers the user actually cares about: the minimum net profit
percentage a triangular loop must clear before it is flagged (and executed by
the hummingbot strategy), the USD capital per loop, and the per-leg taker fee.

Persistence is RLS-scoped to the signed ``X-User-Token`` identity — the owner
column is bound by :func:`scoped_insert` / ``scoped_execute`` at write time, so
one user can never read or overwrite another user's targets.
"""

import logging
from typing import Dict, Optional

from crypto_pulse.db.database import get_db_connection
from crypto_pulse.db.rls import (
    RLSError,
    get_current_user,
    is_admin,
    scoped_execute,
    scoped_insert,
    scoped_select,
)

logger = logging.getLogger(__name__)

# Defaults mirror the hummingbot SmallBudgetTriangularArb config so an empty
# settings row is indistinguishable from "never customized".
DEFAULT_STRATEGY = "SmallBudgetTriangularArb"
DEFAULTS: Dict[str, float] = {
    "min_profitability_pct": 0.4,  # 0.4% after 3x taker fees
    "order_amount_usd": 30.0,      # capital per triangular loop
    "taker_fee_pct": 0.00075,      # per-leg taker fee fraction (0.075%)
}

VALID_KEYS = set(DEFAULTS)


def _current_user_id() -> str:
    user_id = get_current_user()
    if user_id is None and not is_admin():
        raise RLSError("Anonymous request cannot read or write user strategy settings")
    return str(user_id or "1")


def get_strategy_settings(strategy_name: str = DEFAULT_STRATEGY) -> Dict:
    """Return the current user's saved settings merged over defaults."""
    user_id = _current_user_id()
    conn = get_db_connection()
    try:
        row = scoped_select(
            conn,
            "user_strategy_settings",
            columns="*",
            where="strategy_name = ?",
            params=[strategy_name],
            limit=1,
        ).fetchone()
    finally:
        conn.close()

    settings = dict(DEFAULTS)
    if row is not None:
        for key in VALID_KEYS:
            value = row[key]
            if value is not None:
                settings[key] = float(value)
    return {
        "user_id": user_id,
        "strategy_name": strategy_name,
        **settings,
        "saved": row is not None,
    }


def save_strategy_settings(strategy_name: str, updates: Dict) -> Dict:
    """Upsert the current user's settings for a strategy (RLS-scoped).

    Unknown keys are rejected rather than silently dropped so a typo in the
    API contract surfaces immediately instead of being lost.
    """
    user_id = _current_user_id()

    unknown = set(updates) - VALID_KEYS
    if unknown:
        raise ValueError(f"Unknown strategy settings keys: {', '.join(sorted(unknown))}")

    merged = dict(DEFAULTS)
    for key, value in updates.items():
        merged[key] = float(value)
    for key, value in merged.items():
        if value < 0:
            raise ValueError(f"{key} must be non-negative")

    conn = get_db_connection()
    try:
        existing = scoped_select(
            conn,
            "user_strategy_settings",
            columns="id",
            where="strategy_name = ?",
            params=[strategy_name],
            limit=1,
        ).fetchone()

        if existing is None:
            scoped_insert(conn, "user_strategy_settings", {
                "strategy_name": strategy_name,
                "min_profitability_pct": merged["min_profitability_pct"],
                "order_amount_usd": merged["order_amount_usd"],
                "taker_fee_pct": merged["taker_fee_pct"],
            })
        else:
            scoped_execute(
                conn,
                "UPDATE user_strategy_settings SET "
                "min_profitability_pct = ?, order_amount_usd = ?, "
                "taker_fee_pct = ?, updated_at = CURRENT_TIMESTAMP "
                "WHERE strategy_name = ?",
                [merged["min_profitability_pct"], merged["order_amount_usd"],
                 merged["taker_fee_pct"], strategy_name],
            )
        conn.commit()
    finally:
        conn.close()

    return get_strategy_settings(strategy_name)
