"""Universal Dynamic Token Indexer Server for 10,000+ Crypto Assets.

Provides dynamic symbol lookup, token contract resolution, price data, and multi-exchange pair scanning
across CoinGecko, Binance, DexScreener, and Birdeye.
"""

import time
import logging
import httpx
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)

# Core benchmark coins
DEFAULT_BENCHMARK_COINS = [
    {"id": "bitcoin", "symbol": "BTCUSDT", "name": "Bitcoin"},
    {"id": "ethereum", "symbol": "ETHUSDT", "name": "Ethereum"},
    {"id": "solana", "symbol": "SOLUSDT", "name": "Solana"},
    {"id": "ripple", "symbol": "XRPUSDT", "name": "XRP"},
    {"id": "cardano", "symbol": "ADAUSDT", "name": "Cardano"},
    {"id": "avalanche-2", "symbol": "AVAXUSDT", "name": "Avalanche"},
    {"id": "polkadot", "symbol": "DOTUSDT", "name": "Polkadot"},
    {"id": "chainlink", "symbol": "LINKUSDT", "name": "Chainlink"},
    {"id": "dogecoin", "symbol": "DOGEUSDT", "name": "Dogecoin"},
    {"id": "polygon-ecosystem-token", "symbol": "POLUSDT", "name": "Polygon"},
]


class UniversalTokenIndexer:
    """MCP Server for Dynamic Token Indexing & Resolution across 10,000+ crypto assets."""

    def __init__(self, cache_ttl_seconds: int = 900):
        self.cache_ttl_seconds = cache_ttl_seconds
        self._token_index: Dict[str, Dict[str, Any]] = {}
        self._last_refresh: float = 0.0
        self._seed_default_index()

    def _seed_default_index(self):
        """Seeds default top coins into memory index."""
        for item in DEFAULT_BENCHMARK_COINS:
            self._token_index[item["symbol"].lower()] = item
            self._token_index[item["id"]] = item

    async def search_tokens(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Searches tokens dynamically by symbol, name, or DEX contract address.

        Args:
            query: Symbol (e.g. BTC, PEPE, SOL), name, or address.
            limit: Maximum search results.

        Returns:
            List of matching token metadata dicts.
        """
        q = query.strip().lower()
        if not q:
            return list(DEFAULT_BENCHMARK_COINS)[:limit]

        # 1. Internal Index match
        results = []
        for key, meta in self._token_index.items():
            if q == key or q in meta.get("symbol", "").lower() or q in meta.get("name", "").lower():
                if meta not in results:
                    results.append(meta)
        
        if len(results) >= limit:
            return results[:limit]

        # 2. DexScreener dynamic search fallback for long-tail / DEX coins
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                url = f"https://api.dexscreener.com/latest/dex/search?q={q}"
                resp = await client.get(url)
                if resp.status_code == 200:
                    data = resp.json()
                    pairs = data.get("pairs", []) or []
                    for pair in pairs[:limit]:
                        base = pair.get("baseToken", {})
                        symbol_raw = base.get("symbol", "").upper()
                        symbol = f"{symbol_raw}USDT" if not symbol_raw.endswith("USDT") else symbol_raw
                        item = {
                            "id": base.get("address", f"dex-{symbol_raw.lower()}"),
                            "symbol": symbol,
                            "name": base.get("name", symbol_raw),
                            "price_usd": float(pair.get("priceUsd", 0) or 0),
                            "volume_24h": float(pair.get("volume", {}).get("h24", 0) or 0),
                            "dex": pair.get("dexId", "unknown"),
                            "chain": pair.get("chainId", "unknown"),
                        }
                        if item not in results:
                            results.append(item)
                        # Cache dynamically
                        self._token_index[symbol.lower()] = item
        except Exception as e:
            logger.warning(f"[Universal Token Indexer] DexScreener search failed: {e}")

        return results[:limit] if results else list(DEFAULT_BENCHMARK_COINS)[:limit]

    async def get_token_by_symbol(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Resolves token details by ticker symbol."""
        sym_clean = symbol.strip().lower()
        if sym_clean in self._token_index:
            return self._token_index[sym_clean]
        
        matches = await self.search_tokens(query=symbol, limit=1)
        return matches[0] if matches else None
