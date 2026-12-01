"""CoinGecko & GeckoTerminal MCP Server Module (Read-only market data provider)."""

import logging
from typing import Dict, Any, List
import httpx

logger = logging.getLogger(__name__)

MOCK_PRICES = {
    "bitcoin": 94250.0,
    "ethereum": 3450.0,
    "solana": 195.0,
    "ripple": 0.65,
    "cardano": 0.48,
    "dogecoin": 0.16,
    "polygon-ecosystem-token": 0.71,
    "binancecoin": 620.0,
    "tron": 0.24,
    "chainlink": 18.5,
    "litecoin": 105.0,
    "polkadot": 7.2,
    "avalanche-2": 38.0,
    "bitcoin-cash": 480.0,
    "uniswap": 9.5,
}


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
            "sparkline": "true",
        }

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url, params=params, headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    if data and isinstance(data, list):
                        coin_data = data[0]
                        spark = (coin_data.get("sparkline_in_7d") or {}).get("price") or []
                        return {
                            "status": "SUCCESS",
                            "coin_id": coin_data.get("id"),
                            "symbol": coin_data.get("symbol", "").upper(),
                            "price_usd": float(coin_data.get("current_price", 0.0)),
                            "24h_volume": float(coin_data.get("total_volume", 0.0)),
                            "24h_change_pct": float(coin_data.get("price_change_percentage_24h", 0.0)),
                            "trend": "BULLISH" if coin_data.get("price_change_percentage_24h", 0) > 0 else "BEARISH",
                            "sparkline": [float(p) for p in spark],
                        }
        except Exception as e:
            logger.warning(f"CoinGecko API call failed: {e}. Returning simulated snapshot.")

        # Robust mock data fallback for paper/testing/offline environments
        mock_prices = dict(MOCK_PRICES)
        mock_symbols = {
            "bitcoin": "BTC", "ethereum": "ETH", "solana": "SOL",
            "ripple": "XRP", "cardano": "ADA", "dogecoin": "DOGE",
            "avalanche-2": "AVAX", "polkadot": "DOT", "chainlink": "LINK",
            "polygon-ecosystem-token": "POL",
        }
        target_price = mock_prices.get(coin_id.lower(), 94250.0)

        import math
        base = target_price
        sparkline = []
        for i in range(48):
            wobble = math.sin(i / 5.0) * base * 0.004 + (i % 7 - 3) * base * 0.001
            sparkline.append(round(base + wobble, 8))

        return {
            "status": "SUCCESS_SIMULATED",
            "coin_id": coin_id.lower(),
            "symbol": mock_symbols.get(coin_id.lower(), coin_id.upper()[:3]),
            "price_usd": target_price,
            "24h_volume": 48_500_000_000.0,
            "24h_change_pct": 2.45,
            "trend": "BULLISH",
            "rsi": 62.4,
            "macd_signal": "BULLISH_CROSSOVER",
            "sparkline": sparkline,
        }

    async def fetch_market_history(self, coin_id: str = "bitcoin", days: int = 7) -> Dict[str, Any]:
        """Fetches historical price series for charting (CoinGecko market_chart)."""
        headers = {}
        if self.api_key:
            headers["x-cg-demo-api-key"] = self.api_key

        url = f"{self.base_url}/coins/{coin_id.lower()}/market_chart"
        params = {"vs_currency": "usd", "days": days, "interval": "hourly" if days <= 30 else "daily"}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, params=params, headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    prices = [[int(ts), float(p)] for ts, p in data.get("prices", [])]
                    if prices:
                        return {
                            "status": "SUCCESS",
                            "coin_id": coin_id.lower(),
                            "days": days,
                            "prices": prices,
                        }
        except Exception as e:
            logger.warning(f"CoinGecko market_chart failed for {coin_id}: {e}. Using synthetic series.")

        import math
        base_price = mock_prices.get(coin_id.lower(), 94250.0)
        step_hours = 1 if days <= 30 else 24
        points = min(days * 24, 720) if step_hours == 1 else days
        now_ms = int(__import__("time").time() * 1000)
        prices = []
        for i in range(points):
            ts = now_ms - (points - 1 - i) * step_hours * 3600 * 1000
            drift = (i / max(points, 1)) * base_price * (0.08 if days <= 30 else 0.3)
            wobble = math.sin(i / 9.0) * base_price * 0.02 + (i % 13 - 6) * base_price * 0.004
            prices.append([ts, round(base_price + drift + wobble, 4)])

        return {
            "status": "SUCCESS_SIMULATED",
            "coin_id": coin_id.lower(),
            "days": days,
            "prices": prices,
        }

    async def fetch_ohlcv(
        self, symbol: str = "BTCUSDT", interval: str = "1h", limit: int = 30
    ) -> Dict[str, Any]:
        """Fetch REAL OHLCV candles from the public Binance klines endpoint.

        No synthetic fallback: a missing/failed candle feed must stop the
        strategy, never invent a price series to trade on.
        """
        url = "https://api.binance.com/api/v3/klines"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(
                    url,
                    params={"symbol": symbol.upper(), "interval": interval, "limit": limit},
                )
                if resp.status_code == 200:
                    rows = resp.json()
                    if rows and isinstance(rows, list):
                        return {
                            "status": "SUCCESS",
                            "symbol": symbol.upper(),
                            "interval": interval,
                            "candles": [
                                {
                                    "open_time": int(r[0]),
                                    "open": float(r[1]),
                                    "high": float(r[2]),
                                    "low": float(r[3]),
                                    "close": float(r[4]),
                                    "volume": float(r[5]),
                                }
                                for r in rows
                            ],
                        }
        except Exception as e:
            logger.warning(f"Binance klines failed for {symbol}: {e}")
        return {
            "status": "ERROR",
            "symbol": symbol.upper(),
            "message": "Real OHLCV unavailable — refusing to fabricate a price series",
            "candles": [],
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
