"""Market data endpoints — prices, open interest, funding rates."""

import asyncio
import logging
import httpx
from fastapi import APIRouter, HTTPException, Query, Depends
from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer, MOCK_PRICES
from crypto_pulse.mcp.binance_futures_server import BinanceFuturesMCPServer
from crypto_pulse.config.settings import settings
from crypto_pulse.api.middleware.auth import require_api_key
from crypto_pulse.mqtt import get_mqtt_client
from crypto_pulse.api.hummingbot_crypt import encrypt_secret_value, try_decrypt_secret_value

logger = logging.getLogger(__name__)
router = APIRouter(tags=["market"])

TOP_COINS = ["bitcoin", "ethereum", "solana", "ripple", "cardano",
             "dogecoin", "avalanche-2", "polkadot", "chainlink", "polygon-ecosystem-token"]

DEFAULT_PRICE_COINS = ",".join(TOP_COINS)


@router.get("/market/prices")
async def get_market_prices(coins: str = Query(default=DEFAULT_PRICE_COINS, description="Comma-separated coin ids")):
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


_HISTORY_CACHE: dict = {}


@router.get("/market/history")
async def get_market_history(coin: str = Query(default="bitcoin", description="CoinGecko coin id"),
                             days: int = Query(default=7, ge=1, le=90, description="History window in days")):
    cg = CoinGeckoMCPServer(api_key=settings.coingecko_api_key)
    cache_key = f"{coin.lower()}:{days}"
    cached = _HISTORY_CACHE.get(cache_key)
    if cached and (time.time() - cached[0]) < 60:
        return cached[1]
    try:
        data = await cg.fetch_market_history(coin.lower(), days)
    except Exception as e:
        logger.error(f"History fetch failed for {coin}: {e}")
        raise HTTPException(status_code=502, detail=f"History unavailable for {coin}")
    if data.get("prices"):
        _HISTORY_CACHE[cache_key] = (time.time(), data)
    return data


SYMBOL_TO_COIN_ID = {
    "BTC": "bitcoin", "ETH": "ethereum", "SOL": "solana", "XRP": "ripple",
    "ADA": "cardano", "DOGE": "dogecoin", "AVAX": "avalanche-2", "DOT": "polkadot",
    "LINK": "chainlink", "POL": "polygon-ecosystem-token", "BNB": "binancecoin",
    "TRX": "tron", "LTC": "litecoin", "BCH": "bitcoin-cash", "UNI": "uniswap",
}

_PRICE_CACHE: dict = {}
_POLL_CACHE: dict = {}


async def _fetch_asset_usd_prices() -> dict:
    """Returns {SYMBOL: usd_price} for known assets with 60s caching."""
    global _PRICE_CACHE
    if _PRICE_CACHE and (time.time() - _PRICE_CACHE.get("_ts", 0)) < 60:
        return {k: v for k, v in _PRICE_CACHE.items() if k != "_ts"}
    cg = CoinGeckoMCPServer(api_key=settings.coingecko_api_key)
    ids = ",".join(sorted(set(SYMBOL_TO_COIN_ID.values())))
    prices = {}
    try:
        url = "https://api.coingecko.com/api/v3/simple/price"
        params = {"ids": ids, "vs_currencies": "usd"}
        headers = {"x-cg-demo-api-key": settings.coingecko_api_key} if settings.coingecko_api_key else {}
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(url, params=params, headers=headers)
            if resp.status_code == 200:
                data = resp.json()
                for sym, coin_id in SYMBOL_TO_COIN_ID.items():
                    if coin_id in data and data[coin_id].get("usd"):
                        prices[sym] = float(data[coin_id]["usd"])
    except Exception as e:
        logger.warning(f"Simple price fetch failed: {e}. Using fallback prices.")
    for sym, coin_id in SYMBOL_TO_COIN_ID.items():
        prices.setdefault(sym, MOCK_PRICES.get(coin_id, 1.0))
    prices["USDT"] = 1.0
    prices["USDC"] = 1.0
    prices["BUSD"] = 1.0
    prices["FDUSD"] = 1.0
    for sym, coin_id in SYMBOL_TO_COIN_ID.items():
        prices[f"LD{sym}"] = prices.get(sym, 1.0)  # Binance flexible savings wrappers
    for stable in ("USDT", "USDC", "BUSD", "FDUSD"):
        prices[f"LD{stable}"] = 1.0
    _PRICE_CACHE = {**prices, "_ts": time.time()}
    return prices


