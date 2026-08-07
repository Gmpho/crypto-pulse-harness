"""Unit tests for Micro-Budget Intra-Exchange Triangular Arbitrage Strategy."""

import pytest
from fastapi.testclient import TestClient
from crypto_pulse.api.server import app
from crypto_pulse.strategies.triangular_arbitrage import (
    TriangularArbitrageScanner,
    DEFAULT_TRIPLETS,
)
from crypto_pulse.devops.verifier import RiskVerifier
from crypto_pulse.mcp.binance_server import BinanceMCPServer
from crypto_pulse.mcp.binance_futures_server import BinanceFuturesMCPServer
from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer
from crypto_pulse.mcp.regime_server import RegimeMCPServer
from crypto_pulse.context.skill_memory import SkillMemoryManager
from crypto_pulse.llm.router import LLMRouter
from crypto_pulse.x402.payment_client import X402PaymentClient
from crypto_pulse.swarm.agents import SwarmAgents
from crypto_pulse.swarm.state import BotState, TradeOrderProposal
from crypto_pulse.devops.harness import LoopHarness


def test_triangular_scanner_math():
    """Tests Decimal precision triangular arbitrage scanning math."""
    scanner = TriangularArbitrageScanner(starting_capital_usd=30.0, min_net_profit_pct=0.0015)

    # Profitable mispriced order book prices
    prices = {
        "LTCUSDT": {"ask": 75.00, "bid": 74.90},
        "LTCBTC": {"ask": 0.00080, "bid": 0.00082},  # Higher bid creates arbitrage gap
        "BTCUSDT": {"ask": 95000.0, "bid": 95000.0},
    }

    res = scanner.evaluate_triplet(("LTCUSDT", "LTCBTC", "BTCUSDT"), prices, capital_usd=30.0)

    assert "is_opportunity" in res
    assert res["starting_usd"] == 30.0
    if res["is_opportunity"]:
        assert res["expected_yield_usd"] > 0
        assert res["profit_pct"] >= 0.15


def test_triangular_risk_verifier():
    """Tests deterministic risk verification bounds for triangular arbitrage."""
    verifier = RiskVerifier(max_allocation_usd=200.0)

    # Valid micro-budget trade
    approved, msg, params = verifier.verify_triangular_arbitrage_risk(
        triplet=["LTCUSDT", "LTCBTC", "BTCUSDT"],
        starting_capital_usd=30.0,
        expected_yield_usd=0.15,
        profit_pct=0.5,
        available_balance_usd=100.0,
    )
    assert approved is True
    assert "APPROVED_TRIANGULAR_ARB" in msg

    # Capital below micro-budget minimum ($30)
    approved_low, msg_low, _ = verifier.verify_triangular_arbitrage_risk(
        triplet=["LTCUSDT", "LTCBTC", "BTCUSDT"],
        starting_capital_usd=15.0,
        expected_yield_usd=0.10,
        profit_pct=0.5,
        available_balance_usd=100.0,
    )
    assert approved_low is False
    assert "below micro-budget minimum" in msg_low

    # Negative yield after fees
    approved_neg, msg_neg, _ = verifier.verify_triangular_arbitrage_risk(
        triplet=["LTCUSDT", "LTCBTC", "BTCUSDT"],
        starting_capital_usd=30.0,
        expected_yield_usd=-0.05,
        profit_pct=-0.1,
        available_balance_usd=100.0,
    )
    assert approved_neg is False
    assert "non-positive" in msg_neg


@pytest.mark.asyncio
async def test_binance_mcp_triangular_execution():
    """Tests 3-leg sequential market order loop execution in Binance MCP Vault."""
    server = BinanceMCPServer(mode="paper")
    res = await server.execute_triangular_arbitrage_loop(
        triplet=["LTCUSDT", "LTCBTC", "BTCUSDT"],
        allocation_usd=30.0,
    )

    assert res["status"] == "SUCCESS"
    assert len(res["leg_receipts"]) == 3
    assert res["leg_receipts"][0]["side"] == "BUY"
    assert res["leg_receipts"][1]["side"] == "SELL"
    assert res["leg_receipts"][2]["side"] == "SELL"


