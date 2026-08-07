"""Tests for profit-ledger ingestion into RLS-scoped trade_logs.

Proves the bot PnL accounting model:
  * ledger events are ingested per user (scoped by X-User-Token identity),
  * ingestion is idempotent across API restarts (dedup_key),
  * a user's bot PnL is never visible to another user (RLS),
  * history-summary surfaces realized_pnl / estimated_equity per user.
"""

import json
import os
import time

import pytest
from fastapi.testclient import TestClient

from crypto_pulse.api.server import app
from crypto_pulse.config.settings import settings
from crypto_pulse.db.database import get_db_connection
from crypto_pulse.db.rls import (
    get_current_user,
    issue_user_token,
    scoped_select,
    set_current_user,
)

client = TestClient(app)
AUTH = {"X-API-Key": settings.api_secret_key} if settings.api_secret_key else {"X-API-Key": "test"}


@pytest.fixture(autouse=True)
def _clean_trade_logs():
    """Isolate each test: the session-scoped test DB is shared, so wipe
    trade_logs before every ingest/history test to avoid cross-test bleed."""
    yield
    conn = get_db_connection()
    try:
        conn.execute("DELETE FROM trade_logs")
        conn.commit()
    finally:
        conn.close()


def _write_ledger(directory, entries):
    path = os.path.join(str(directory), "profit_ledger.jsonl")
    with open(path, "w") as f:
        for e in entries:
            f.write(json.dumps(e) + "\n")
    return path


@pytest.fixture
def ledger_path(tmp_path, monkeypatch):
    """Point the ingest service at a throwaway ledger file in a temp dir."""
    from crypto_pulse import services
    from crypto_pulse.services import ledger_ingest

    path = tmp_path / "profit_ledger.jsonl"
    monkeypatch.setattr(ledger_ingest, "_ledger_path", lambda: str(path))
    return str(path)


def _fresh_ledger_entries():
    ts = time.time()
    return [
        {
            "type": "loop", "strategy": "SmallBudgetTriangularArb",
            "route": "LTCUSDT->LTCBTC->BTCUSDT",
            "capital_usd": 30.0, "final_usd": 30.12, "profit_usd": 0.12,
            "profit_pct": 0.4, "ts": ts,
        },
        {
            "type": "loop", "strategy": "SmallBudgetTriangularArb",
            "route": "SOLUSDT->SOLBTC->BTCUSDT",
            "capital_usd": 30.0, "final_usd": 30.06, "profit_usd": 0.06,
            "profit_pct": 0.2, "ts": ts + 1,
        },
        {
            "type": "fill", "strategy": "SmallBudgetTriangularArb",
            "trading_pair": "LTCBTC", "side": "sell", "amount": 0.4,
            "price": 0.00082, "profit_usd": 0.04, "ts": ts + 2,
        },
    ]


# ── Ingest ──────────────────────────────────────────────────────────────────

def test_ingest_writes_loop_and_fill_rows_for_current_user(ledger_path):
    path = _write_ledger(os.path.dirname(ledger_path), _fresh_ledger_entries())
    assert os.path.exists(path)

    from crypto_pulse.services.ledger_ingest import ingest_ledger_for_current_user

    set_current_user("ingest-user", "user")
    counts = ingest_ledger_for_current_user()
    assert counts["inserted"] == 3
    assert counts["skipped"] == 0

    conn = get_db_connection()
    try:
        rows = scoped_select(conn, "trade_logs", order_by="id").fetchall()
    finally:
        conn.close()
    assert len(rows) == 3
    types = {r["trade_type"] for r in rows}
    assert "LOOP" in types
    assert "FILL_SELL" in types
    assert all(str(r["user_id"]) == "ingest-user" for r in rows)