@router.get("/market/portfolio", dependencies=[Depends(require_api_key)])
async def get_market_portfolio():
    """Returns live exchange balances valued in USD with allocation breakdown."""
    conf_dir = os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_conf", "connectors")
    connected_exchanges = []
    if os.path.isdir(conf_dir):
        for fname in os.listdir(conf_dir):
            if fname.endswith("_api_keys.yml"):
                connected_exchanges.append(fname.replace("_api_keys.yml", ""))

    balances = {}
    for exch in connected_exchanges:
        yml_path = os.path.join(conf_dir, f"{exch}_api_keys.yml")
        try:
            with open(yml_path) as f:
                cfg = yaml.safe_load(f) or {}
            key = try_decrypt_secret_value(cfg.get(f"{exch}_api_key", "") or "")
            secret = try_decrypt_secret_value(cfg.get(f"{exch}_api_secret", "") or "")
            passphrase = try_decrypt_secret_value(cfg.get(f"{exch}_passphrase") or "") if cfg.get(f"{exch}_passphrase") else None

            import hashlib, hmac

            if exch == "binance":
                ts = int(time.time() * 1000)
                query = f"timestamp={ts}"
                sig = hmac.new(secret.encode(), query.encode(), hashlib.sha256).hexdigest()
                url = f"https://api.binance.com/api/v3/account?{query}&signature={sig}"
                headers = {"X-MBX-APIKEY": key}
                async with httpx.AsyncClient(timeout=10) as c:
                    r = await c.get(url, headers=headers)
                if r.status_code == 200:
                    for bal in r.json().get("balances", []):
                        total = float(bal["free"]) + float(bal["locked"])
                        if total > 0:
                            balances[bal["asset"]] = balances.get(bal["asset"], 0.0) + total
            elif exch == "okx":
                ts = str(int(time.time() * 1000))
                path = "/api/v5/account/balance"
                msg = ts + "GET" + path
                sig = base64.b64encode(hmac.new(secret.encode(), msg.encode(), hashlib.sha256).digest()).decode()
                headers = {
                    "OK-ACCESS-KEY": key, "OK-ACCESS-SIGN": sig,
                    "OK-ACCESS-TIMESTAMP": ts, "OK-ACCESS-PASSPHRASE": passphrase or "",
                }
                async with httpx.AsyncClient(timeout=10) as c:
                    r = await c.get(f"https://www.okx.com{path}", headers=headers)
                if r.status_code == 200:
                    for bal in r.json().get("data", [{}])[0].get("details", []):
                        total = float(bal.get("eq", 0))
                        if total > 0:
                            balances[bal["ccy"]] = balances.get(bal["ccy"], 0.0) + total
            elif exch == "bybit":
                ts = str(int(time.time() * 1000))
                msg = ts + key + "5000" + ""
                sig = hmac.new(secret.encode(), msg.encode(), hashlib.sha256).hexdigest()
                headers = {
                    "X-BAPI-API-KEY": key, "X-BAPI-TIMESTAMP": ts,
                    "X-BAPI-SIGN": sig, "X-BAPI-RECV-WINDOW": "5000",
                }
                async with httpx.AsyncClient(timeout=10) as c:
                    r = await c.get("https://api.bybit.com/v5/account/wallet-balance", headers=headers)
                if r.status_code == 200:
                    for item in r.json().get("result", {}).get("list", []):
                        for coin in item.get("coin", []):
                            total = float(coin.get("walletBalance", 0))
                            if total > 0:
                                balances[coin["coin"]] = balances.get(coin["coin"], 0.0) + total
        except Exception as e:
            logger.warning(f"Portfolio fetch failed for {exch}: {e}")

    prices = await _fetch_asset_usd_prices()
    positions = []
    total_value = 0.0
    for sym, amount in balances.items():
        usd_price = prices.get(sym.upper(), 0.0)
        value_usd = amount * usd_price
        if value_usd > 0:
            total_value += value_usd
        positions.append({
            "symbol": sym.upper(),
            "amount": round(amount, 8),
            "price_usd": usd_price,
            "value_usd": round(value_usd, 2),
        })
    positions.sort(key=lambda p: p["value_usd"], reverse=True)
    for p in positions:
        p["pct"] = round((p["value_usd"] / total_value * 100) if total_value else 0.0, 2)

    return {
        "status": "SUCCESS",
        "total_value_usd": round(total_value, 2),
        "asset_count": len(positions),
        "positions": positions,
    }


@router.get("/market/open-interest")
async def get_open_interest(symbol: str = Query(default="BTC", description="Symbol (e.g. BTC, ETH)")):
    cl = BinanceFuturesMCPServer()
    try:
        return await cl.fetch_open_interest(symbol.upper())
    except Exception as e:
        logger.error(f"Open interest fetch failed: {e}")
        raise HTTPException(status_code=502, detail="Open interest data unavailable")


@router.get("/market/funding-rates")
async def get_funding_rates(symbol: str = Query(default="BTC", description="Symbol (e.g. BTC, ETH)")):
    cl = BinanceFuturesMCPServer()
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