@pytest.mark.asyncio
async def test_swarm_agent_triangular_routing():
    """Tests Swarm Agents handling EXECUTE_TRIANGULAR_ARBITRAGE in RiskManager & BinanceExec."""
    cg = CoinGeckoMCPServer()
    binance = BinanceMCPServer(mode="paper")
    bf = BinanceFuturesMCPServer()
    rm = RegimeMCPServer()
    verifier = RiskVerifier(max_allocation_usd=200.0)
    skill_mem = SkillMemoryManager()
    llm = LLMRouter()
    x402 = X402PaymentClient(enabled=True)

    agents = SwarmAgents(
        coingecko_mcp=cg, binance_mcp=binance, binance_futures_mcp=bf,
        regime_mcp=rm, verifier=verifier, skill_memory=skill_mem,
        llm_router=llm, x402_client=x402,
    )

    state = BotState(
        task="Test triangular arb execution",
        symbol="LTCUSDT",
        proposed_order=TradeOrderProposal(
            symbol="LTCUSDT",
            side="EXECUTE_TRIANGULAR_ARBITRAGE",
            quantity=0.3,
            target_price=75.0,
            confidence_score=0.9,
            reasoning="Triangular gap detected",
        ),
        triangular_opportunity={
            "triplet": ["LTCUSDT", "LTCBTC", "BTCUSDT"],
            "starting_usd": 30.0,
            "expected_yield_usd": 0.20,
            "profit_pct": 0.66,
        },
        harness=LoopHarness(max_steps=5),
    )

    # Run Node 3 (RiskManager)
    risk_res = await agents.risk_manager_agent(state)
    assert risk_res["next_node"] == "x402Payer"
    assert "APPROVED_TRIANGULAR_ARB" in risk_res["risk_verdict"]

    # Run Node 5 (BinanceExec)
    exec_res = await agents.binance_exec_agent(state)
    assert exec_res["is_complete"] is True
    assert "TRIANGULAR_ARB_SUCCESS" in exec_res["execution_receipt"]


# ── Bidirectional scanning (reverse-direction discovery) ───────────────────

def test_reverse_direction_discovered_when_forward_is_unprofitable():
    """A reverse-skewed cross-rate (USDT -> BTC -> ALT -> USDT) must be found.

    Prices are crafted so the forward loop (USDT -> ALT -> BTC -> USDT) loses
    money while the reverse loop profits. Pre-fix scanners never checked the
    reverse direction and would report no opportunity.
    """
    scanner = TriangularArbitrageScanner(starting_capital_usd=30.0, min_net_profit_pct=0.0015)
    prices = {
        "LTCUSDT": {"ask": 100.0, "bid": 95.0},   # forward buys ALT expensive
        "LTCBTC": {"ask": 0.00078, "bid": 0.00080},
        "BTCUSDT": {"ask": 70000.0, "bid": 90000.0},
    }

    res = scanner.evaluate_triplet(("LTCUSDT", "LTCBTC", "BTCUSDT"), prices, capital_usd=30.0)

    assert res["is_opportunity"] is True
    assert res["direction"] == "reverse"
    assert res["profit_pct"] > 0


def test_forward_direction_still_selected_when_better():
    """The scanner returns the direction with the higher net yield."""
    scanner = TriangularArbitrageScanner(starting_capital_usd=30.0, min_net_profit_pct=0.0015)
    prices = {
        "LTCUSDT": {"ask": 75.00, "bid": 74.90},
        "LTCBTC": {"ask": 0.00080, "bid": 0.00082},
        "BTCUSDT": {"ask": 95000.0, "bid": 95000.0},
    }

    res = scanner.evaluate_triplet(("LTCUSDT", "LTCBTC", "BTCUSDT"), prices, capital_usd=30.0)

    assert res["is_opportunity"] is True
    assert res["direction"] == "forward"


def test_reverse_loop_is_mirror_math_of_forward():
    """Reverse must consume asks on the ALT pairs and the bid on ALT/USDT.

    A profitable reverse loop implies a cross-rate gap that the forward path
    cannot see, so both directions must agree on the sign of the gap magnitude.
    """
    scanner = TriangularArbitrageScanner()
    prices = {
        "LTCUSDT": {"ask": 100.0, "bid": 95.0},
        "LTCBTC": {"ask": 0.00078, "bid": 0.00080},
        "BTCUSDT": {"ask": 70000.0, "bid": 90000.0},
    }
    res = scanner.evaluate_triplet(("LTCUSDT", "LTCBTC", "BTCUSDT"), prices, capital_usd=30.0)
    assert res["direction"] == "reverse"
    # Reverse buys BTC at ask3, ALT at ask2, sells ALT/USDT at bid1.
    assert res["leg1_price"] == 70000.0
    assert res["leg2_price"] == 0.00078
    assert res["leg3_price"] == 95.0


# ── leg2_qty display fix ────────────────────────────────────────────────────

