"""Tests for Regime API MCP Server."""

import pytest
from crypto_pulse.mcp.regime_server import RegimeMCPServer


@pytest.mark.asyncio
async def test_regime_fetch_regime():
    server = RegimeMCPServer()
    res = await server.fetch_regime()
    assert res["status"] in ("SUCCESS", "SUCCESS_SIMULATED")
    assert res["regime"] in ("bull", "bear", "chop", "unknown")
    assert "signals" in res


@pytest.mark.asyncio
async def test_regime_crowd_positioning():
    server = RegimeMCPServer(api_key="test_key")
    res = await server.fetch_crowd_positioning()
    assert res["status"] in ("SUCCESS", "SUCCESS_SIMULATED", "API_KEY_REQUIRED")


@pytest.mark.asyncio
async def test_regime_intelligence_brief_no_key():
    server = RegimeMCPServer()
    res = await server.fetch_intelligence_brief()
    assert res["status"] == "API_KEY_REQUIRED"
