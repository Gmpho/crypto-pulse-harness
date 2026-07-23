"""Real-time WebSocket Market Data Streamer.

Connects to Binance WebSocket API for live price and order book updates.
"""

import asyncio
import json
import logging
from typing import Dict, Any, Callable, Optional, List
from datetime import datetime

logger = logging.getLogger(__name__)


class WebSocketStreamer:
    """Manages WebSocket connections to Binance for real-time market data."""

    BINANCE_WS_BASE = "wss://stream.binance.com:9443/ws"

    def __init__(self, pairs: Optional[List[str]] = None):
        self.pairs = pairs or ["btcusdt", "ethusdt", "solusdt"]
        self._connections: List[asyncio.Task] = []
        self._latest_prices: Dict[str, float] = {}
        self._callbacks: List[Callable] = []
        self._running = False

    def on_price(self, callback: Callable):
        """Register a callback for price updates."""
        self._callbacks.append(callback)

    async def _process_ticker(self, raw: Dict[str, Any]):
        """Processes a ticker message from Binance WebSocket."""
        symbol = raw.get("s", "").lower()
        price = float(raw.get("c", "0"))
        self._latest_prices[symbol] = price
        for cb in self._callbacks:
            try:
                if asyncio.iscoroutinefunction(cb):
                    await cb(symbol, price, raw)
                else:
                    cb(symbol, price, raw)
            except Exception as e:
                logger.error(f"WebSocket callback error: {e}")

    async def _stream_pair(self, pair: str):
        """Maintains WebSocket connection for a single pair with auto-reconnect."""
        stream_name = f"{pair}@ticker"
        url = f"{self.BINANCE_WS_BASE}/{stream_name}"
        while self._running:
            try:
                async with __import__("websockets").connect(url) as ws:
                    logger.info(f"WebSocket connected: {pair}")
                    async for message in ws:
                        data = json.loads(message)
                        await self._process_ticker(data)
            except Exception as e:
                logger.warning(f"WebSocket disconnected ({pair}): {e}. Reconnecting in 5s...")
                await asyncio.sleep(5)

    async def start(self):
        """Starts WebSocket streams for all configured pairs."""
        self._running = True
        self._connections = [
            asyncio.create_task(self._stream_pair(pair)) for pair in self.pairs
        ]
        logger.info(f"WebSocket streamer started for {len(self.pairs)} pairs.")

    async def stop(self):
        """Gracefully stops all WebSocket connections."""
        self._running = False
        for task in self._connections:
            task.cancel()
        await asyncio.gather(*self._connections, return_exceptions=True)
        logger.info("WebSocket streamer stopped.")

    def get_price(self, symbol: str) -> Optional[float]:
        """Gets the latest price for a symbol from the stream cache."""
        return self._latest_prices.get(symbol.lower())

    def get_all_prices(self) -> Dict[str, float]:
        """Returns all cached prices."""
        return dict(self._latest_prices)
