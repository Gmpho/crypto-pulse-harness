"""Backtesting endpoints."""

import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Body
from crypto_pulse.backtest.engine import BacktestEngine
from crypto_pulse.lab.registry import STRATEGY_FACTORIES, STRATEGY_META
from crypto_pulse.config.settings import settings

logger = logging.getLogger(__name__)
router = APIRouter(tags=["backtest"])


@router.get("/backtest/strategies")
async def list_strategies():
    return {"strategies": STRATEGY_META}


@router.post("/backtest/run")
async def run_backtest(
    strategy_id: str = Body(default="ma_crossover"),
    initial_capital: float = Body(default=2.77, ge=1),
    days: int = Body(default=30, ge=7, le=365),
    base_price: float = Body(default=94250.0, ge=1),
    data_source: str = Body(default="market"),
    coin_id: str = Body(default="bitcoin"),
):
    if strategy_id not in STRATEGY_FACTORIES:
        raise HTTPException(status_code=400, detail=f"Unknown strategy: {strategy_id}")
    if data_source not in ("synthetic", "market"):
        raise HTTPException(status_code=400, detail=f"Unknown data_source: {data_source}")

    strategy = STRATEGY_FACTORIES[strategy_id]()
    engine = BacktestEngine(initial_capital_usd=initial_capital, fee_pct=settings.paper_fee_pct)

    if data_source == "market":
        from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer

        cg = CoinGeckoMCPServer(api_key=settings.coingecko_api_key)
        history = await cg.fetch_market_history(coin_id=coin_id, days=days)
        if history.get("status") != "SUCCESS":
            # Never backtest on fabricated candles: a synthetic result presented
            # as market data is worse than an explicit failure.
            raise HTTPException(
                status_code=502,
                detail=(
                    f"Real market history unavailable for {coin_id}; refusing to "
                    "backtest on synthetic data. Retry later or pass "
                    "data_source='synthetic' explicitly."
                ),
            )
        try:
            df = engine.market_prices_to_ohlcv(history.get("prices", []))
        except ValueError as e:
            raise HTTPException(status_code=502, detail=str(e))
    else:
        df = engine.generate_synthetic_ohlcv(days=days, base_price=base_price)

    try:
        result = engine.run_backtest(strategy, df)
    except Exception as e:
        logger.error(f"Backtest failed: {e}")
        raise HTTPException(status_code=500, detail="Backtest execution failed")

    result["data_source"] = data_source
    result["coin_id"] = coin_id if data_source == "market" else None
    result["min_notional_usd"] = settings.paper_min_notional_usd
    result["min_notional_note"] = (
        f"Live Binance spot rejects orders below ${settings.paper_min_notional_usd:.2f} — "
        "backtest trades under this would not fill on a real account."
    )
    return result
