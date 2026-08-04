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

    # Default admin/system user
    cursor.execute("""
        INSERT OR IGNORE INTO users (id, username, otp_code)
        VALUES (1, 'default_user', 'CP-89412');
    """)

    conn.commit()
    conn.close()
    logger.info("SQLite database initialized cleanly with WAL mode.")


# Auto-initialize on import
init_db()
