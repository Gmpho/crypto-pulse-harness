"""Tests for WebSearchProvider module."""

import pytest
from crypto_pulse.mcp.web_search import WebSearchProvider


@pytest.mark.asyncio
async def test_web_search_provider():
    provider = WebSearchProvider()
    snippets = await provider.search_web("Bitcoin price news 2026")
    assert isinstance(snippets, list)
    assert len(snippets) >= 1
    assert "source" in snippets[0]
    assert "snippet" in snippets[0]