def test_ingest_is_idempotent_across_restarts(ledger_path):
    _write_ledger(os.path.dirname(ledger_path), _fresh_ledger_entries())

    from crypto_pulse.services.ledger_ingest import ingest_ledger_for_current_user

    set_current_user("7", "user")
    first = ingest_ledger_for_current_user()
    # Simulate an API restart: same user re-ingests the same ledger file.
    second = ingest_ledger_for_current_user()

    assert first["inserted"] == 3
    assert second["inserted"] == 0
    assert second["skipped"] == 3

    conn = get_db_connection()
    try:
        rows = scoped_select(conn, "trade_logs").fetchall()
    finally:
        conn.close()
    assert len(rows) == 3  # never duplicated


def test_ingest_rejects_anonymous(ledger_path):
    _write_ledger(os.path.dirname(ledger_path), _fresh_ledger_entries())

    from crypto_pulse.db.rls import RLSError
    from crypto_pulse.services.ledger_ingest import ingest_ledger_for_current_user

    set_current_user(None)
    with pytest.raises(RLSError):
        ingest_ledger_for_current_user()


def test_ingest_is_user_scoped_and_isolated(ledger_path):
    """Two users ingesting the same shared ledger each get their own rows."""
    _write_ledger(os.path.dirname(ledger_path), _fresh_ledger_entries())

    from crypto_pulse.services.ledger_ingest import ingest_ledger_for_current_user

    set_current_user("alice", "user")
    ingest_ledger_for_current_user()
    set_current_user("bob", "user")
    ingest_ledger_for_current_user()

    # Alice only sees her rows.
    set_current_user("alice", "user")
    conn = get_db_connection()
    try:
        alice_rows = scoped_select(conn, "trade_logs").fetchall()
    finally:
        conn.close()
    assert len(alice_rows) == 3
    assert all(r["user_id"] == "alice" for r in alice_rows)

    # Bob only sees his rows — Alice's PnL is never leaked.
    set_current_user("bob", "user")
    conn = get_db_connection()
    try:
        bob_rows = scoped_select(conn, "trade_logs").fetchall()
    finally:
        conn.close()
    assert len(bob_rows) == 3
    assert all(r["user_id"] == "bob" for r in bob_rows)


# ── history-summary (per-user) ──────────────────────────────────────────────

def test_history_summary_is_per_user_via_token(ledger_path, monkeypatch):
    """history-summary returns only the calling user's bot PnL."""
    _write_ledger(os.path.dirname(ledger_path), _fresh_ledger_entries())

    from crypto_pulse.db.database import init_db
    init_db()  # ensure dedup_key migration present in test DB

    token_a = issue_user_token("alice", "user")
    res_a = client.get(
        "/api/v1/market/arbitrage/history-summary",
        headers={**AUTH, "X-User-Token": token_a},
    )
    assert res_a.status_code == 200
    data_a = res_a.json()
    assert data_a["user_id"] == "alice"
    assert data_a["source"] in ("trade_logs", "log")
    assert data_a["total_executed_loops"] == 2
    # 0.12 + 0.06 (loops) + 0.04 (fill) = 0.22
    assert data_a["realized_pnl_usd"] == pytest.approx(0.22, abs=1e-4)
    assert data_a["estimated_equity_usd"] == pytest.approx(0.22, abs=1e-4)

    token_b = issue_user_token("bob", "user")
    res_b = client.get(
        "/api/v1/market/arbitrage/history-summary",
        headers={**AUTH, "X-User-Token": token_b},
    )
    assert res_b.status_code == 200
    data_b = res_b.json()
    assert data_b["user_id"] == "bob"
    assert data_b["realized_pnl_usd"] == pytest.approx(0.22, abs=1e-4)


def test_history_summary_starting_capital_reconciliation(ledger_path, monkeypatch):
    """starting_capital_usd + realized_pnl_usd = estimated_equity_usd."""
    _write_ledger(os.path.dirname(ledger_path), _fresh_ledger_entries())

    token = issue_user_token("carol", "user")
    res = client.get(
        "/api/v1/market/arbitrage/history-summary?starting_capital_usd=30.0",
        headers={**AUTH, "X-User-Token": token},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["starting_capital_usd"] == pytest.approx(30.0, abs=1e-4)
    assert data["estimated_equity_usd"] == pytest.approx(
        30.0 + data["realized_pnl_usd"], abs=1e-4
    )
