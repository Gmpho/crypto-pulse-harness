"""Market data endpoints — prices, open interest, funding rates."""

import asyncio
import logging
import httpx
from fastapi import APIRouter, HTTPException, Query, Depends
from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer
from crypto_pulse.mcp.binance_futures_server import BinanceFuturesMCPServer
from crypto_pulse.config.settings import settings
from crypto_pulse.api.middleware.auth import require_api_key
from crypto_pulse.mqtt import get_mqtt_client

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
            f"{exch}_api_key": creds.api_key,
            f"{exch}_api_secret": creds.secret_key,
        }
        if creds.passphrase:
            config_payload[f"{exch}_passphrase"] = creds.passphrase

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
            f"Credentials for {creds.exchange} stored in plaintext YAML for hummingbot at {target_path}. "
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
    ok = mqtt.publish_command(body.action, body.strategy_name)

    if not ok:
        logger.warning(f"MQTT publish returned False — broker may be unavailable")

    logger.info(f"Arbitrage control: {body.action} for {body.strategy_name} (mqtt_ok={ok})")
    return {
        "status": "SUCCESS" if ok else "DEGRADED",
        "action": body.action,
        "strategy": body.strategy_name,
        "mqtt_published": ok,
        "message": f"Arbitrage engine {body.action} command published.",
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
        "total_amount": 0.1,
        "execution_interval": 10,
        "num_slices": 10,
        "order_fee": 0.001,
    },
    "DataDrivenDMan": {
        "exchange": "binance_paper_trade",
        "trading_pair": "ETH-USDT",
        "bid_spread_pct": 0.005,
        "ask_spread_pct": 0.005,
        "order_amount": 0.01,
        "order_book_depth": 10,
        "reference_price_type": "mid_price",
    },
    "XAMM": {
        "exchange": "binance_paper_trade",
        "trading_pair": "ETH-USDT",
        "bid_spread_pct": 0.005,
        "ask_spread_pct": 0.005,
        "order_amount": 0.01,
    },
    "AroonStrategy": {
        "exchange": "binance_paper_trade",
        "trading_pair": "ETH-USDT",
        "order_amount": 0.01,
        "aroon_period": 25,
        "aroon_threshold": 70,
    },
    "CandleSignal": {
        "exchange": "binance_paper_trade",
        "trading_pair": "ETH-USDT",
        "order_amount": 0.01,
        "lookback_periods": 10,
    },
}

V1_STRATEGIES = ["SmallBudgetTriangularArb", "FundingRateArb", "CrossExchangeArb", "GridTrader"]

SCRIPT_CONF_DIR = os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_conf", "scripts")
SCRIPTS_DIR = os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_scripts")


@router.post("/market/arbitrage/strategy")
async def switch_strategy(body: StrategySwitchInput):
    """Switch the active Hummingbot V2 strategy and restart via MQTT."""
    all_valid = V1_STRATEGIES + list(V2_STRATEGIES.keys())
    if body.strategy_name not in all_valid:
        raise HTTPException(status_code=400, detail=f"Invalid strategy. Choose from: {', '.join(all_valid)}")

    os.makedirs(SCRIPTS_DIR, exist_ok=True)
    os.makedirs(SCRIPT_CONF_DIR, exist_ok=True)

    active_cfg_path = os.path.join(SCRIPTS_DIR, "active_strategy.yml")
    with open(active_cfg_path, "w") as f:
        yaml.dump({"script_file_name": f"{body.strategy_name}.py"}, f, default_flow_style=False)

    if body.strategy_name in V2_STRATEGIES:
        cfg_path = os.path.join(SCRIPT_CONF_DIR, f"{body.strategy_name.lower()}.yml")
        with open(cfg_path, "w") as f:
            yaml.dump({
                "script_file_name": f"{body.strategy_name}.py",
                **V2_STRATEGIES[body.strategy_name],
            }, f, default_flow_style=False)

    # Stop current strategy, then start new one
    mqtt = get_mqtt_client()
    mqtt.publish_command("stop", body.strategy_name)
    await asyncio.sleep(1)
    mqtt.publish_command("start", body.strategy_name)

    logger.info(f"Switched active strategy to {body.strategy_name}")
    return {
        "status": "SUCCESS",
        "strategy": body.strategy_name,
        "message": f"Switched to {body.strategy_name}. Restarting...",
    }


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

    balances = {}
    status = "disconnected"
    active_exchange = None

    for exch in connected_exchanges:
        active_exchange = exch
        status = "connected"
        yml_path = os.path.join(conf_dir, f"{exch}_api_keys.yml")
        try:
            with open(yml_path) as f:
                cfg = yaml.safe_load(f) or {}
            key = cfg.get(f"{exch}_api_key", "")
            secret = cfg.get(f"{exch}_api_secret", "")
            passphrase = cfg.get(f"{exch}_passphrase")

            import hashlib, hmac, time

            if exch == "binance":
                ts = int(time.time() * 1000)
                query = f"timestamp={ts}"
                sig = hmac.new(secret.encode(), query.encode(), hashlib.sha256).hexdigest()
                url = f"https://api.binance.com/api/v3/account?{query}&signature={sig}"
                headers = {"X-MBX-APIKEY": key}
                async with httpx.AsyncClient(timeout=10) as c:
                    r = await c.get(url, headers=headers)
                if r.status_code == 200:
                    data = r.json()
                    status = "connected"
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
                async with httpx.AsyncClient(timeout=10) as c:
                    r = await c.get(f"https://www.okx.com{path}", headers=headers)
                if r.status_code == 200:
                    data = r.json()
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
                async with httpx.AsyncClient(timeout=10) as c:
                    r = await c.get("https://api.bybit.com/v5/account/wallet-balance", headers=headers)
                if r.status_code == 200:
                    data = r.json()
                    for item in data.get("result", {}).get("list", []):
                        for coin in item.get("coin", []):
                            total = float(coin.get("walletBalance", 0))
                            if total > 0:
                                balances[coin["coin"]] = {"free": float(coin.get("availableToWithdraw", 0)), "locked": total - float(coin.get("availableToWithdraw", 0)), "total": total}

        except Exception as e:
            logger.warning(f"Could not fetch live balances for {exch}: {e}")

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

    # Check if hummingbot is running
    running = False
    try:
        import subprocess
        result = subprocess.run(
            ["docker", "ps", "--filter", "name=crypto-pulse-hummingbot", "--format", "{{.Status}}"],
            capture_output=True,
            text=True,
            timeout=3
        )
        running = "Up" in result.stdout
    except Exception:
        pass

    return {
        "status": status,
        "running": running,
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


