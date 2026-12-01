"""Tests for the isolated Paper Lab: paper trader, runner, endpoints, isolation guard."""

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from crypto_pulse.lab.paper_trader import LabPaperTrader
from crypto_pulse.lab.lab_runner import LabRunner
from crypto_pulse.lab.registry import STRATEGY_FACTORIES, STRATEGY_META
from crypto_pulse.api.server import app
from crypto_pulse.api.routes import lab as lab_routes
from crypto_pulse.api.routes import backtest as backtest_routes
from crypto_pulse.config.settings import settings

TEST_KEY = "test-secret-key-123"


@pytest.fixture()
def trader(tmp_path):
    return LabPaperTrader(
        starting_balance_usd=2.77,
        fee_pct=0.001,
        min_notional_usd=5.0,
        state_file=str(tmp_path / "account.json"),
    )


# ── Paper trader unit tests ───────────────────────────────────────

def test_trader_buy_deducts_balance_and_creates_position(trader):
    r = trader.execute_paper_trade("BTCUSDT", "BUY", 0.0001, 20000.0)
    assert r["status"] == "SUCCESS"
    assert trader.positions["BTCUSDT"] == pytest.approx(0.0001)
    # 0.0001 * 20000 = 2.00 + 0.1% fee = 2.002
    assert trader.usd_balance == pytest.approx(2.77 - 2.002)
    assert r["record"]["qty"] == 0.0001
    assert r["record"]["price_usd"] == 20000.0


def test_trader_sell_realizes_pnl_and_closes_position(trader):
    trader.execute_paper_trade("BTCUSDT", "BUY", 0.0001, 20000.0)
    r = trader.execute_paper_trade("BTCUSDT", "SELL", 0.0001, 20500.0)
    assert r["status"] == "SUCCESS"
    assert "BTCUSDT" not in trader.positions
    summary = trader.get_portfolio_summary({})
    assert summary["total_trades"] == 2
    assert summary["total_pnl_usd"] > 0  # sold above cost incl. fees


def test_trader_rejects_insufficient_balance(trader):
    r = trader.execute_paper_trade("BTCUSDT", "BUY", 1.0, 50000.0)
    assert r["status"] == "REJECTED"
    assert "Insufficient" in r["reason"]
    assert trader.usd_balance == pytest.approx(2.77)
    assert len(trader.trade_history) == 0


def test_trader_rejects_oversell(trader):
    trader.execute_paper_trade("BTCUSDT", "BUY", 0.0001, 20000.0)
    r = trader.execute_paper_trade("BTCUSDT", "SELL", 0.001, 20000.0)
    assert r["status"] == "REJECTED"
    assert trader.positions["BTCUSDT"] == pytest.approx(0.0001)


def test_trader_persists_state_across_instances(tmp_path):
    state = str(tmp_path / "account.json")
    t1 = LabPaperTrader(starting_balance_usd=2.77, state_file=state)
    t1.execute_paper_trade("BTCUSDT", "BUY", 0.0001, 20000.0)
    t2 = LabPaperTrader(starting_balance_usd=2.77, state_file=state)
    assert t2.usd_balance == pytest.approx(t1.usd_balance)
    assert len(t2.trade_history) == 1


def test_trader_reset_returns_to_starting_balance(trader):
    trader.execute_paper_trade("BTCUSDT", "BUY", 0.0001, 20000.0)
    summary = trader.reset()
    assert trader.usd_balance == pytest.approx(2.77)
    assert trader.positions == {}
    assert len(trader.trade_history) == 0
    assert summary["total_portfolio_usd"] == pytest.approx(2.77)


def test_summary_exposes_live_floor_awareness(trader):
    summary = trader.get_portfolio_summary({})
    assert summary["mode"] == "paper_hunting"
    assert summary["enforce_min_notional"] is False
    assert summary["live_floor_usd"] == 5.0


# ── Lab risk gate / runner ────────────────────────────────────────