def _derive_signal(snapshot: dict) -> dict:
    """Derive AI signal badges for a coin from its market snapshot."""
    change = float(snapshot.get("24h_change_pct", 0) or 0)
    trend = snapshot.get("trend", "NEUTRAL")
    spark = snapshot.get("sparkline") or []

    badges = []

    if abs(change) >= 3.0:
        badges.append({"type": "vol_spike", "label": "Vol Spike", "level": "warning"})
    elif abs(change) >= 1.0:
        badges.append({"type": "vol", "label": "Volatile", "level": "neutral"})

    if trend == "BULLISH":
        badges.append({"type": "regime", "label": "Bullish", "level": "bull"})
    elif trend == "BEARISH":
        badges.append({"type": "regime", "label": "Bearish", "level": "bear"})
    else:
        badges.append({"type": "regime", "label": "Neutral", "level": "neutral"})

    if len(spark) >= 2:
        window = spark[-24:]
        avg = sum(window) / len(window)
        std = (sum((p - avg) ** 2 for p in window) / len(window)) ** 0.5
        volatility_pct = (std / avg * 100) if avg else 0.0
    else:
        volatility_pct = abs(change)

    # Volume-heavy move heuristic for whale activity
    volume = float(snapshot.get("24h_volume", 0) or 0)
    if abs(change) >= 1.5 and volume > 1_000_000_000:
        badges.append({"type": "whale", "label": "Whale Activity", "level": "bull"})

    momentum = 0.8 * change + 0.2 * (3 if trend == "BULLISH" else -3 if trend == "BEARISH" else 0)

    return {
        "coin_id": snapshot.get("coin_id"),
        "symbol": snapshot.get("symbol"),
        "badges": badges,
        "volatility_pct": round(volatility_pct, 2),
        "momentum": round(momentum, 2),
        "score": round(min(100, max(0, 50 + momentum * 3)), 1),
    }


@router.get("/market/signals")
async def get_market_signals():
    """AI signal badges + momentum scores for the watchlist (funding/volatility/regime/whale)."""
    cg = CoinGeckoMCPServer(api_key=settings.coingecko_api_key)
    binance = BinanceFuturesMCPServer()

    snapshots = {}
    for coin_id in TOP_COINS:
        try:
            snapshots[coin_id] = await cg.fetch_market_snapshot(coin_id)
        except Exception as e:
            logger.warning(f"Failed to fetch {coin_id}: {e}")

    funding_by_symbol = {}
    for snapshot in snapshots.values():
        sym = snapshot.get("symbol", "")
        if not sym or sym == "USDT":
            continue
        try:
            fr = await binance.fetch_funding_rates(sym)
            funding_by_symbol[sym] = {
                "avg_rate": fr.get("avg_funding_rate"),
                "bias": fr.get("funding_bias"),
            }
        except Exception as e:
            logger.debug(f"Funding failed for {sym}: {e}")

    signals = {}
    for coin_id, snapshot in snapshots.items():
        sig = _derive_signal(snapshot)
        sym = snapshot.get("symbol", "")
        funding = funding_by_symbol.get(sym)
        if funding and funding.get("bias"):
            sig["funding"] = funding
            sig["badges"].insert(0, {
                "type": "funding",
                "label": f"Fund {funding['bias']}",
                "level": "bull" if funding["bias"] == "BULLISH" else "bear" if funding["bias"] == "BEARISH" else "neutral",
            })
        signals[coin_id] = sig

    return {"signals": signals, "count": len(signals)}


@router.get("/market/triangular-scan")
async def get_triangular_scan(
    capital_usd: float = Query(default=30.0, description="Starting capital micro budget in USD")
):
    from crypto_pulse.strategies.triangular_arbitrage import TriangularArbitrageScanner
    scanner = TriangularArbitrageScanner(starting_capital_usd=capital_usd)

    pairs = ["LTCUSDT", "LTCBTC", "BTCUSDT", "ETHUSDT", "ETHBTC",
             "SOLUSDT", "SOLBTC", "ADAUSDT", "ADABTC", "LINKUSDT", "LINKBTC"]
    prices = {}
    async with httpx.AsyncClient(timeout=10) as client:
        for pair in pairs:
            try:
                r = await client.get(f"https://api.binance.com/api/v3/ticker/bookTicker?symbol={pair}")
                if r.status_code == 200:
                    d = r.json()
                    prices[pair] = {"ask": float(d["askPrice"]), "bid": float(d["bidPrice"])}
            except Exception as e:
                logger.warning(f"Failed to fetch {pair} from Binance: {e}")

    if not prices:
        return {
            "capital_usd": capital_usd,
            "opportunities_found": 0,
            "opportunities": [],
            "warning": "Could not fetch live prices from Binance. Check connectivity.",
        }

    opportunities = scanner.scan_all_triplets(prices=prices, capital_usd=capital_usd)
    return {
        "capital_usd": capital_usd,
        "data_source": "binance_live",
        "opportunities_found": len(opportunities),
        "opportunities": opportunities,
    }


from pydantic import BaseModel
import os
import base64
import time
import yaml
import sqlite3
import pandas as pd
import stat as stat_mod
from typing import Optional

from crypto_pulse.byok.vault import BYOKVault

_vault: BYOKVault | None = None


def _get_vault() -> BYOKVault:
    global _vault
    if _vault is None:
        _vault = BYOKVault(settings.vault_master_key)
    return _vault


class ExchangeCredentialsInput(BaseModel):
    exchange: str
    api_key: str
    secret_key: str
    passphrase: str | None = None
    user_id: str = "default"


class BotControlInput(BaseModel):
    action: str  # "start" or "stop"
    strategy_name: str = "SmallBudgetTriangularArb"


