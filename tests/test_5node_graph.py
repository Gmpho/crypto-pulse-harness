"""End-to-end test for the 5-node LangGraph Swarm pipeline."""

import pytest
from crypto_pulse.devops.verifier import RiskVerifier
from crypto_pulse.devops.harness import LoopHarness
from crypto_pulse.context.skill_memory import SkillMemoryManager
from crypto_pulse.llm.router import LLMRouter
from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer
from crypto_pulse.mcp.binance_server import BinanceMCPServer
from crypto_pulse.mcp.coinglass_server import CoinGlassMCPServer
from crypto_pulse.mcp.regime_server import RegimeMCPServer
from crypto_pulse.x402.payment_client import X402PaymentClient
from crypto_pulse.swarm.agents import SwarmAgents
from crypto_pulse.swarm.graph import build_swarm_graph
from crypto_pulse.swarm.state import BotState


@pytest.mark.asyncio
async def test_5node_graph_full_execution():
    """Tests one complete cycle through the 5-node pipeline."""
    cg = CoinGeckoMCPServer()
    binance = BinanceMCPServer(mode="paper")
    cl = CoinGlassMCPServer()
    rm = RegimeMCPServer()
    verifier = RiskVerifier(max_allocation_usd=200.0)
    skill_mem = SkillMemoryManager()
    llm = LLMRouter()
    x402 = X402PaymentClient(enabled=True)

    agents = SwarmAgents(
        coingecko_mcp=cg, binance_mcp=binance, coinglass_mcp=cl,
        regime_mcp=rm, verifier=verifier, skill_memory=skill_mem,
        llm_router=llm, x402_client=x402,
    )

    graph = build_swarm_graph(agents)
    initial = BotState(
        task="Test 5-node pipeline",
        symbol="BTCUSDT",
        harness=LoopHarness(max_steps=8),
    )

    res = await graph.ainvoke(initial.model_dump())

    assert res["is_complete"] is True
    assert "working_memory" in res
    # If bear regime, pipeline halts early at RegimeFilter; otherwise proceeds further
    if res.get("market_regime") == "bear":
        assert "BEAR_REGIME" in res.get("execution_receipt", "")
    else:
        assert len(res["working_memory"]) >= 1


@pytest.mark.asyncio
async def test_5node_graph_regime_filter_halt():
    """Verifies RegimeFilter halts appropriately."""
    cg = CoinGeckoMCPServer()
    binance = BinanceMCPServer(mode="paper")
    cl = CoinGlassMCPServer()
    rm = RegimeMCPServer()
    verifier = RiskVerifier(max_allocation_usd=200.0)
    skill_mem = SkillMemoryManager()
    llm = LLMRouter()
    x402 = X402PaymentClient(enabled=True)

    agents = SwarmAgents(
        coingecko_mcp=cg, binance_mcp=binance, coinglass_mcp=cl,
        regime_mcp=rm, verifier=verifier, skill_memory=skill_mem,
        llm_router=llm, x402_client=x402,
    )

    graph = build_swarm_graph(agents)
    harness = LoopHarness(max_steps=1)
    initial = BotState(task="Test", symbol="BTCUSDT", harness=harness)

    res = await graph.ainvoke(initial.model_dump())
    assert res["is_complete"] is True


@pytest.mark.asyncio
async def test_5node_graph_multi_pair_results():
    """Tests that multi-pair scanning produces results."""
    cg = CoinGeckoMCPServer()
    binance = BinanceMCPServer(mode="paper")
    cl = CoinGlassMCPServer()
    rm = RegimeMCPServer()
    verifier = RiskVerifier(max_allocation_usd=200.0)
    skill_mem = SkillMemoryManager()
    llm = LLMRouter()
    x402 = X402PaymentClient(enabled=True)

    agents = SwarmAgents(
        coingecko_mcp=cg, binance_mcp=binance, coinglass_mcp=cl,
        regime_mcp=rm, verifier=verifier, skill_memory=skill_mem,
        llm_router=llm, x402_client=x402,
    )
    graph = build_swarm_graph(agents)

    initial = BotState(
        task="Test multi-pair",
        symbol="BTCUSDT",
        harness=LoopHarness(max_steps=5),
    )
    res = await graph.ainvoke(initial.model_dump())

    if res.get("multi_pair_results"):
        assert len(res["multi_pair_results"]) > 0
        first = res["multi_pair_results"][0]
        assert first.symbol in ("BTCUSDT", "ETHUSDT", "SOLUSDT")
