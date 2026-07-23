"""Market data endpoints — prices, open interest, funding rates."""

import logging
from fastapi import APIRouter, HTTPException, Query
from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer
from crypto_pulse.mcp.coinglass_server import CoinGlassMCPServer
from crypto_pulse.config.settings import settings

logger = logging.getLogger(__name__)
router = APIRouter(tags=["market"])

TOP_COINS = ["bitcoin", "ethereum", "solana", "ripple", "cardano",
             "dogecoin", "avalanche-2", "polkadot", "chainlink", "polygon"]


@router.get("/market/prices")
async def get_market_prices(coins: str = Query(default="bitcoin,ethereum,solana", description="Comma-separated coin ids")):
    cg = CoinGeckoMCPServer(api_key=settings.coingecko_api_key)
    coin_ids = [c.strip() for c in coins.split(",") if c.strip()]
    results = {}
    for coin_id in coin_ids:
        try:
            results[coin_id] = await cg.fetch_market_snapshot(coin_id)
        except Exception as e:
            logger.warning(f"Failed to fetch {coin_id}: {e}")
            results[coin_id] = {"status": "ERROR", "coin_id": coin_id, "error": str(e)}
    return {"coins": results, "count": len(results)}


@router.get("/market/snapshot/{coin_id}")
async def get_coin_snapshot(coin_id: str):
    cg = CoinGeckoMCPServer(api_key=settings.coingecko_api_key)
    try:
        return await cg.fetch_market_snapshot(coin_id)
    except Exception as e:
        logger.error(f"Snapshot fetch failed for {coin_id}: {e}")
        raise HTTPException(status_code=502, detail=f"Snapshot unavailable for {coin_id}")


@router.get("/market/open-interest")
async def get_open_interest(symbol: str = Query(default="BTC", description="Symbol (e.g. BTC, ETH)")):
    cl = CoinGlassMCPServer(api_key=settings.coinglass_api_key)
    try:
        return await cl.fetch_open_interest(symbol.upper())
    except Exception as e:
        logger.error(f"Open interest fetch failed: {e}")
        raise HTTPException(status_code=502, detail="Open interest data unavailable")


@router.get("/market/funding-rates")
async def get_funding_rates(symbol: str = Query(default="BTC", description="Symbol (e.g. BTC, ETH)")):
    cl = CoinGlassMCPServer(api_key=settings.coinglass_api_key)
    try:
        return await cl.fetch_funding_rates(symbol.upper())
    except Exception as e:
        logger.error(f"Funding rates fetch failed: {e}")
        raise HTTPException(status_code=502, detail="Funding rate data unavailable")


@router.get("/market/top-coins")
async def get_top_coins():
    cg = CoinGeckoMCPServer(api_key=settings.coingecko_api_key)
    results = {}
    for coin_id in TOP_COINS:
        try:
            results[coin_id] = await cg.fetch_market_snapshot(coin_id)
        except Exception as e:
            logger.warning(f"Failed to fetch {coin_id}: {e}")
    return {"coins": results, "count": len(results)}
