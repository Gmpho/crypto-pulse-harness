"""Tests for per-user strategy settings (Minimum Target Profit) persistence.

Proves the "save the user's Minimum Target Profit" flow end-to-end:
  * settings are persisted per user via RLS-scoped rows,
  * one user's target is never visible to another user,
  * anonymous requests are rejected,
  * unknown keys are rejected instead of silently dropped,
  * the strategy-switch endpoint writes the saved target into the hummingbot
    config file so the bot actually enforces it,
  * history-summary reports target-vs-actual per completed loop.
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
    issue_user_token,
    scoped_select,
    set_current_user,
)

client = TestClient(app)
AUTH = {"X-API-Key": settings.api_secret_key} if settings.api_secret_key else {"X-API-Key": "test"}


@pytest.fixture(autouse=True)
def _clean_user_scoped_rows():
    """Isolate each test against the session-scoped shared test DB."""
    yield
    conn = get_db_connection()
    try:
        conn.execute("DELETE FROM user_strategy_settings")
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
    from crypto_pulse.services import ledger_ingest
    path = tmp_path / "profit_ledger.jsonl"
    monkeypatch.setattr(ledger_ingest, "_ledger_path", lambda: str(path))
    return str(path)


# ── settings service (RLS) ──────────────────────────────────────────────────

def test_save_and_get_settings_per_user():
    from crypto_pulse.services.strategy_settings import (
        get_strategy_settings,
        save_strategy_settings,
    )

    set_current_user("alice", "user")
    saved = save_strategy_settings("SmallBudgetTriangularArb", {
        "min_profitability_pct": 0.8,
        "order_amount_usd": 50.0,
        "taker_fee_pct": 0.001,
    })
    assert saved["saved"] is True
    assert saved["min_profitability_pct"] == pytest.approx(0.8)
    assert saved["order_amount_usd"] == pytest.approx(50.0)
    assert saved["taker_fee_pct"] == pytest.approx(0.001)

    got = get_strategy_settings("SmallBudgetTriangularArb")
    assert got["min_profitability_pct"] == pytest.approx(0.8)
    assert got["saved"] is True


def test_settings_are_isolated_between_users():
    from crypto_pulse.services.strategy_settings import (
        get_strategy_settings,
        save_strategy_settings,
    )

    set_current_user("alice", "user")
    save_strategy_settings("SmallBudgetTriangularArb", {"min_profitability_pct": 0.9})
    set_current_user("bob", "user")
    bob = get_strategy_settings("SmallBudgetTriangularArb")
    assert bob["min_profitability_pct"] == pytest.approx(0.4)  # default, not alice's
    assert bob["saved"] is False
    set_current_user("alice", "user")
    assert get_strategy_settings("SmallBudgetTriangularArb")["min_profitability_pct"] == pytest.approx(0.9)


def test_settings_reject_anonymous():
    from crypto_pulse.db.rls import RLSError
    from crypto_pulse.services.strategy_settings import (
        get_strategy_settings,
        save_strategy_settings,
    )

    set_current_user(None)
    with pytest.raises(RLSError):
        get_strategy_settings()
    with pytest.raises(RLSError):
        save_strategy_settings("SmallBudgetTriangularArb", {"min_profitability_pct": 0.5})


def test_settings_reject_unknown_key():
    from crypto_pulse.services.strategy_settings import save_strategy_settings

    set_current_user("alice", "user")
    with pytest.raises(ValueError):
        save_strategy_settings("SmallBudgetTriangularArb", {"nonsense": 1})


def test_settings_reject_negative():
    from crypto_pulse.services.strategy_settings import save_strategy_settings

    set_current_user("alice", "user")
    with pytest.raises(ValueError):
        save_strategy_settings("SmallBudgetTriangularArb", {"min_profitability_pct": -0.1})


# ── API endpoints ────────────────────────────────────────────────────────────

def test_get_settings_via_api_with_token():
    token = issue_user_token("alice", "user")
    res = client.get(
        "/api/v1/market/arbitrage/settings?strategy_name=SmallBudgetTriangularArb",
        headers={**AUTH, "X-User-Token": token},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["user_id"] == "alice"
    assert data["min_profitability_pct"] == pytest.approx(0.4)
    assert data["saved"] is False


def test_put_settings_via_api_then_get():
    token = issue_user_token("alice", "user")
    res = client.put(
        "/api/v1/market/arbitrage/settings?strategy_name=SmallBudgetTriangularArb",
        json={"min_profitability_pct": 0.75, "order_amount_usd": 45.0},
        headers={**AUTH, "X-User-Token": token},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "SUCCESS"
    assert res.json()["settings"]["min_profitability_pct"] == pytest.approx(0.75)

    # Bob does not see Alice's saved target.
    token_b = issue_user_token("bob", "user")
    res_b = client.get(
        "/api/v1/market/arbitrage/settings?strategy_name=SmallBudgetTriangularArb",
        headers={**AUTH, "X-User-Token": token_b},
    )
    assert res_b.json()["min_profitability_pct"] == pytest.approx(0.4)


# ── strategy-switch writes the saved settings into the config ───────────────

def test_switch_strategy_writes_saved_settings_to_config(monkeypatch, tmp_path):
    """Switching to SmallBudgetTriangularArb must write min_profitability and
    order_amount_usd into the hummingbot config file (as fractions / USD)."""
    from crypto_pulse.api.routes import market as market_module

    token = issue_user_token("alice", "user")

    # Redirect config writes into a temp dir (the real hummingbot dirs are
    # owned by the docker user and not writable from the test process).
    monkeypatch.setattr(market_module, "SCRIPTS_DIR", str(tmp_path / "scripts"))
    monkeypatch.setattr(market_module, "SCRIPT_CONF_DIR", str(tmp_path / "conf"))
    import os as _os
    _os.makedirs(str(tmp_path / "scripts"), exist_ok=True)
    _os.makedirs(str(tmp_path / "conf"), exist_ok=True)

    # Persist a target first.
    res = client.put(
        "/api/v1/market/arbitrage/settings?strategy_name=SmallBudgetTriangularArb",
        json={"min_profitability_pct": 0.9, "order_amount_usd": 60.0},
        headers={**AUTH, "X-User-Token": token},
    )
    assert res.status_code == 200

    # Fake the MQTT round-trip so the test never touches a live broker.
    mqtt_state = {"running": True}

    async def _fake_send_command(command, **kwargs):
        if command == "stop":
            mqtt_state["running"] = False
            return {"ok": True, "status": 200, "msg": "stopped"}
        if command == "start":
            mqtt_state["running"] = True
            return {"ok": True, "status": 200, "msg": "started"}
        if command == "status":
            if not mqtt_state["running"]:
                return {"ok": False, "status": 400,
                        "msg": "No strategy is currently running!"}
            stem = kwargs.get("strategy_name") or "SmallBudgetTriangularArb"
            return {"ok": True, "status": 200,
                    "msg": f"[strategy={stem}] running"}
        return {"ok": True, "status": 200, "msg": "ok"}

    monkeypatch.setattr(
        market_module, "get_mqtt_client",
        lambda: type("FakeMQTT", (), {"send_command": staticmethod(_fake_send_command)})(),
    )

    cfg_path = os.path.join(str(tmp_path / "conf"), "smallbudgettriangulararb.yml")

    import yaml
    res = client.post(
        "/api/v1/market/arbitrage/strategy",
        json={"strategy_name": "SmallBudgetTriangularArb"},
        headers={**AUTH, "X-User-Token": token},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "SUCCESS"
    assert body["applied_settings"]["min_profitability_pct"] == pytest.approx(0.9)
    assert body["applied_settings"]["order_amount_usd"] == pytest.approx(60.0)
    # Connector checks are per-user now: Alice has not linked Binance keys, so
    # the switch reports them missing instead of borrowing another user's file.
    assert body["exchange_check"]["required"] == ["binance"]
    assert "binance" in body["exchange_check"]["missing_keys"]

    with open(cfg_path) as f:
        cfg = yaml.safe_load(f)
    assert cfg["min_profitability"] == pytest.approx(0.009)  # 0.9% as fraction
    assert cfg["order_amount_usd"] == pytest.approx(60.0)


def test_switch_strategy_exchange_check_paper_trade_needs_no_keys():
    """Paper-trade connectors never require API keys, so no false warning."""
    from crypto_pulse.api.routes import market as market_module

    note = market_module._required_exchange_check("CLOBMarketMaking")
    assert note["ok"] is True
    assert note["missing_keys"] == []


def test_switch_strategy_exchange_check_missing_real_keys(monkeypatch):
    """A strategy requiring a real (non-paper) exchange must surface the gap."""
    from crypto_pulse.api.routes import market as market_module

    # Fabricate a strategy that demands a real KuCoin connection.
    monkeypatch.setitem(market_module.V2_STRATEGIES, "TestRealExchange", {
        "exchange": "kucoin",
        "trading_pair": "ETH-USDT",
    })
    note = market_module._required_exchange_check("TestRealExchange")
    assert "kucoin" in note["required"]
    if "kucoin" not in note["connected"]:
        assert "kucoin" in note["missing_keys"]
        assert note["ok"] is False


# ── history-summary target-vs-actual ─────────────────────────────────────────

def test_history_summary_reports_target_vs_actual(ledger_path, monkeypatch):
    ts = time.time()
    entries = [
        {
            "type": "loop", "strategy": "SmallBudgetTriangularArb",
            "route": "SOLUSDT->SOLBTC->BTCUSDT",
            "capital_usd": 30.0, "final_usd": 30.24, "profit_usd": 0.24,
            "profit_pct": 0.8, "min_profitability_pct": 0.5, "ts": ts,
        },
        {
            "type": "loop", "strategy": "SmallBudgetTriangularArb",
            "route": "LTCUSDT->LTCBTC->BTCUSDT",
            "capital_usd": 30.0, "final_usd": 30.06, "profit_usd": 0.06,
            "profit_pct": 0.2, "min_profitability_pct": 0.5, "ts": ts + 1,
        },
    ]
    _write_ledger(os.path.dirname(ledger_path), entries)

    token = issue_user_token("dave", "user")
    res = client.get(
        "/api/v1/market/arbitrage/history-summary",
        headers={**AUTH, "X-User-Token": token},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["total_executed_loops"] == 2
    assert len(data["target_vs_actual"]) == 2
    met = {t["route"]: t["met_target"] for t in data["target_vs_actual"]}
    assert met["SOLUSDT->SOLBTC->BTCUSDT"] is True      # 0.8% >= 0.5%
    assert met["LTCUSDT->LTCBTC->BTCUSDT"] is False     # 0.2% < 0.5%