async def _validate_exchange_keys(exchange: str, api_key: str, secret: str, passphrase: str | None = None):
    """Pings the exchange to verify keys are valid before saving."""
    import hashlib
    import hmac
    import time

    if exchange == "binance":
        ts = int(time.time() * 1000)
        query = f"timestamp={ts}"
        sig = hmac.new(secret.encode(), query.encode(), hashlib.sha256).hexdigest()
        url = f"https://api.binance.com/api/v3/account?{query}&signature={sig}"
        headers = {"X-MBX-APIKEY": api_key}
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get(url, headers=headers)
        if r.status_code == 401:
            raise HTTPException(status_code=400, detail="Invalid API keys — Binance rejected the request. Check key, secret, and IP whitelist.")
        if r.status_code != 200:
            raise HTTPException(status_code=400, detail=f"Binance validation failed ({r.status_code}): {r.text}")

    elif exchange == "okx":
        ts = str(int(time.time() * 1000))
        method = "GET"
        path = "/api/v5/account/balance"
        msg = ts + method + path
        sig = base64.b64encode(hmac.new(secret.encode(), msg.encode(), hashlib.sha256).digest()).decode()
        headers = {
            "OK-ACCESS-KEY": api_key,
            "OK-ACCESS-SIGN": sig,
            "OK-ACCESS-TIMESTAMP": ts,
            "OK-ACCESS-PASSPHRASE": passphrase or "",
        }
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get(f"https://www.okx.com{path}", headers=headers)
        if r.status_code != 200:
            raise HTTPException(status_code=400, detail=f"OKX validation failed ({r.status_code}): check keys and passphrase")

    elif exchange == "bybit":
        ts = str(int(time.time() * 1000))
        msg = ts + api_key + "5000" + ""
        sig = hmac.new(secret.encode(), msg.encode(), hashlib.sha256).hexdigest()
        headers = {
            "X-BAPI-API-KEY": api_key,
            "X-BAPI-TIMESTAMP": ts,
            "X-BAPI-SIGN": sig,
            "X-BAPI-RECV-WINDOW": "5000",
        }
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get("https://api.bybit.com/v5/account/wallet-balance", headers=headers)
        if r.status_code != 200:
            raise HTTPException(status_code=400, detail=f"Bybit validation failed ({r.status_code}): check keys")

    elif exchange == "hyperliquid":
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.post("https://api.hyperliquid.xyz/info", json={"type": "allMids"})
        if r.status_code != 200:
            raise HTTPException(status_code=400, detail="Hyperliquid endpoint unreachable")
        logger.info("Hyperlinked validated (public info endpoint — no API key needed)")

    else:
        raise HTTPException(status_code=400, detail=f"Unsupported exchange: {exchange}")


