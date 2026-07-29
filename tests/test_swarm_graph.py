"""Unit tests for 5-Node LangGraph Swarm State Machine (backward compat)."""

import pytest
from crypto_pulse.devops.verifier import RiskVerifier
from crypto_pulse.devops.harness import LoopHarness
from crypto_pulse.context.skill_memory import SkillMemoryManager
from crypto_pulse.llm.router import LLMRouter
from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer
from crypto_pulse.mcp.binance_server import BinanceMCPServer
from crypto_pulse.mcp.binance_futures_server import BinanceFuturesMCPServer
from crypto_pulse.mcp.regime_server import RegimeMCPServer
from crypto_pulse.x402.payment_client import X402PaymentClient
from crypto_pulse.swarm.agents import SwarmAgents
from crypto_pulse.swarm.graph import build_swarm_graph
from crypto_pulse.swarm.state import BotState


@pytest.mark.asyncio
async def test_swarm_graph_execution():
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

    graph_app = build_swarm_graph(agents)
    initial_state = BotState(
        task="Test trading loop", symbol="BTCUSDT", harness=LoopHarness(max_steps=5)
    )

    res = await graph_app.ainvoke(initial_state.model_dump())

    assert res["is_complete"] is True
    assert "execution_receipt" in res
    assert "working_memory" in res