class FakeCoinGecko:
    """Deterministic snapshot whose sparkline forces a BUY crossover."""

    def __init__(self, api_key=""):
        pass

    async def fetch_market_snapshot(self, coin_id):
        # 26 flat points then a single higher bar -> MA(7) crosses above MA(25)
        sparkline = [50.0] * 26 + [100.0]
        return {
            "coin_id": coin_id,
            "symbol": "BTC" if coin_id == "bitcoin" else "ETH",
            "price_usd": 60000.0,
            "sparkline": sparkline,
        }


@pytest.fixture()
def runner(tmp_path):
    trader = LabPaperTrader(
        starting_balance_usd=2.77,
        fee_pct=0.001,
        min_notional_usd=5.0,
        state_file=str(tmp_path / "account.json"),
    )
    return LabRunner(trader, FakeCoinGecko())


@pytest.mark.asyncio
async def test_runner_buys_allocated_fraction(runner):
    result = await runner.run_iteration(coin_id="bitcoin", strategy_id="ma_crossover", allocation_pct=0.25)
    assert result["status"] == "SUCCESS"
    assert result["signal"] == "BUY"
    # 25% of 2.77 = 0.6925 -> qty at 60000 = ~1.15e-05, fee 0.1%
    assert result["usd_balance"] < 2.77
    assert result["live_floor_note"]


@pytest.mark.asyncio
async def test_runner_unknown_strategy_is_safe(runner):
    result = await runner.run_iteration(strategy_id="nope")
    assert result["status"] == "ERROR"
    assert "Unknown strategy" in result["reason"]


# ── API endpoints ─────────────────────────────────────────────────

@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "api_secret_key", TEST_KEY)
    trader = LabPaperTrader(
        starting_balance_usd=2.77,
        fee_pct=0.001,
        min_notional_usd=5.0,
        state_file=str(tmp_path / "account.json"),
    )
    monkeypatch.setattr(lab_routes, "_trader", trader)
    monkeypatch.setattr(lab_routes, "_runner", LabRunner(trader, FakeCoinGecko()))
    return TestClient(app)


def _headers():
    return {"X-API-Key": TEST_KEY}


