"""CoinGecko MCP Server Module (Read-only market data provider)."""

import logging
from typing import Dict, Any
import httpx


class CoinGeckoMCPServer:
    """Isolated read-only MCP server for CoinGecko market intelligence."""

    def __init__(self, api_key: str = ""):
        self.api_key = api_key
        self.base_url = "https://api.coingecko.com/api/v3"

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
            logging.warning(f"CoinGecko API call failed: {e}. Returning simulated snapshot.")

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
