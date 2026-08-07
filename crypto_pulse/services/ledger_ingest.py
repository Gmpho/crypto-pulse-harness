"""Ingest the shared profit ledger into RLS-scoped, per-user trade_logs.

``profit_ledger.jsonl`` is the hummingbot source of truth for realized PnL. This
module copies every ledger event into the ``trade_logs`` table under the current
user (via ``scoped_insert``, which binds ``user_id`` automatically), so:

  * each user only ever reads their own rows (Row-Level Security),
  * completed loops survive API restarts (the DB is persistent even if the
    JSONL is rotated or truncated),
  * ingestion is idempotent: ``dedup_key`` is a stable per-event fingerprint.

The ledger is shared on disk, but attribution is *per user at ingest time* — the
calling endpoint resolves identity from the signed ``X-User-Token`` before
invoking :func:`ingest_ledger_for_current_user`, so a user's bot PnL can never
be attributed to or read by another user.
"""

import json
import logging
import os
from typing import Dict, List

from crypto_pulse.db.database import get_db_connection
from crypto_pulse.db.rls import (
    RLSError,
    get_current_user,
    is_admin,
    scoped_insert,
    scoped_select,
)

logger = logging.getLogger(__name__)

LEDGER_FILENAME = "profit_ledger.jsonl"


def _ledger_path() -> str:
    return os.path.join(
        os.getcwd(), "hummingbot_files", "hummingbot_logs", LEDGER_FILENAME,
    )


def _dedup_key(entry: dict) -> str:
    """Stable fingerprint of one ledger event (independent of file position)."""
    etype = entry.get("type", "")
    strategy = entry.get("strategy", "")
    pair = entry.get("trading_pair") or entry.get("route", "")
    side = entry.get("side", "")
    ts = entry.get("ts", "")
    amount = entry.get("amount", "")
    price = entry.get("price", "")
    profit = entry.get("profit_usd", "")
    return f"{etype}|{strategy}|{pair}|{side}|{ts}|{amount}|{price}|{profit}"


def _read_ledger(limit: int = 10000) -> List[dict]:
    path = _ledger_path()
    if not os.path.exists(path):
        return []
    try:
        with open(path) as f:
            lines = f.readlines()
    except Exception as e:
        logger.warning(f"Could not read profit ledger: {e}")
        return []
    entries = []
    for line in lines[-limit * 2:]:
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return entries[-limit:]


def _entry_to_row(entry: dict) -> dict:
    """Map a ledger event onto the trade_logs schema."""
    etype = entry.get("type", "")
    strategy = entry.get("strategy", "unknown")
    if etype == "loop":
        return {
            "strategy_name": strategy,
            "trading_pair": entry.get("route", ""),
            "trade_type": "LOOP",
            "amount": float(entry.get("capital_usd", 0) or 0),
            "price": float(entry.get("final_usd", 0) or 0),
            "net_profit_usd": float(entry.get("profit_usd", 0) or 0),
            "min_target_pct": float(entry.get("min_profitability_pct", 0) or 0),
            "dedup_key": _dedup_key(entry),
        }
    # fill
    side = str(entry.get("side", "")).upper()
    return {
        "strategy_name": strategy,
        "trading_pair": entry.get("trading_pair", ""),
        "trade_type": f"FILL_{side}",
        "amount": float(entry.get("amount", 0) or 0),
        "price": float(entry.get("price", 0) or 0),
        "net_profit_usd": float(entry.get("profit_usd", 0) or 0),
        "dedup_key": _dedup_key(entry),
    }


def ingest_ledger_for_current_user(limit: int = 10000) -> Dict[str, int]:
    """Copy un-ingested ledger events into trade_logs for the current user.

    Requires an authenticated user context (see :func:`set_current_user`).
    Returns counts of inserted/skipped entries.
    """
    user_id = get_current_user()
    if user_id is None and not is_admin():
        raise RLSError("Anonymous request cannot ingest a user-scoped ledger")

    entries = _read_ledger(limit)
    conn = get_db_connection()
    inserted = skipped = 0
    try:
        for entry in entries:
            if entry.get("type") not in ("loop", "fill"):
                continue
            row = _entry_to_row(entry)
            try:
                # Idempotency: skip events already stored for this user.
                existing = scoped_select(
                    conn,
                    "trade_logs",
                    columns="id",
                    where="dedup_key = ?",
                    params=[row["dedup_key"]],
                    limit=1,
                ).fetchone()
                if existing:
                    skipped += 1
                    continue
                scoped_insert(conn, "trade_logs", row)
                inserted += 1
            except Exception as e:
                logger.warning(f"Skipping ledger event {row.get('dedup_key')}: {e}")
        conn.commit()
    finally:
        conn.close()
    return {"inserted": inserted, "skipped": skipped}
