"""Unit tests for Universal Dynamic Token Indexer."""

import pytest
from crypto_pulse.mcp.indexer_server import UniversalTokenIndexer


@pytest.mark.asyncio
async def test_token_indexer_search_default():
    indexer = UniversalTokenIndexer()
    results = await indexer.search_tokens(query="btc", limit=5)
    assert len(results) >= 1
    assert results[0]["symbol"] == "BTCUSDT"


@pytest.mark.asyncio
async def test_token_indexer_get_by_symbol():
    indexer = UniversalTokenIndexer()
    token = await indexer.get_token_by_symbol("SOLUSDT")
    assert token is not None
    assert token["symbol"] == "SOLUSDT"
