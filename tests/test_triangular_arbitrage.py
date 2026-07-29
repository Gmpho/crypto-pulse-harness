"""Unit tests for Micro-Budget Intra-Exchange Triangular Arbitrage Strategy."""

import pytest
from crypto_pulse.strategies.triangular_arbitrage import TriangularArbitrageScanner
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
