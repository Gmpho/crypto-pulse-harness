"""Main Bot Orchestrator for Crypto Pulse 2026 — 5-Node Swarm."""

import asyncio
import logging
from typing import Dict, Any, Optional, List
from crypto_pulse.config.settings import settings
from crypto_pulse.devops.harness import LoopHarness
from crypto_pulse.devops.verifier import RiskVerifier
from crypto_pulse.devops.telemetry import AuditLogger
from crypto_pulse.context.skill_memory import SkillMemoryManager
from crypto_pulse.llm.router import LLMRouter
from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer
from crypto_pulse.mcp.binance_server import BinanceMCPServer
from crypto_pulse.mcp.binance_futures_server import BinanceFuturesMCPServer
from crypto_pulse.mcp.regime_server import RegimeMCPServer
from crypto_pulse.x402.payment_client import X402PaymentClient
from crypto_pulse.swarm.state import BotState
from crypto_pulse.swarm.agents import SwarmAgents
from crypto_pulse.swarm.graph import build_swarm_graph

logger = logging.getLogger(__name__)


class CryptoPulseBot:
    """Production Agentic AI Crypto Trading Orchestrator — 5-Node Pipeline."""

    def __init__(self, mode: Optional[str] = None, symbol: Optional[str] = None):
        self.mode = mode or settings.mode
        self.symbol = symbol or settings.default_symbol

        # Layer 1: AI DevOps Harness
        self.telemetry = AuditLogger()
        self.verifier = RiskVerifier(
            max_allocation_usd=settings.max_trade_allocation_usd,
            max_slippage=settings.max_slippage,
        )

        # Layer 2: Context & Skill Memory
        self.skill_memory = SkillMemoryManager()

        # Layer 3: Multi-Provider LLM Router
        self.llm_router = LLMRouter(
            groq_api_key=settings.groq_api_key,
            groq_model=settings.groq_model,
            groq_vision_model=settings.groq_vision_model,
            ollama_base_url=settings.ollama_base_url,
            ollama_model=settings.ollama_model,
            openrouter_api_key=settings.openrouter_api_key,
            openai_api_key=settings.openai_api_key,
            anthropic_api_key=settings.anthropic_api_key,
            openai_model=settings.llm_primary_model,
            anthropic_model=settings.llm_fallback_model,
            preferred_provider=settings.preferred_llm_provider,
        )

        # Layer 4: MCP Tool Servers (4 servers)
        self.coingecko_mcp = CoinGeckoMCPServer(api_key=settings.coingecko_api_key)
        self.binance_mcp = BinanceMCPServer(
            api_key=settings.binance_api_key,
            secret_key=settings.binance_secret_key,
            mode=self.mode,
        )
        self.binance_futures_mcp = BinanceFuturesMCPServer()
        self.regime_mcp = RegimeMCPServer(api_key=settings.regime_api_key)

        # Layer 5: x402 Agentic Wallet
        self.x402_client = X402PaymentClient(
            cdp_api_key_id=settings.cdp_api_key_id,
            cdp_api_key_secret=settings.cdp_api_key_secret,
            cdp_wallet_secret=settings.cdp_wallet_secret,
            network_id=settings.cdp_network_id,
            wallet_address=settings.x402_agentic_wallet_address,
            enabled=settings.x402_enabled,
            max_payment_usdc=settings.x402_max_payment_usdc,
        )

        # Layer 6: A2A Swarm (5-Node LangGraph)
        self.swarm_agents = SwarmAgents(
            coingecko_mcp=self.coingecko_mcp,
            binance_mcp=self.binance_mcp,
            binance_futures_mcp=self.binance_futures_mcp,
            regime_mcp=self.regime_mcp,
            verifier=self.verifier,
            skill_memory=self.skill_memory,
            llm_router=self.llm_router,
            x402_client=self.x402_client,
        )
        self.graph_app = build_swarm_graph(self.swarm_agents)

    async def run_single_iteration(self) -> Dict[str, Any]:
        """Runs one complete 5-node swarm loop iteration."""
        logger.info(f"Starting Crypto Pulse 2026 [{self.mode.upper()}] {self.symbol}...")

        initial_state = BotState(
            task=f"Analyze {self.symbol} market dynamics and execute safe trade strategy",
            symbol=self.symbol,
            harness=LoopHarness(max_steps=settings.max_swarm_steps),
        )

        self.telemetry.log_event("START_LOOP", "Orchestrator",
                                 {"symbol": self.symbol, "mode": self.mode})

        state_dict = await self.graph_app.ainvoke(initial_state.model_dump())

        receipt = state_dict.get("execution_receipt", "COMPLETED")
        hv = state_dict.get("harness", {})
        sc = hv.step_count if hasattr(hv, "step_count") else hv.get("step_count", 0) if isinstance(hv, dict) else 0

        self.telemetry.log_event("END_LOOP", "Orchestrator",
                                 {"receipt": receipt, "steps": sc}, details=receipt)

        # Optionally learn heuristics from completed runs. Only persist actual
        # lessons (risk rejections / halts) — successful execution receipts are
        # noise and would bloat the SKILL.md memory with one line per loop.
        if receipt.startswith("RISK_REJECTED:"):
            reason = receipt.split("RISK_REJECTED:", 1)[1].strip()
            self.skill_memory.append_heuristic("Risk", f"Rejected: {reason}")
        elif receipt.startswith("HALTED:"):
            reason = receipt.split("HALTED:", 1)[1].strip()
            self.skill_memory.append_heuristic("Regime", f"Halted: {reason}")
        elif receipt.startswith("HALTED_"):
            self.skill_memory.append_heuristic("Regime", receipt)

        return state_dict

    async def run_continuous(self, iterations: int = 3, interval_seconds: int = 60):
        """Runs multiple swarm iterations with configurable interval."""
        logger.info(f"Continuous mode: {iterations} iterations every {interval_seconds}s")
        results = []
        for i in range(iterations):
            logger.info(f"--- Iteration {i + 1}/{iterations} ---")
            res = await self.run_single_iteration()
            results.append(res)
            if i < iterations - 1:
                await asyncio.sleep(interval_seconds)
        return results


async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    bot = CryptoPulseBot(mode="paper", symbol="BTCUSDT")
    res = await bot.run_single_iteration()
    print(f"\nReceipt: {res.get('execution_receipt')}")
    print(f"Working Memory: {res.get('working_memory')}")


if __name__ == "__main__":
    asyncio.run(main())
