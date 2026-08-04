"""WhaleFeed — real-time whale activity feed for WhaleWatchEngine.

Polls public Binance Futures endpoints (no API key required):
  - /fapi/v1/trades          recent trades, filtered to whale-sized notional
  - /fapi/v1/depth           order book walls (support/resistance)
and ingests the results into a shared WhaleWatchEngine instance so the
whale tracker shows live, moving data instead of a static zero state.
"""

import asyncio
import logging
import time
from typing import Dict, List, Optional

import httpx

from crypto_pulse.devops.whale_watch import (
    OrderBookWall,
    TransferDirection,
    WhaleTransfer,
    WhaleWatchEngine,
)

logger = logging.getLogger(__name__)

BINANCE_FUTURES_BASE = "https://fapi.binance.com"

# CoinGecko id -> Binance Futures symbol
SYMBOL_MAP: Dict[str, str] = {
    "bitcoin": "BTCUSDT",
    "ethereum": "ETHUSDT",
    "solana": "SOLUSDT",
    "ripple": "XRPUSDT",
    "cardano": "ADAUSDT",
    "dogecoin": "DOGEUSDT",
    "avalanche-2": "AVAXUSDT",
    "polkadot": "DOTUSDT",
    "chainlink": "LINKUSDT",
    "polygon-ecosystem-token": "POLUSDT",
    "binancecoin": "BNBUSDT",
    "tron": "TRXUSDT",
    "litecoin": "LTCUSDT",
}

CHAIN = "binance-futures"


class WhaleFeedService:
    """Polls Binance Futures and feeds a WhaleWatchEngine in the background."""

    def __init__(
        self,
        engine: WhaleWatchEngine,
        poll_interval: float = 15.0,
        min_whale_usd: float = 25_000.0,
        max_transfers: int = 500,
    ):
        self.engine = engine
        self.poll_interval = poll_interval
        self.min_whale_usd = min_whale_usd
        self.max_transfers = max_transfers
        self._seen_ids: set[str] = set()
        self._task: Optional[asyncio.Task] = None
        self._closed = False

    def start(self):
        if self._task is None or self._task.done():
            self._closed = False
            self._task = asyncio.create_task(self._run(), name="whale-feed")
            logger.info("WhaleFeed started (poll_interval=%ss)", self.poll_interval)

    def stop(self):
        self._closed = True
        if self._task:
            self._task.cancel()
            self._task = None
        logger.info("WhaleFeed stopped")

    async def _run(self):
        while not self._closed:
            try:
                await self._poll_once()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.warning(f"WhaleFeed poll error: {e}")
            await asyncio.sleep(self.poll_interval)

    async def _poll_once(self):
        symbols = list(SYMBOL_MAP.values())
        async with httpx.AsyncClient(timeout=6.0) as client:
            trades = await asyncio.gather(
                *(self._fetch_trades(client, s) for s in symbols),
                return_exceptions=True,
            )
            depth = await asyncio.gather(
                *(self._fetch_depth(client, s) for s in symbols),
                return_exceptions=True,
            )

        ingested = 0
        for symbol, res in zip(symbols, trades):
            if isinstance(res, Exception):
                continue
            for trade in res:
                if self._ingest_trade(symbol, trade):
                    ingested += 1

        for symbol, res in zip(symbols, depth):
            if isinstance(res, Exception):
                continue
            self._ingest_walls(symbol, res)

        if ingested:
            logger.info(f"WhaleFeed ingested {ingested} new large trade(s)")

        self._prune_seen_ids()
        self.engine.clear_old_data(max_age_seconds=86400.0)

    async def _fetch_trades(self, client: httpx.AsyncClient, symbol: str) -> List[Dict]:
        resp = await client.get(
            f"{BINANCE_FUTURES_BASE}/fapi/v1/trades",
            params={"symbol": symbol, "limit": 1000},
        )
        resp.raise_for_status()
        return resp.json()

    async def _fetch_depth(self, client: httpx.AsyncClient, symbol: str) -> Dict:
        resp = await client.get(
            f"{BINANCE_FUTURES_BASE}/fapi/v1/depth",
            params={"symbol": symbol, "limit": 20},
        )
        resp.raise_for_status()
        return resp.json()

    def _ingest_trade(self, symbol: str, trade: Dict) -> bool:
        trade_id = str(trade.get("id"))
        if trade_id in self._seen_ids:
            return False

        price = float(trade.get("price", 0) or 0)
        qty = float(trade.get("qty", 0) or 0)
        # quoteQty is the notional already; fall back to price*qty for older fields.
        notional = float(trade.get("quoteQty", 0) or 0) or (price * qty)
        if notional < self.min_whale_usd:
            self._seen_ids.add(trade_id)
            return False

        # isBuyerMaker: True -> seller was aggressive (sell), False -> buyer aggressive (buy)
        is_buyer_maker = bool(trade.get("isBuyerMaker", False))
        if is_buyer_maker:
            direction = TransferDirection.EXCHANGE_INFLOW
            from_label = "Market Maker"
            to_label = "Whale (Sell)"
        else:
            direction = TransferDirection.EXCHANGE_OUTFLOW
            from_label = "Whale (Buy)"
            to_label = "Market Maker"

        self._seen_ids.add(trade_id)
        transfer = WhaleTransfer(
            tx_hash=f"{symbol}-{trade_id}",
            token_symbol=symbol.replace("USDT", ""),
            token_address=symbol,
            value_usd=notional,
            from_label=from_label,
            to_label=to_label,
            direction=direction,
            timestamp=float(trade.get("time", 0)) / 1000.0,
            chain=CHAIN,
        )
        self.engine.ingest_transfer(transfer)
        self._prune_transfers()
        return True

    def _ingest_walls(self, symbol: str, depth: Dict):
        try:
            bids = depth.get("bids", [])[:10]
            asks = depth.get("asks", [])[:10]
        except AttributeError:
            return
        base_price = 0.0
        for price_str, qty_str in bids:
            price = float(price_str)
            base_price = price
            size_usd = price * float(qty_str)
            if size_usd >= self.min_whale_usd:
                self.engine.ingest_wall(
                    OrderBookWall(
                        exchange="BinanceFutures",
                        symbol=symbol,
                        side="bid",
                        price=price,
                        size_usd=size_usd,
                        source="depth_stream",
                    )
                )
        for price_str, qty_str in asks:
            price = float(price_str)
            if not base_price:
                base_price = price
            size_usd = price * float(qty_str)
            if size_usd >= self.min_whale_usd:
                self.engine.ingest_wall(
                    OrderBookWall(
                        exchange="BinanceFutures",
                        symbol=symbol,
                        side="ask",
                        price=price,
                        size_usd=size_usd,
                        source="depth_stream",
                    )
                )

    def _prune_transfers(self):
        if len(self.engine._transfers) > self.max_transfers:
            self.engine._transfers = self.engine._transfers[-self.max_transfers:]

    def _prune_seen_ids(self):
        if len(self._seen_ids) > 20_000:
            # Keep recent IDs; old trades are unlikely to repeat on the feed.
            self._seen_ids = set(list(self._seen_ids)[-10_000:])
