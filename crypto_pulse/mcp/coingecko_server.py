"""CoinGecko & GeckoTerminal MCP Server Module (Read-only market data provider)."""

import logging
from typing import Dict, Any, List
import httpx

logger = logging.getLogger(__name__)


class CoinGeckoMCPServer:
    """Isolated read-only MCP server for CoinGecko & GeckoTerminal DEX market intelligence."""

    def __init__(self, api_key: str = ""):
        self.api_key = api_key
        self.base_url = "https://api.coingecko.com/api/v3"
        self.geckoterminal_base_url = "https://api.geckoterminal.com/api/v2"

    async def fetch_market_snapshot(self, coin_id: str = "bitcoin") -> Dict[str, Any]:
        """Fetches live market snapshot for specified cryptocurrency."""
        headers = {}
        if self.api_key:
            headers["x-cg-demo-api-key"] = self.api_key

        url = f"{self.base_url}/coins/markets"
        params = {
            "vs_currency": "usd",
            "ids": coin_id.lower(),
            "order": "market_cap_desc",
            "sparkline": "false",
        }

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url, params=params, headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    if data and isinstance(data, list):
                        coin_data = data[0]
                        return {
                            "status": "SUCCESS",
                            "coin_id": coin_data.get("id"),
                            "symbol": coin_data.get("symbol", "").upper(),
                            "price_usd": float(coin_data.get("current_price", 0.0)),
                            "24h_volume": float(coin_data.get("total_volume", 0.0)),
                            "24h_change_pct": float(coin_data.get("price_change_percentage_24h", 0.0)),
                            "trend": "BULLISH" if coin_data.get("price_change_percentage_24h", 0) > 0 else "BEARISH",
                        }
        except Exception as e:
            logger.warning(f"CoinGecko API call failed: {e}. Returning simulated snapshot.")

        # Robust mock data fallback for paper/testing/offline environments
        mock_prices = {
            "bitcoin": 94250.0,
            "ethereum": 3450.0,
            "solana": 195.0,
        }
        target_price = mock_prices.get(coin_id.lower(), 94250.0)

        return {
            "status": "SUCCESS_SIMULATED",
            "coin_id": coin_id.lower(),
            "symbol": coin_id.upper()[:3] + "USDT",
            "price_usd": target_price,
            "24h_volume": 48_500_000_000.0,
            "24h_change_pct": 2.45,
            "trend": "BULLISH",
            "rsi": 62.4,
            "macd_signal": "BULLISH_CROSSOVER",
        }

    async def fetch_geckoterminal_new_pools(self, network: str = "solana") -> Dict[str, Any]:
        """Fetches newly created DEX liquidity pools on GeckoTerminal (Solana, Base, ETH, etc.)."""
        url = f"{self.geckoterminal_base_url}/networks/{network}/new_pools"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url)
                if resp.status_code == 200:
                    data = resp.json()

                    pools = data.get("data", [])
                    return {
                        "status": "SUCCESS",
                        "network": network,
                        "pool_count": len(pools),
                        "pools": pools[:10],  # Top 10 new pools
                    }
        except Exception as e:
            logger.warning(f"GeckoTerminal API call failed: {e}")

        # Mock fallback for test environment
        return {
            "status": "SUCCESS_SIMULATED",
            "network": network,
            "pool_count": 3,
            "pools": [
                {"id": "solana_raydium_1", "attributes": {"name": "SOL/USDC", "reserve_in_usd": "1500000"}},
                {"id": "solana_orca_2", "attributes": {"name": "JUP/SOL", "reserve_in_usd": "850000"}},
            ],
        }