def test_lab_status_public(client):
    resp = client.get("/api/v1/lab/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["enabled"] is True
    assert data["isolated"] is True
    assert data["hunting_mode"] is True
    assert data["account"]["total_portfolio_usd"] == pytest.approx(2.77)
    assert data["account"]["live_floor_usd"] == 5.0


def test_lab_strategies_public(client):
    resp = client.get("/api/v1/lab/strategies")
    assert resp.status_code == 200
    ids = [s["id"] for s in resp.json()["strategies"]]
    assert set(ids) == {"ma_crossover", "macd", "rsi"}


def test_lab_run_requires_api_key(client):
    resp = client.post("/api/v1/lab/run", json={"coin_id": "bitcoin", "strategy_id": "ma_crossover"})
    assert resp.status_code == 401  # missing required credentials


def test_lab_run_wrong_api_key(client):
    resp = client.post(
        "/api/v1/lab/run",
        json={"coin_id": "bitcoin", "strategy_id": "ma_crossover"},
        headers={"X-API-Key": "wrong-key"},
    )
    assert resp.status_code == 401


def test_lab_run_happy_path(client):
    resp = client.post(
        "/api/v1/lab/run",
        json={"coin_id": "bitcoin", "strategy_id": "ma_crossover", "allocation_pct": 0.25},
        headers=_headers(),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "SUCCESS"
    assert data["signal"] == "BUY"
    assert data["total_trades"] == 1


def test_lab_reset_requires_auth(client):
    resp = client.post("/api/v1/lab/reset")
    assert resp.status_code == 401


def test_lab_reset_happy_path(client):
    client.post(
        "/api/v1/lab/run",
        json={"coin_id": "bitcoin", "strategy_id": "ma_crossover"},
        headers=_headers(),
    )
    resp = client.post("/api/v1/lab/reset", headers=_headers())
    assert resp.status_code == 200
    assert resp.json()["account"]["total_portfolio_usd"] == pytest.approx(2.77)


def test_lab_history_requires_auth(client):
    resp = client.get("/api/v1/lab/history")
    assert resp.status_code == 401


def test_lab_history_happy_path(client):
    client.post(
        "/api/v1/lab/run",
        json={"coin_id": "bitcoin", "strategy_id": "ma_crossover"},
        headers=_headers(),
    )
    resp = client.get("/api/v1/lab/history", headers=_headers())
    assert resp.status_code == 200
    assert resp.json()["count"] == 1


# ── Backtest endpoint (small-account hunting) ─────────────────────

class FakeMarketHistory:
    def __init__(self, api_key=""):
        pass

    async def fetch_market_history(self, coin_id, days):
        return {
            "status": "SUCCESS",
            "coin": coin_id,
            "days": days,
            "prices": [[i * 3600 * 1000, 100.0 + i] for i in range(40)],
        }


@pytest.fixture()
def backtest_client(monkeypatch):
    monkeypatch.setattr(settings, "api_secret_key", TEST_KEY)
    from crypto_pulse.mcp import coingecko_server as cg_module

    monkeypatch.setattr(cg_module, "CoinGeckoMCPServer", FakeMarketHistory)
    return TestClient(app)


@pytest.mark.parametrize("strategy_id", ["ma_crossover", "macd", "rsi"])
def test_backtest_at_277_capital_all_strategies(backtest_client, strategy_id):
    resp = backtest_client.post(
        "/api/v1/backtest/run",
        json={"strategy_id": strategy_id, "initial_capital": 2.77, "days": 30, "data_source": "synthetic"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["initial_capital_usd"] == 2.77
    assert data["min_notional_usd"] == 5.0
    assert data["min_notional_note"]
    assert data["data_source"] == "synthetic"


def test_backtest_market_data_source(backtest_client):
    resp = backtest_client.post(
        "/api/v1/backtest/run",
        json={"strategy_id": "ma_crossover", "initial_capital": 2.77, "days": 14, "data_source": "market", "coin_id": "bitcoin"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["data_source"] == "market"
    assert data["coin_id"] == "bitcoin"


def test_backtest_rejects_unknown_strategy(backtest_client):
    resp = backtest_client.post(
        "/api/v1/backtest/run",
        json={"strategy_id": "nope", "initial_capital": 2.77},
    )
    assert resp.status_code == 400


def test_backtest_rejects_capital_below_1(backtest_client):
    resp = backtest_client.post(
        "/api/v1/backtest/run",
        json={"strategy_id": "ma_crossover", "initial_capital": 0.5},
    )
    assert resp.status_code == 422


def test_backtest_strategies_listing(backtest_client):
    resp = backtest_client.get("/api/v1/backtest/strategies")
    assert resp.status_code == 200
    ids = [s["id"] for s in resp.json()["strategies"]]
    assert set(ids) == {"ma_crossover", "macd", "rsi"}


# ── Isolation guard ────────────────────────────────────────────────

import ast

FORBIDDEN_IMPORTS = {"swarm", "binance_server", "verifier", "bot"}


def _imported_names(source: str):
    tree = ast.parse(source)
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                names.add(node.module)
    return names


@pytest.mark.parametrize(
    "module",
    [
        "crypto_pulse.lab.paper_trader",
        "crypto_pulse.lab.lab_runner",
        "crypto_pulse.lab.registry",
    ],
)
def test_lab_modules_never_import_live_pipeline(module):
    mod = pytest.importorskip(module)
    src = open(mod.__file__, encoding="utf-8").read()
    imports = _imported_names(src)
    for imp in imports:
        for leaf in imp.split("."):
            assert leaf not in FORBIDDEN_IMPORTS, (
                f"{module} imports {imp} — the lab must never touch the live pipeline"
            )


def test_registry_exposes_three_strategies():
    assert set(STRATEGY_FACTORIES.keys()) == {"ma_crossover", "macd", "rsi"}
    assert len(STRATEGY_META) == 3
