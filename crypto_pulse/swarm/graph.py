"""LangGraph Swarm StateGraph Orchestrator — 5-Node Pipeline.

Topology: RegimeFilter → Strategist → RiskManager → x402Payer → BinanceExec → END
"""

import logging
from typing import Any
from langgraph.graph import StateGraph, END
from crypto_pulse.swarm.state import BotState
from crypto_pulse.swarm.agents import SwarmAgents

logger = logging.getLogger(__name__)


def route_swarm(state: BotState) -> str:
    """Conditional edge router for the 5-node pipeline."""
    if state.is_complete or state.harness.is_kill_switched:
        return END
    valid_nodes = {"RegimeFilter", "Strategist", "RiskManager", "x402Payer", "BinanceExec"}
    return state.next_node if state.next_node in valid_nodes else END


def build_swarm_graph(agents: SwarmAgents) -> Any:
    """Builds and compiles the 5-node LangGraph Swarm."""
    workflow = StateGraph(BotState)

    workflow.add_node("RegimeFilter", agents.regime_filter_agent)
    workflow.add_node("Strategist", agents.strategist_agent)
    workflow.add_node("RiskManager", agents.risk_manager_agent)
    workflow.add_node("x402Payer", agents.x402_payer_agent)
    workflow.add_node("BinanceExec", agents.binance_exec_agent)

    workflow.set_entry_point("RegimeFilter")

    for node in ["RegimeFilter", "Strategist", "RiskManager", "x402Payer", "BinanceExec"]:
        workflow.add_conditional_edges(node, route_swarm)

    app = workflow.compile()
    logger.info("5-Node LangGraph Swarm compiled successfully.")
    return app