@router.post("/market/arbitrage/connect", dependencies=[Depends(require_api_key)])
async def connect_exchange_gui(creds: ExchangeCredentialsInput):
    """GUI endpoint with live key validation before saving."""
    try:
        await _validate_exchange_keys(creds.exchange, creds.api_key, creds.secret_key, creds.passphrase)

        conf_dir = os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_conf", "connectors")
        os.makedirs(conf_dir, exist_ok=True)
        exch = creds.exchange.lower()
        target_path = os.path.join(conf_dir, f"{exch}_api_keys.yml")

        config_payload = {
            "connector": exch,
            f"{exch}_api_key": encrypt_secret_value(creds.api_key),
            f"{exch}_api_secret": encrypt_secret_value(creds.secret_key),
        }
        if creds.passphrase:
            config_payload[f"{exch}_passphrase"] = encrypt_secret_value(creds.passphrase)

        vault = _get_vault()
        vault.store_user_credentials(creds.user_id, {
            "exchange": exch,
            f"{exch}_api_key": creds.api_key,
            f"{exch}_secret_key": creds.secret_key,
        })

        with open(target_path, "w") as f:
            yaml.dump(config_payload, f, default_flow_style=False)
        os.chmod(target_path, stat_mod.S_IRUSR | stat_mod.S_IWUSR)

        logger.warning(
            f"Credentials for {creds.exchange} stored in Hummingbot-encrypted YAML at {target_path}. "
            f"Encrypted copy held in BYOK vault for user {creds.user_id}."
        )
        logger.info(f"Mounted exchange credentials for {creds.exchange} at {target_path}")

        return {"status": "SUCCESS", "message": f"Successfully linked {creds.exchange} API credentials!"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to mount credentials: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to write credentials: {str(e)}")


@router.get("/market/arbitrage/connectors")
async def get_connected_exchanges():
    """List all currently mounted exchange API key files."""
    conf_dir = os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_conf", "connectors")
    if not os.path.exists(conf_dir):
        return {"status": "SUCCESS", "connected_exchanges": [], "count": 0}

    connected = []
    try:
        for f in os.listdir(conf_dir):
            if f.endswith("_api_keys.yml"):
                exch_name = f.replace("_api_keys.yml", "")
                connected.append(exch_name)
        return {"status": "SUCCESS", "connected_exchanges": sorted(connected), "count": len(connected)}
    except Exception as e:
        logger.error(f"Failed to list connector files: {e}")
        return {"status": "ERROR", "connected_exchanges": [], "count": 0, "error": str(e)}


@router.get("/market/exchange-prices")
async def get_exchange_prices(symbol: str = Query(default="BTCUSDT", description="Trading pair e.g. BTCUSDT")):
    """Fetch ticker prices from major exchanges for comparison."""
    results: list[dict] = []

    # Binance spot ticker
    try:
        async with httpx.AsyncClient() as c:
            r = await c.get(f"https://api.binance.com/api/v3/ticker/bookTicker?symbol={symbol.upper()}")
            if r.status_code == 200:
                d = r.json()
                results.append({
                    "exchange": "Binance",
                    "symbol": symbol.upper(),
                    "bid": float(d["bidPrice"]),
                    "ask": float(d["askPrice"]),
                    "spread_pct": round((float(d["askPrice"]) - float(d["bidPrice"])) / float(d["bidPrice"]) * 100, 4),
                    "volume_24h": 0,
                })
    except Exception as e:
        logger.warning(f"Binance spot ticker failed: {e}")

    # Binance 24hr ticker for volume
    try:
        async with httpx.AsyncClient() as c:
            r = await c.get(f"https://api.binance.com/api/v3/ticker/24hr?symbol={symbol.upper()}")
            if r.status_code == 200:
                d = r.json()
                for item in results:
                    if item["exchange"] == "Binance":
                        item["volume_24h"] = float(d.get("quoteVolume", 0))
    except Exception as e:
        logger.warning(f"Binance 24hr ticker failed: {e}")

    # Bybit spot ticker
    try:
        async with httpx.AsyncClient() as c:
            r = await c.get(f"https://api.bybit.com/v5/market/tickers?category=spot&symbol={symbol.upper()}")
            if r.status_code == 200:
                data = r.json()
                if data.get("retCode") == 0 and data["result"]["list"]:
                    t = data["result"]["list"][0]
                    results.append({
                        "exchange": "Bybit",
                        "symbol": symbol.upper(),
                        "bid": float(t["bid1Price"]),
                        "ask": float(t["ask1Price"]),
                        "spread_pct": round((float(t["ask1Price"]) - float(t["bid1Price"])) / float(t["bid1Price"]) * 100, 4),
                        "volume_24h": float(t.get("turnover24h", 0)),
                    })
    except Exception as e:
        logger.warning(f"Bybit ticker failed: {e}")

    # OKX spot ticker
    try:
        async with httpx.AsyncClient() as c:
            r = await c.get(f"https://www.okx.com/api/v5/market/ticker?instId={symbol.upper()}")
            if r.status_code == 200:
                data = r.json()
                if data.get("code") == "0" and data["data"]:
                    t = data["data"][0]
                    results.append({
                        "exchange": "OKX",
                        "symbol": symbol.upper(),
                        "bid": float(t["bidPx"]),
                        "ask": float(t["askPx"]),
                        "spread_pct": round((float(t["askPx"]) - float(t["bidPx"])) / float(t["bidPx"]) * 100, 4),
                        "volume_24h": float(t.get("volCcy24h", 0)),
                    })
    except Exception as e:
        logger.warning(f"OKX ticker failed: {e}")

    return {"prices": results, "count": len(results)}


@router.post("/market/arbitrage/control")
async def control_arbitrage_bot(body: BotControlInput):
    """Start/stop the Hummingbot engine via MQTT."""
    if body.action not in ["start", "stop"]:
        raise HTTPException(status_code=400, detail="Action must be 'start' or 'stop'")

    mqtt = get_mqtt_client()
    result = await mqtt.send_command(body.action, strategy_name=body.strategy_name)

    ok = result.get("ok", False)
    if not ok:
        logger.warning(f"MQTT command returned failure: {result.get('msg')}")

    logger.info(f"Arbitrage control: {body.action} for {body.strategy_name} (ok={ok}, msg={result.get('msg')})")
    return {
        "status": "SUCCESS" if ok else "DEGRADED",
        "action": body.action,
        "strategy": body.strategy_name,
        "mqtt_published": ok,
        "message": result.get("msg") or f"Arbitrage engine {body.action} command published.",
    }


class StrategySwitchInput(BaseModel):
    strategy_name: str


V2_STRATEGIES = {
    "CLOBMarketMaking": {
        "exchange": "binance_paper_trade",
        "trading_pair": "ETH-USDT",
        "bid_spread_pct": 0.005,
        "ask_spread_pct": 0.005,
        "order_amount": 0.01,
        "levels": 3,
    },
    "TWAPExecution": {
        "exchange": "binance_paper_trade",
        "trading_pair": "ETH-USDT",
        "side": "sell",
        "total_quantity": 0.1,
        "slices": 10,
        "interval_seconds": 10,
    },
    "DataDrivenDMan": {
        "exchange": "binance_paper_trade",
        "trading_pair": "ETH-USDT",
        "order_amount": 0.01,
        "base_spread": 0.003,
        "imbalance_threshold": 0.2,
    },
    "XAMM": {
        "primary_exchange": "binance_paper_trade",
        "secondary_exchange": "kucoin_paper_trade",
        "trading_pair": "ETH-USDT",
        "order_amount": 0.01,
        "min_spread": 0.002,
        "skew_threshold": 0.001,
    },
    "AroonStrategy": {
        "exchange": "binance_paper_trade",
        "trading_pair": "ETH-USDT",
        "order_amount": 0.01,
        "aroon_period": 25,
        "threshold": 70,
    },
    "CandleSignalStrategy": {
        "exchange": "binance_paper_trade",
        "trading_pair": "ETH-USDT",
        "order_amount": 0.01,
        "lookback_candles": 10,
        "bull_threshold": 0.02,
        "bear_threshold": 0.02,
    },
    "GridTrader": {
        "exchange": "binance_paper_trade",
        "trading_pair": "ETH-USDT",
        "grid_levels": 5,
        "grid_spread_pct": 0.01,
        "order_per_grid": 0.01,
    },
}

V1_STRATEGIES = ["SmallBudgetTriangularArb", "FundingRateArb", "CrossExchangeArb"]

# Map frontend/API strategy name -> actual script file stem in hummingbot_scripts/.
STRATEGY_SCRIPTS = {
    "CLOBMarketMaking": "CLOBMarketMaking",
    "TWAPExecution": "TWAPExecution",
    "DataDrivenDMan": "DataDrivenDMan",
    "XAMM": "XAMM",
    "AroonStrategy": "AroonStrategy",
    "CandleSignal": "CandleSignalStrategy",
    "SmallBudgetTriangularArb": "SmallBudgetTriangularArb",
    "FundingRateArb": "FundingRateArb",
    "CrossExchangeArb": "CrossExchangeArb",
    "GridTrader": "GridTrader",
}

SCRIPT_CONF_DIR = os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_conf", "scripts")
SCRIPTS_DIR = os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_scripts")


@router.post("/market/arbitrage/strategy")
async def switch_strategy(body: StrategySwitchInput):
    """Switch the active Hummingbot V2 strategy and restart via MQTT."""
    # Normalize frontend/API names to canonical V2_STRATEGIES keys (e.g. CandleSignal -> CandleSignalStrategy).
    strategy_name = STRATEGY_SCRIPTS.get(body.strategy_name, body.strategy_name)
    all_valid = V1_STRATEGIES + list(V2_STRATEGIES.keys())
    if strategy_name not in all_valid:
        raise HTTPException(status_code=400, detail=f"Invalid strategy. Choose from: {', '.join(all_valid)}")

    script_stem = STRATEGY_SCRIPTS.get(strategy_name, strategy_name)
    script_file = f"{script_stem}.py"
    conf_file = f"{script_stem.lower()}.yml"

    os.makedirs(SCRIPTS_DIR, exist_ok=True)
    os.makedirs(SCRIPT_CONF_DIR, exist_ok=True)

    active_cfg_path = os.path.join(SCRIPTS_DIR, "active_strategy.yml")
    with open(active_cfg_path, "w") as f:
        yaml.dump({"script_file_name": script_file}, f, default_flow_style=False)

    cfg_path = os.path.join(SCRIPT_CONF_DIR, conf_file)
    with open(cfg_path, "w") as f:
        config_data = {"script_file_name": script_file}
        if strategy_name in V2_STRATEGIES:
            config_data.update(V2_STRATEGIES[strategy_name])
        yaml.dump(config_data, f, default_flow_style=False)

    # Stop current strategy, then start new one via the MQTT bridge RPC.
    mqtt = get_mqtt_client()
    stop_res = await mqtt.send_command("stop", strategy_name=strategy_name, timeout=30)
    await asyncio.sleep(2)
    start_res = await mqtt.send_command("start", strategy_name=strategy_name,
                                        conf=conf_file, timeout=90)

    # The fork's start bridge returns 200 even when the strategy fails to load
    # (start_check swallows errors), so verify via a follow-up status command.
    ok = False
    detail = start_res.get("msg") or stop_res.get("msg") or ""
    await asyncio.sleep(3)
    status_res = await mqtt.send_command("status", strategy_name=strategy_name, timeout=30)
    status_ok = status_res.get("ok", False)
    running_msg = (status_res.get("msg") or "").strip()
    if status_ok:
        ok = True
    else:
        detail = running_msg or detail or "Strategy did not start (no strategy is running)."
        logger.warning(f"Strategy {strategy_name} reported success but status check failed: {running_msg}")
    logger.info(f"Switched active strategy to {strategy_name} "
                f"(stop_status={stop_res.get('status')}, start_status={start_res.get('status')}, "
                f"verify_status={status_res.get('status')})")
    return {
        "status": "SUCCESS" if ok else "FAILED",
        "strategy": strategy_name,
        "message": f"Switched to {strategy_name}." if ok else f"Failed to start {strategy_name}.",
        "detail": detail[:500] if detail else None,
    }


_MQTT_STATUS_CACHE: dict = {}


async def _mqtt_running_check() -> bool:
    """Query the MQTT status bridge, caching the result briefly so the
    status endpoint isn't blocked on a full round-trip on every poll."""
    now = time.time()
    cached = _MQTT_STATUS_CACHE.get("running")
    if cached and (now - cached[0]) < 8:
        return cached[1]
    try:
        mqtt = get_mqtt_client()
        mqtt_status = await mqtt.send_command("status", strategy_name="", timeout=8)
        result = bool(mqtt_status.get("ok", False))
        _MQTT_STATUS_CACHE["running"] = (time.time(), result)
        return result
    except Exception as e:
        logger.warning(f"MQTT status check failed: {e}")
        return False


_BALANCE_CACHE: dict = {}
_BALANCE_CACHE_TTL = 30.0


async def _fetch_exchange_balances(conf_dir: str, exchanges: list) -> tuple[dict, str]:
    """Fetch live balances from all connected exchanges.

    Runs the per-exchange calls concurrently and caches the result for
    ``_BALANCE_CACHE_TTL`` seconds so the frequently-polled status endpoint
    doesn't hit external exchange APIs on every request.
    """
    cache_key = ",".join(sorted(exchanges))
    now = time.time()
    cached = _BALANCE_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _BALANCE_CACHE_TTL:
        return cached[1], "connected" if cached[1] else "disconnected"

    if not exchanges:
        return {}, "disconnected"

    import hashlib, hmac, base64

    async def fetch_one(exch: str) -> tuple[dict, bool]:
        balances: dict = {}
        ok = False
        yml_path = os.path.join(conf_dir, f"{exch}_api_keys.yml")
        try:
            with open(yml_path) as f:
                cfg = yaml.safe_load(f) or {}
            key = try_decrypt_secret_value(cfg.get(f"{exch}_api_key", "") or "")
            secret = try_decrypt_secret_value(cfg.get(f"{exch}_api_secret", "") or "")
            passphrase = try_decrypt_secret_value(cfg.get(f"{exch}_passphrase") or "") if cfg.get(f"{exch}_passphrase") else None

            if exch == "binance":
                ts = int(time.time() * 1000)
                query = f"timestamp={ts}"
                sig = hmac.new(secret.encode(), query.encode(), hashlib.sha256).hexdigest()
                url = f"https://api.binance.com/api/v3/account?{query}&signature={sig}"
                headers = {"X-MBX-APIKEY": key}
                async with httpx.AsyncClient(timeout=6) as c:
                    r = await c.get(url, headers=headers)
                if r.status_code == 200:
                    data = r.json()
                    ok = True
                    for bal in data.get("balances", []):
                        free = float(bal["free"])
                        locked = float(bal["locked"])
                        total = free + locked
                        if total > 0:
                            balances[bal["asset"]] = {"free": free, "locked": locked, "total": total}

            elif exch == "okx":
                ts = str(int(time.time() * 1000))
                method = "GET"
                path = "/api/v5/account/balance"
                msg = ts + method + path
                sig = base64.b64encode(hmac.new(secret.encode(), msg.encode(), hashlib.sha256).digest()).decode()
                headers = {
                    "OK-ACCESS-KEY": key, "OK-ACCESS-SIGN": sig,
                    "OK-ACCESS-TIMESTAMP": ts, "OK-ACCESS-PASSPHRASE": passphrase or "",
                }
                async with httpx.AsyncClient(timeout=6) as c:
                    r = await c.get(f"https://www.okx.com{path}", headers=headers)
                if r.status_code == 200:
                    data = r.json()
                    ok = True
                    for bal in data.get("data", [{}])[0].get("details", []):
                        total = float(bal.get("eq", 0))
                        if total > 0:
                            balances[bal["ccy"]] = {"free": total, "locked": 0, "total": total}

            elif exch == "bybit":
                ts = str(int(time.time() * 1000))
                msg = ts + key + "5000" + ""
                sig = hmac.new(secret.encode(), msg.encode(), hashlib.sha256).hexdigest()
                headers = {
                    "X-BAPI-API-KEY": key, "X-BAPI-TIMESTAMP": ts,
                    "X-BAPI-SIGN": sig, "X-BAPI-RECV-WINDOW": "5000",
                }
                async with httpx.AsyncClient(timeout=6) as c:
                    r = await c.get("https://api.bybit.com/v5/account/wallet-balance", headers=headers)
                if r.status_code == 200:
                    data = r.json()
                    ok = True
                    for item in data.get("result", {}).get("list", []):
                        for coin in item.get("coin", []):
                            total = float(coin.get("walletBalance", 0))
                            if total > 0:
                                balances[coin["coin"]] = {"free": float(coin.get("availableToWithdraw", 0)), "locked": total - float(coin.get("availableToWithdraw", 0)), "total": total}

        except Exception as e:
            logger.warning(f"Could not fetch live balances for {exch}: {e}")
        return balances, ok

    results = await asyncio.gather(*(fetch_one(exch) for exch in exchanges), return_exceptions=True)
    merged: dict = {}
    any_ok = False
    for res in results:
        if isinstance(res, Exception):
            logger.warning(f"Exchange balance fetch failed: {res}")
            continue
        balances, ok = res
        any_ok = any_ok or ok
        merged.update(balances)

    _BALANCE_CACHE[cache_key] = (now, merged)
    return merged, "connected" if any_ok else "disconnected"


@router.get("/market/arbitrage/status")
async def get_arbitrage_status():
    """Returns exchange connection status, saved keys, and live balances."""
    conf_dir = os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_conf", "connectors")
    connected_exchanges = []
    if os.path.isdir(conf_dir):
        for fname in os.listdir(conf_dir):
            if fname.endswith("_api_keys.yml"):
                exch = fname.replace("_api_keys.yml", "")
                connected_exchanges.append(exch)

    vault = _get_vault()
    vault_has_keys = vault.has_user("default")
    saved_creds = vault.get_user_credentials("default") if vault_has_keys else None

    balances, status = await _fetch_exchange_balances(conf_dir, connected_exchanges)
    active_exchange = connected_exchanges[0] if connected_exchanges else None

    active_strategy = None
    active_cfg_path = os.path.join(SCRIPTS_DIR, "active_strategy.yml")
    try:
        with open(active_cfg_path) as f:
            active_data = yaml.safe_load(f) or {}
        script_file = active_data.get("script_file_name", "")
        if script_file:
            active_strategy = script_file.replace(".py", "")
    except Exception:
        pass

    # Detect the live Hummingbot strategy from its log file, and whether it is
    # running, via the Docker Engine API socket (no docker CLI needed).
    running = False
    container_running = False
    try:
        transport = httpx.HTTPTransport(uds="/var/run/docker.sock")
        with httpx.Client(transport=transport, timeout=3) as c:
            r = c.get("http://docker/containers/crypto-pulse-hummingbot/json")
            if r.status_code == 200:
                container_running = bool(r.json().get("State", {}).get("Running"))
    except Exception as e:
        logger.warning(f"Docker socket unavailable, falling back to log check: {e}")

    # Authoritative running check: query the MQTT status bridge. It returns
    # ERROR ("No strategy is currently running!") when no strategy is active.
    running = None
    if container_running:
        running = await _mqtt_running_check()

    hb_logs_dir = os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_logs")
    try:
        if os.path.isdir(hb_logs_dir):
            candidates = []
            now = time.time()
            for fname in os.listdir(hb_logs_dir):
                if fname.startswith("logs_") and fname.endswith(".log"):
                    path = os.path.join(hb_logs_dir, fname)
                    mtime = os.path.getmtime(path)
                    candidates.append((mtime, fname, path))
            if candidates:
                latest = max(candidates, key=lambda c: c[0])
                mtime, fname, _ = latest
                if running is None:
                    running = (now - mtime) < 90
                stem = fname[len("logs_"):-len(".log")]
                if stem and stem != "hummingbot":
                    norm = lambda s: s.replace("_", "").replace("-", "").lower()
                    stem_aliases = {"smallbudgetarb": "SmallBudgetTriangularArb"}
                    active_strategy = stem_aliases.get(norm(stem)) or next(
                        (s for s in V1_STRATEGIES + list(V2_STRATEGIES.keys())
                         if norm(s) == norm(stem)),
                        stem.replace("_", "").title(),
                    )
    except Exception as e:
        logger.warning(f"Could not inspect hummingbot logs: {e}")

    return {
        "status": status,
        "running": bool(running),
        "active_strategy": active_strategy,
        "active_exchange": active_exchange,
        "connected_exchanges": connected_exchanges,
        "vault_has_keys": vault_has_keys,
        "balances": balances,
    }


@router.get("/market/arbitrage/history-summary")
async def get_arbitrage_history_summary():
    """Returns summary stats of executed arbitrage trade loops."""
    log_dir = os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_logs")
    log_file = os.path.join(log_dir, "logs_small_budget_arb.log")

    if not os.path.exists(log_file):
        return {
            "status": "INITIALIZING",
            "total_executed_loops": 0,
            "accumulated_net_gains_usd": 0.0,
            "recent_events": [],
        }

    try:
        recent_events = []
        gains = 0.0
        with open(log_file, "r") as f:
            lines = f.readlines()
            for line in lines:
                if "OPPORTUNITY:" in line or "OrderFilledEvent" in line or "CompletedEvent" in line:
                    recent_events.append(line.strip())
                if "PROFIT:" in line or "GAIN:" in line or "net_gain" in line:
                    parts = line.replace("=", " ").replace(":", " ").split()
                    for i, p in enumerate(parts):
                        try:
                            val = float(p.replace("$", "").replace("USD", ""))
                            if 0.001 < val < 1000:
                                gains += val
                                break
                        except ValueError:
                            continue

        loop_count = len([e for e in recent_events if "CompletedEvent" in e]) or len(recent_events) // 3
        return {
            "status": "ACTIVE",
            "total_executed_loops": loop_count,
            "accumulated_net_gains_usd": round(gains or 0.0, 4),
            "recent_events": recent_events[-10:],
        }
    except Exception as e:
        logger.error(f"Failed to read trade logs: {e}")
        return {"status": "ERROR", "error": str(e), "total_executed_loops": 0, "accumulated_net_gains_usd": 0.0}


