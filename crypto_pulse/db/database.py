"""Production SQLite Database Module with WAL Mode Enabled."""

import os
import sqlite3
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

DB_PATH = os.environ.get("CRYPTO_PULSE_DB", os.path.join(os.getcwd(), "crypto_pulse.db"))


def get_db_connection() -> sqlite3.Connection:
    """Return a SQLite connection configured with WAL mode for high concurrency."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Provision core tables for multi-user Option A Telegram linking."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # Users Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            telegram_chat_id TEXT,
            telegram_username TEXT,
            otp_code TEXT UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # Trade Logs Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trade_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            strategy_name TEXT NOT NULL,
            trading_pair TEXT NOT NULL,
            trade_type TEXT NOT NULL,
            amount REAL NOT NULL,
            price REAL NOT NULL,
            net_profit_usd REAL DEFAULT 0.0,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        );
    """)

    # Migration: dedup_key lets the ledger ingest be idempotent (one row per
    # ledger event per user) without re-inserting after API restarts.
    _migrate_trade_logs_dedup_key(cursor)
    # Migration: min_target_pct records the user-set Minimum Target Profit that
    # a completed loop was executed against, so the UI can show target vs actual.
    _migrate_trade_logs_min_target_pct(cursor)

    # Per-user strategy settings (Minimum Target Profit, order amount, fee).
    # RLS-scoped: every row is owned by a user_id resolved from the signed
    # X-User-Token, so each user's targets are never visible to another user.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_strategy_settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            strategy_name TEXT NOT NULL,
            min_profitability_pct REAL DEFAULT 0.4,
            order_amount_usd REAL DEFAULT 30.0,
            taker_fee_pct REAL DEFAULT 0.00075,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (user_id, strategy_name),
            FOREIGN KEY (user_id) REFERENCES users (id)
        );
    """)

    # Default admin/system user
    cursor.execute("""
        INSERT OR IGNORE INTO users (id, username, otp_code)
        VALUES (1, 'default_user', 'CP-89412');
    """)

    conn.commit()
    conn.close()
    logger.info("SQLite database initialized cleanly with WAL mode.")


def _migrate_trade_logs_dedup_key(cursor: sqlite3.Cursor) -> None:
    """Add the ``dedup_key`` column + unique index if the table lacks it."""
    cols = {row["name"] for row in cursor.execute("PRAGMA table_info(trade_logs)").fetchall()}
    if "dedup_key" not in cols:
        cursor.execute("ALTER TABLE trade_logs ADD COLUMN dedup_key TEXT")
    cursor.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_trade_logs_user_dedup "
        "ON trade_logs (user_id, dedup_key) WHERE dedup_key IS NOT NULL"
    )


def _migrate_trade_logs_min_target_pct(cursor: sqlite3.Cursor) -> None:
    """Add the ``min_target_pct`` column (user-set Minimum Target Profit)."""
    cols = {row["name"] for row in cursor.execute("PRAGMA table_info(trade_logs)").fetchall()}
    if "min_target_pct" not in cols:
        cursor.execute("ALTER TABLE trade_logs ADD COLUMN min_target_pct REAL")


# Auto-initialize on import
init_db()