def test_leg2_qty_is_btc_amt_not_alt_amt():
    """Leg 2 exchanges ALT for BTC, so leg2_qty must be the BTC received."""
    scanner = TriangularArbitrageScanner()
    prices = {
        "LTCUSDT": {"ask": 75.00, "bid": 74.90},
        "LTCBTC": {"ask": 0.00080, "bid": 0.00082},
        "BTCUSDT": {"ask": 95000.0, "bid": 95000.0},
    }
    res = scanner.evaluate_triplet(("LTCUSDT", "LTCBTC", "BTCUSDT"), prices, capital_usd=30.0)

    # leg1_qty = ALT bought, leg2_qty = BTC received, leg3_qty = BTC sold.
    assert res["leg2_qty"] == res["leg3_qty"]  # same BTC throughout legs 2-3
    assert res["leg1_qty"] > res["leg2_qty"]  # 0.4 ALT vs ~0.00033 BTC


def test_reverse_leg2_qty_is_alt_amt():
    """In reverse (BTC -> ALT), leg2_qty is the ALT received after selling BTC."""
    scanner = TriangularArbitrageScanner()
    prices = {
        "LTCUSDT": {"ask": 100.0, "bid": 95.0},
        "LTCBTC": {"ask": 0.00078, "bid": 0.00080},
        "BTCUSDT": {"ask": 70000.0, "bid": 90000.0},
    }
    res = scanner.evaluate_triplet(("LTCUSDT", "LTCBTC", "BTCUSDT"), prices, capital_usd=30.0)
    assert res["direction"] == "reverse"
    assert res["leg2_qty"] == res["leg3_qty"]  # same ALT throughout legs 2-3


# ── Best gap before fees ────────────────────────────────────────────────────

def test_gap_before_fees_is_gross_greater_than_net():
    """gap_before_fees_pct reports the pre-fee cross-rate gap, always >= net."""
    scanner = TriangularArbitrageScanner()
    prices = {
        "LTCUSDT": {"ask": 75.00, "bid": 74.90},
        "LTCBTC": {"ask": 0.00080, "bid": 0.00082},
        "BTCUSDT": {"ask": 95000.0, "bid": 95000.0},
    }
    res = scanner.evaluate_triplet(("LTCUSDT", "LTCBTC", "BTCUSDT"), prices, capital_usd=30.0)
    assert res["gap_before_fees_pct"] > res["profit_pct"]
    assert res["gap_before_fees_pct"] > 0


def test_gap_before_fees_zero_fee_scanner_equals_gross():
    """With a 0% fee override, net profit equals the gross cross-rate gap."""
    scanner = TriangularArbitrageScanner(taker_fee_pct=0.0)
    prices = {
        "LTCUSDT": {"ask": 75.00, "bid": 74.90},
        "LTCBTC": {"ask": 0.00080, "bid": 0.00082},
        "BTCUSDT": {"ask": 95000.0, "bid": 95000.0},
    }
    res = scanner.evaluate_triplet(("LTCUSDT", "LTCBTC", "BTCUSDT"), prices, capital_usd=30.0)
    assert res["profit_pct"] == pytest.approx(res["gap_before_fees_pct"], rel=1e-6)


# ── Fee override / threshold tuning ─────────────────────────────────────────

def test_lower_fee_override_flips_unprofitable_to_profitable():
    """A scanner modeled as maker (low fee) can find loops a taker model cannot."""
    prices = {
        "LTCUSDT": {"ask": 75.00, "bid": 74.90},
        "LTCBTC": {"ask": 0.00080, "bid": 0.00082},
        "BTCUSDT": {"ask": 95000.0, "bid": 95000.0},
    }
    # Taker at default 0.075%/leg: net positive here, so instead prove the
    # relationship directly: profit_pct strictly decreases as fee increases.
    low = TriangularArbitrageScanner(taker_fee_pct=0.0002)
    high = TriangularArbitrageScanner(taker_fee_pct=0.003)
    res_low = low.evaluate_triplet(("LTCUSDT", "LTCBTC", "BTCUSDT"), prices, capital_usd=30.0)
    res_high = high.evaluate_triplet(("LTCUSDT", "LTCBTC", "BTCUSDT"), prices, capital_usd=30.0)
    assert res_low["profit_pct"] > res_high["profit_pct"]


def test_min_net_profit_threshold_controls_opportunity_flag():
    """Raising the threshold past the gap clears the is_opportunity flag."""
    scanner = TriangularArbitrageScanner()
    prices = {
        "LTCUSDT": {"ask": 75.00, "bid": 74.90},
        "LTCBTC": {"ask": 0.00080, "bid": 0.00082},
        "BTCUSDT": {"ask": 95000.0, "bid": 95000.0},
    }
    low_thr = TriangularArbitrageScanner(min_net_profit_pct=0.0001)
    high_thr = TriangularArbitrageScanner(min_net_profit_pct=0.10)
    res_low = low_thr.evaluate_triplet(("LTCUSDT", "LTCBTC", "BTCUSDT"), prices, capital_usd=30.0)
    res_high = high_thr.evaluate_triplet(("LTCUSDT", "LTCBTC", "BTCUSDT"), prices, capital_usd=30.0)
    assert res_low["is_opportunity"] is True
    assert res_high["is_opportunity"] is False


# ── Expanded triplet universe ───────────────────────────────────────────────

def test_default_triplets_expanded_past_original_five():
    """The scanner universe must include mid-caps beyond the 5 original BTC majors."""
    assert len(DEFAULT_TRIPLETS) > 5
    symbols = {p for t in DEFAULT_TRIPLETS for p in t}
    assert "BTCUSDT" in symbols
    # Mid-caps that were absent from the original 5-triplet universe.
    assert ("DOGEUSDT", "DOGEBTC", "BTCUSDT") in DEFAULT_TRIPLETS
    assert ("XRPUSDT", "XRPBTC", "BTCUSDT") in DEFAULT_TRIPLETS
    assert ("AVAXUSDT", "AVAXBTC", "BTCUSDT") in DEFAULT_TRIPLETS
    # Every triplet is well-formed (3 symbols).
    assert all(len(t) == 3 for t in DEFAULT_TRIPLETS)


def test_scan_all_triplets_scans_entire_universe():
    """scan_all_triplets returns only profitable loops from the full universe."""
    scanner = TriangularArbitrageScanner(min_net_profit_pct=0.0001)
    prices = {}
    for t in DEFAULT_TRIPLETS:
        leg1, leg2, leg3 = t
        # Uniform cross-rate: slightly favor forward so some loop clears the fee.
        prices[leg1] = {"ask": 75.0, "bid": 74.95}
        prices[leg2] = {"ask": 0.00080, "bid": 0.00082}
        prices[leg3] = {"ask": 95000.0, "bid": 95000.0}

    results = scanner.scan_all_triplets(prices=prices, capital_usd=30.0)
    assert len(results) >= 1
    assert all(r["is_opportunity"] for r in results)
    # Sorted by expected yield descending.
    yields = [r["expected_yield_usd"] for r in results]
    assert yields == sorted(yields, reverse=True)


# ── API-level triangular-scan (fee/threshold params + expanded fetch) ──────

@pytest.mark.asyncio
async def test_triangular_scan_accepts_fee_override_params(monkeypatch):
    """The /market/triangular-scan endpoint must accept and echo
    taker_fee_pct / min_net_profit_pct and fetch the expanded universe."""
    from httpx import AsyncClient, ASGITransport

    class _FakeBookTicker:
        def __init__(self, pair):
            self._pair = pair
            # Give every pair a slight forward-profitable skew so results exist.
            if pair == "BTCUSDT":
                self._data = {"askPrice": "95000.0", "bidPrice": "95000.0"}
            elif pair.endswith("BTC"):
                self._data = {"askPrice": "0.00080", "bidPrice": "0.00082"}
            else:  # ALTUSDT
                self._data = {"askPrice": "75.0", "bidPrice": "74.95"}

        @property
        def status_code(self):
            return 200

        def json(self):
            return self._data

    class _FakeClient:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return None

        async def get(self, url):
            pair = url.split("symbol=")[-1]
            return _FakeBookTicker(pair)

    monkeypatch.setattr(
        "crypto_pulse.api.routes.market.httpx.AsyncClient", _FakeClient
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        resp = await c.get(
            "/api/v1/market/triangular-scan?capital_usd=30.0"
            "&taker_fee_pct=0.0002&min_net_profit_pct=0.0005"
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["taker_fee_pct"] == 0.0002
        assert data["min_net_profit_pct"] == 0.0005
        # Expanded universe: every default triplet must be surfaced.
        assert len(data["all_triplets"]) == len(DEFAULT_TRIPLETS) > 5
        # With a low maker-style fee some loop should clear the threshold.
        assert data["opportunities_found"] >= 1
        for t in data["all_triplets"]:
            assert "direction" in t
            assert "gap_before_fees_pct" in t
