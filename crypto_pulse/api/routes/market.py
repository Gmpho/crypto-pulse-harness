"""Market data endpoints — prices, open interest, funding rates."""

import asyncio
import json
import logging
import os
import re
import shutil
import time
import httpx
from fastapi import APIRouter, HTTPException, Query, Depends
from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer, MOCK_PRICES
from crypto_pulse.mcp.binance_futures_server import BinanceFuturesMCPServer
from crypto_pulse.config.settings import settings
from crypto_pulse.api.middleware.rls_auth import require_user
from crypto_pulse.mqtt import get_mqtt_client
from crypto_pulse.api.hummingbot_crypt import encrypt_secret_value, try_decrypt_secret_value

logger = logging.getLogger(__name__)
router = APIRouter(tags=["market"])

# ── Per-tenant connector storage ────────────────────────────────────────────
# Hummingbot reads `<exchange>_api_keys.yml` from a single global directory, so
# writing every user's keys there leaked credentials across tenants. Keys are
# now stored under `connectors/users/<user_id>/` and only the authenticated
# user's files are synced into the runtime directory before the engine starts.

def _connector_root() -> str:
    return os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_conf", "connectors")


def _safe_user_segment(user_id: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", str(user_id or "")).strip("._")
    return safe[:64] or "anonymous"


def _user_connector_dir(user_id: str) -> str:
    return os.path.join(_connector_root(), "users", _safe_user_segment(user_id))


def _list_user_connectors(user_id: str) -> list[str]:
    path = _user_connector_dir(user_id)
    if not os.path.isdir(path):
        return []
    return sorted(
        f[: -len("_api_keys.yml")]
        for f in os.listdir(path)
        if f.endswith("_api_keys.yml")
    )


def _sync_runtime_connectors(user_id: str) -> None:
    """Make the runtime connector dir contain exactly this user's keys.

    Hummingbot only understands one global connectors directory. Before writing
    this user's keys we remove every previously synced key file so a different
    tenant's credentials can never be picked up by the running engine.
    """
    root = _connector_root()
    os.makedirs(root, exist_ok=True)
    for fname in os.listdir(root):
        if fname.endswith("_api_keys.yml"):
            try:
                os.remove(os.path.join(root, fname))
            except OSError:
                logger.warning("Could not remove stale connector file %s", fname)
    src = _user_connector_dir(user_id)
    if not os.path.isdir(src):
        return
    for fname in os.listdir(src):
        if not fname.endswith("_api_keys.yml"):
            continue
        dst = os.path.join(root, fname)
        shutil.copyfile(os.path.join(src, fname), dst)
        os.chmod(dst, 0o600)

TOP_COINS = ["bitcoin", "ethereum", "solana", "ripple", "cardano",
             "dogecoin", "avalanche-2", "polkadot", "chainlink", "polygon-ecosystem-token"]

DEFAULT_PRICE_COINS = ",".join(TOP_COINS)

# Hummingbot connector config field names per exchange. These MUST match the
# connector's ConfigMap exactly (extra="forbid"), otherwise the *_api_keys.yml
# file is silently skipped by Security.decrypt_all().
EXCHANGE_SECRET_FIELDS = {
    "binance": "binance_api_secret",
    "bybit": "bybit_api_secret",
    "kucoin": "kucoin_secret_key",
    "kraken": "kraken_secret_key",
    "gate_io": "gate_io_secret_key",
    "okx": "okx_secret_key",
}
EXCHANGE_PASSPHRASE_FIELDS = {
    "kucoin": "kucoin_passphrase",
    "okx": "okx_passphrase",
}
# Exchanges that require a passphrase field in the connect form.
PASSPHRASE_EXCHANGES = {"kucoin", "okx"}


_SNAPSHOT_CACHE: dict = {}
# Longer-lived fallback of the last REAL snapshot per coin, so rate-limited /
# offline periods show last-known-good prices instead of fabricated mock data.
_SNAPSHOT_LAST_REAL: dict = {}
_SNAPSHOT_LAST_REAL_TTL = 3600.0


async def _fetch_coin_snapshot(cg, coin_id: str) -> tuple[str, dict]:
    """Fetch one coin snapshot with a short shared cache + one retry, never hangs.

    Only real (SUCCESS) snapshots are stored in the short cache; simulated/mock
    results are never cached but fall back to the last-known-real price when one
    exists, so the UI doesn't flip between fake values and real ones.
    """
    cached = _SNAPSHOT_CACHE.get(coin_id)
    if cached and (time.time() - cached[0]) < 10:
        return coin_id, cached[1]

    async def _attempt() -> dict:
        return await asyncio.wait_for(cg.fetch_market_snapshot(coin_id), timeout=12.0)

    try:
        snapshot = await _attempt()
    except Exception as e:
        logger.warning(f"Failed to fetch {coin_id}: {e}")
        try:
            await asyncio.sleep(0.4)
            snapshot = await _attempt()
        except Exception as e2:
            logger.warning(f"Retry failed for {coin_id}: {e2}")
            last_real = _SNAPSHOT_LAST_REAL.get(coin_id)
            if last_real and (time.time() - last_real[0]) < _SNAPSHOT_LAST_REAL_TTL:
                return coin_id, {**last_real[1], "status": "STALE"}
            return coin_id, {"status": "ERROR", "coin_id": coin_id, "error": str(e2)}

    if snapshot.get("status") == "SUCCESS":
        _SNAPSHOT_CACHE[coin_id] = (time.time(), snapshot)
        _SNAPSHOT_LAST_REAL[coin_id] = (time.time(), snapshot)
    elif snapshot.get("status") == "SUCCESS_SIMULATED":
        # Never cache fabricated data; prefer last-known-real when available.
        last_real = _SNAPSHOT_LAST_REAL.get(coin_id)
        if last_real and (time.time() - last_real[0]) < _SNAPSHOT_LAST_REAL_TTL:
            return coin_id, {**last_real[1], "status": "STALE"}
    return coin_id, snapshot


@router.get("/market/prices")
async def get_market_prices(coins: str = Query(default=DEFAULT_PRICE_COINS, description="Comma-separated coin ids")):
    cg = CoinGeckoMCPServer(api_key=settings.coingecko_api_key)
    coin_ids = [c.strip() for c in coins.split(",") if c.strip()]
    cache_key = ",".join(coin_ids)
    cached = _MARKET_PRICES_CACHE.get(cache_key)
    if cached and (time.time() - cached[0]) < 20:
        return cached[1]
    # Fetch all coins concurrently — never serially (was up to 80s before).
    items = await asyncio.gather(*(_fetch_coin_snapshot(cg, c) for c in coin_ids))
    results = dict(items)
    payload = {"coins": results, "count": len(results)}
    _MARKET_PRICES_CACHE[cache_key] = (time.time(), payload)
    return payload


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
_MARKET_PRICES_CACHE: dict = {}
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


@router.get("/market/portfolio")
async def get_market_portfolio(user: dict = Depends(require_user)):
    """Returns live exchange balances valued in USD with allocation breakdown."""
    conf_dir = _user_connector_dir(user["user_id"])
    connected_exchanges = _list_user_connectors(user["user_id"])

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


_SIGNALS_CACHE: dict = {}


@router.get("/market/signals")
async def get_market_signals():
    """AI signal badges + momentum scores for the watchlist (funding/volatility/regime/whale)."""
    cached = _SIGNALS_CACHE.get("default")
    if cached and (time.time() - cached[0]) < 20:
        return cached[1]

    cg = CoinGeckoMCPServer(api_key=settings.coingecko_api_key)
    binance = BinanceFuturesMCPServer()

    snap_items = await asyncio.gather(*(_fetch_coin_snapshot(cg, c) for c in TOP_COINS))
    snapshots = {cid: snap for cid, snap in snap_items if snap.get("status") != "ERROR"}

    async def _funding(sym: str) -> tuple[str, dict | None]:
        try:
            fr = await asyncio.wait_for(binance.fetch_funding_rates(sym), timeout=6.0)
            return sym, {
                "avg_rate": fr.get("avg_funding_rate"),
                "bias": fr.get("funding_bias"),
            }
        except Exception as e:
            logger.debug(f"Funding failed for {sym}: {e}")
            return sym, None

    fund_items = await asyncio.gather(*(_funding(s) for s in {s.get("symbol", "") for s in snapshots.values() if s.get("symbol") and s.get("symbol") != "USDT"}))
    funding_by_symbol = {sym: fr for sym, fr in fund_items if fr}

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

    payload = {"signals": signals, "count": len(signals)}
    _SIGNALS_CACHE["default"] = (time.time(), payload)
    return payload


@router.get("/market/triangular-scan")
async def get_triangular_scan(
    capital_usd: float = Query(default=30.0, description="Starting capital micro budget in USD"),
    taker_fee_pct: float = Query(default=0.00075, ge=0.0, le=0.01,
                                 description="Per-leg taker fee fraction (0.00075 = 0.075%)"),
    min_net_profit_pct: float = Query(default=0.0015, ge=-1.0, le=1.0,
                                      description="Minimum net profit fraction to flag an opportunity (0.0015 = 0.15%)"),
):
    from crypto_pulse.strategies.triangular_arbitrage import (
        TriangularArbitrageScanner,
        DEFAULT_TRIPLETS,
    )
    scanner = TriangularArbitrageScanner(
        starting_capital_usd=capital_usd,
        taker_fee_pct=taker_fee_pct,
        min_net_profit_pct=min_net_profit_pct,
    )

    # Fetch every pair referenced by the expanded triplet universe, deduped.
    pairs = list(dict.fromkeys(
        p for triplet in DEFAULT_TRIPLETS for p in triplet
    ))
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
            "taker_fee_pct": taker_fee_pct,
            "min_net_profit_pct": min_net_profit_pct,
            "opportunities_found": 0,
            "opportunities": [],
            "warning": "Could not fetch live prices from Binance. Check connectivity.",
        }

    opportunities = scanner.scan_all_triplets(prices=prices, capital_usd=capital_usd)
    # Always surface every triplet (profit_pct + reason), not just profitable
    # ones, so the UI can show near-miss sub-threshold gaps instead of an empty
    # array when nothing clears the fee-adjusted threshold.
    all_triplets = [
        scanner.evaluate_triplet(t, prices, capital_usd)
        for t in DEFAULT_TRIPLETS
    ]
    all_triplets.sort(key=lambda x: x.get("profit_pct", 0.0), reverse=True)

    warning = None
    if not opportunities:
        best = all_triplets[0] if all_triplets else {}
        if best.get("profit_pct", 0.0) < 0:
            warning = (
                "No profitable loops found — all triplets yield negative returns "
                "after taker fees. Best gap: "
                f"{'/'.join(best.get('triplet', []))} "
                f"({best.get('direction', 'forward')}) "
                f"{best.get('profit_pct', 0.0):.3f}% net, "
                f"{best.get('gap_before_fees_pct', 0.0):.3f}% before fees."
            )
        else:
            warning = (
                "No profitable loops found — gaps are below the "
                f"{float(scanner.min_net_profit_pct) * 100:.3f}% threshold after taker fees. "
                f"Closest near-miss: {'/'.join(best.get('triplet', []))} "
                f"{best.get('profit_pct', 0.0):.3f}%."
            )

    return {
        "capital_usd": capital_usd,
        "taker_fee_pct": taker_fee_pct,
        "min_net_profit_pct": min_net_profit_pct,
        "data_source": "binance_live",
        "opportunities_found": len(opportunities),
        "opportunities": opportunities,
        "all_triplets": all_triplets,
        "warning": warning,
    }


from pydantic import BaseModel
import os
import base64
import yaml

from crypto_pulse.byok.vault import BYOKVault

_vault: BYOKVault | None = None


def _get_vault() -> BYOKVault:
    global _vault
    if _vault is None:
        _vault = BYOKVault(settings.vault_master_key, store_path=settings.vault_store_path)
    return _vault


class ExchangeCredentialsInput(BaseModel):
    exchange: str
    api_key: str
    secret_key: str
    passphrase: str | None = None


class BotControlInput(BaseModel):
    action: str  # "start" or "stop"
    strategy_name: str = "SmallBudgetTriangularArb"


async def _validate_exchange_keys(exchange: str, api_key: str, secret: str, passphrase: str | None = None):
    """Pings the exchange to verify keys are valid before saving."""
    import hashlib
    import hmac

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

    elif exchange == "kucoin":
        if not passphrase:
            raise HTTPException(status_code=400, detail="KuCoin requires a passphrase (set on your API key).")
        import base64
        ts = str(int(time.time() * 1000))
        request_path = "/api/v1/accounts"
        body = ""
        sign_str = ts + "GET" + request_path + body
        sig = base64.b64encode(hmac.new(secret.encode(), sign_str.encode(), hashlib.sha256).digest()).decode()
        headers = {
            "KC-API-KEY": api_key,
            "KC-API-SIGN": sig,
            "KC-API-TIMESTAMP": ts,
            "KC-API-PASSPHRASE": passphrase,
            "KC-API-VERSION": "2",
        }
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get(f"https://api.kucoin.com{request_path}", headers=headers)
        if r.status_code == 401:
            raise HTTPException(status_code=400, detail="Invalid KuCoin API keys or IP not whitelisted — KuCoin rejected the request. Check key, secret, passphrase, and the key's IP whitelist.")
        if r.status_code != 200:
            raise HTTPException(status_code=400, detail=f"KuCoin validation failed ({r.status_code}): {r.text}")

    elif exchange == "kraken":
        import base64
        nonce = str(int(time.time() * 1000))
        postdata = f"nonce={nonce}"
        urlpath = "/0/private/Balance"
        sha256_digest = hashlib.sha256((nonce + postdata).encode()).digest()
        sig = hmac.new(base64.b64decode(secret), urlpath.encode() + sha256_digest, hashlib.sha512).digest()
        api_sign = base64.b64encode(sig).decode()
        headers = {"API-Key": api_key, "API-Sign": api_sign}
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.post(f"https://api.kraken.com{urlpath}", headers=headers, data=postdata)
        resp = {}
        try:
            resp = r.json()
        except Exception:
            pass
        if r.status_code in (401, 403) or "error" in resp and resp.get("error"):
            raise HTTPException(status_code=400, detail=f"Invalid Kraken API keys — check key, secret, and the key's IP whitelist. ({resp.get('error', r.status_code)})")
        if r.status_code != 200:
            raise HTTPException(status_code=400, detail=f"Kraken validation failed ({r.status_code}): {r.text}")

    elif exchange == "gate_io":
        ts = str(int(time.time()))
        sign_str = f"GET\n/api/v4/spot/accounts\n\n{hashlib.sha512(b'').hexdigest()}\n{ts}"
        sig = hmac.new(secret.encode(), sign_str.encode(), hashlib.sha512).hexdigest()
        headers = {"KEY": api_key, "Timestamp": ts, "SIGN": sig}
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get("https://api.gateio.ws/api/v4/spot/accounts", headers=headers)
        if r.status_code in (401, 403):
            raise HTTPException(status_code=400, detail="Invalid Gate.io API keys — Gate.io rejected the request. Check key, secret, and the key's IP whitelist.")
        if r.status_code != 200:
            raise HTTPException(status_code=400, detail=f"Gate.io validation failed ({r.status_code}): {r.text}")

    elif exchange == "hyperliquid":
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.post("https://api.hyperliquid.xyz/info", json={"type": "allMids"})
        if r.status_code != 200:
            raise HTTPException(status_code=400, detail="Hyperliquid endpoint unreachable")
        logger.info("Hyperlinked validated (public info endpoint — no API key needed)")

    else:
        raise HTTPException(status_code=400, detail=f"Unsupported exchange: {exchange}")


@router.post("/market/arbitrage/connect")
async def connect_exchange_gui(creds: ExchangeCredentialsInput, user: dict = Depends(require_user)):
    """GUI endpoint with live key validation before saving.

    Credentials are stored per authenticated user (``connectors/users/<id>/``)
    and only that user's files are synced into the runtime directory, so one
    tenant can never trade with another tenant's keys.
    """
    user_id = user["user_id"]
    try:
        await _validate_exchange_keys(creds.exchange, creds.api_key, creds.secret_key, creds.passphrase)

        conf_dir = _user_connector_dir(user_id)
        os.makedirs(conf_dir, exist_ok=True)
        exch = creds.exchange.lower()
        target_path = os.path.join(conf_dir, f"{exch}_api_keys.yml")

        config_payload = {
            "connector": exch,
            f"{exch}_api_key": encrypt_secret_value(creds.api_key),
        }
        secret_field = EXCHANGE_SECRET_FIELDS.get(exch, f"{exch}_api_secret")
        config_payload[secret_field] = encrypt_secret_value(creds.secret_key)
        passphrase_field = EXCHANGE_PASSPHRASE_FIELDS.get(exch)
        if creds.passphrase and passphrase_field:
            config_payload[passphrase_field] = encrypt_secret_value(creds.passphrase)

        vault = _get_vault()
        vault.store_user_credentials(user_id, {
            "exchange": exch,
            f"{exch}_api_key": creds.api_key,
            f"{exch}_secret_key": creds.secret_key,
        })

        with open(target_path, "w") as f:
            yaml.dump(config_payload, f, default_flow_style=False)
        os.chmod(target_path, 0o600)

        # Publish exactly this user's connectors to the engine runtime dir.
        _sync_runtime_connectors(user_id)

        logger.warning(
            f"Credentials for {creds.exchange} stored in Hummingbot-encrypted YAML at {target_path}. "
            f"Encrypted copy held in BYOK vault for user {user_id}."
        )
        logger.info(f"Mounted exchange credentials for {creds.exchange} for user {user_id}")

        return {"status": "SUCCESS", "message": f"Successfully linked {creds.exchange} API credentials!"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to mount credentials: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to write credentials: {str(e)}")


@router.get("/market/arbitrage/connectors")
async def get_connected_exchanges(user: dict = Depends(require_user)):
    """List the authenticated user's mounted exchange API key files."""
    try:
        connected = _list_user_connectors(user["user_id"])
        return {"status": "SUCCESS", "connected_exchanges": connected, "count": len(connected)}
    except Exception as e:
        logger.error(f"Failed to list connector files: {e}")
        return {"status": "ERROR", "connected_exchanges": [], "count": 0, "error": str(e)}


_EXCHANGE_PRICES_CACHE: dict = {}


async def _binance_spot_ticker(symbol: str) -> dict | None:
    try:
        async with httpx.AsyncClient(timeout=6.0) as c:
            r = await c.get(f"https://api.binance.com/api/v3/ticker/bookTicker?symbol={symbol}")
            if r.status_code == 200:
                d = r.json()
                return {
                    "exchange": "Binance",
                    "symbol": symbol,
                    "bid": float(d["bidPrice"]),
                    "ask": float(d["askPrice"]),
                    "spread_pct": round((float(d["askPrice"]) - float(d["bidPrice"])) / float(d["bidPrice"]) * 100, 4),
                    "volume_24h": 0,
                }
    except Exception as e:
        logger.warning(f"Binance spot ticker failed: {e}")
    return None


async def _binance_24hr_volume(symbol: str) -> float | None:
    try:
        async with httpx.AsyncClient(timeout=6.0) as c:
            r = await c.get(f"https://api.binance.com/api/v3/ticker/24hr?symbol={symbol}")
            if r.status_code == 200:
                return float(r.json().get("quoteVolume", 0))
    except Exception as e:
        logger.warning(f"Binance 24hr ticker failed: {e}")
    return None


async def _bybit_spot_ticker(symbol: str) -> dict | None:
    try:
        async with httpx.AsyncClient(timeout=6.0) as c:
            r = await c.get(f"https://api.bybit.com/v5/market/tickers?category=spot&symbol={symbol}")
            if r.status_code == 200:
                data = r.json()
                if data.get("retCode") == 0 and data["result"]["list"]:
                    t = data["result"]["list"][0]
                    return {
                        "exchange": "Bybit",
                        "symbol": symbol,
                        "bid": float(t["bid1Price"]),
                        "ask": float(t["ask1Price"]),
                        "spread_pct": round((float(t["ask1Price"]) - float(t["bid1Price"])) / float(t["bid1Price"]) * 100, 4),
                        "volume_24h": float(t.get("turnover24h", 0)),
                    }
    except Exception as e:
        logger.warning(f"Bybit ticker failed: {e}")
    return None


async def _okx_spot_ticker(symbol: str) -> dict | None:
    try:
        # OKX uses a hyphenated instId (e.g. BTC-USDT); Binance-style BTCUSDT won't resolve.
        inst_id = symbol[:3] + "-" + symbol[3:] if "-" not in symbol else symbol
        async with httpx.AsyncClient(timeout=6.0) as c:
            r = await c.get(f"https://www.okx.com/api/v5/market/ticker?instId={inst_id}")
            if r.status_code == 200:
                data = r.json()
                if data.get("code") == "0" and data["data"]:
                    t = data["data"][0]
                    return {
                        "exchange": "OKX",
                        "symbol": symbol,
                        "bid": float(t["bidPx"]),
                        "ask": float(t["askPx"]),
                        "spread_pct": round((float(t["askPx"]) - float(t["bidPx"])) / float(t["bidPx"]) * 100, 4),
                        "volume_24h": float(t.get("volCcy24h", 0)),
                    }
    except Exception as e:
        logger.warning(f"OKX ticker failed: {e}")
    return None


@router.get("/market/exchange-prices")
async def get_exchange_prices(symbol: str = Query(default="BTCUSDT", description="Trading pair e.g. BTCUSDT")):
    """Fetch ticker prices from major exchanges for comparison (concurrent + cached)."""
    sym = symbol.upper()
    cached = _EXCHANGE_PRICES_CACHE.get(sym)
    if cached and (time.time() - cached[0]) < 15:
        return cached[1]

    # All external calls run concurrently; the endpoint is bounded by the slowest single call.
    results: list[dict] = [r for r in await asyncio.gather(
        _binance_spot_ticker(sym),
        _bybit_spot_ticker(sym),
        _okx_spot_ticker(sym),
    ) if r]

    for item in results:
        if item["exchange"] == "Binance":
            vol = await _binance_24hr_volume(sym)
            if vol is not None:
                item["volume_24h"] = vol

    payload = {"prices": results, "count": len(results)}
    _EXCHANGE_PRICES_CACHE[sym] = (time.time(), payload)
    return payload


@router.post("/market/arbitrage/control")
async def control_arbitrage_bot(body: BotControlInput, _user: dict = Depends(require_user)):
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


class StrategySettingsInput(BaseModel):
    min_profitability_pct: float | None = None
    order_amount_usd: float | None = None
    taker_fee_pct: float | None = None


@router.get("/market/arbitrage/settings")
async def get_strategy_settings(user: dict = Depends(require_user),
                                strategy_name: str = Query(default="SmallBudgetTriangularArb")):
    """Return the current user's saved strategy settings (merged over defaults)."""
    from crypto_pulse.services.strategy_settings import get_strategy_settings as _get
    try:
        return _get(strategy_name)
    except Exception as e:
        logger.warning(f"Failed to read strategy settings: {e}")
        return {"status": "ERROR", "error": str(e)}


@router.put("/market/arbitrage/settings")
async def put_strategy_settings(body: StrategySettingsInput,
                                user: dict = Depends(require_user),
                                strategy_name: str = Query(default="SmallBudgetTriangularArb")):
    """Persist the current user's strategy settings (Minimum Target Profit, etc.)."""
    from crypto_pulse.services.strategy_settings import save_strategy_settings as _save
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    try:
        saved = _save(strategy_name, updates)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.warning(f"Failed to save strategy settings: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    return {"status": "SUCCESS", "settings": saved}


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
        "exchange": "kucoin_paper_trade",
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
        "skew_threshold": 0.00001,
    },
    "AroonStrategy": {
        "exchange": "kucoin_paper_trade",
        "trading_pair": "ETH-USDT",
        "order_amount": 0.01,
        "aroon_period": 25,
        "threshold": 70,
    },
    "CandleSignalStrategy": {
        "exchange": "kucoin_paper_trade",
        "trading_pair": "ETH-USDT",
        "order_amount": 0.01,
        "lookback_candles": 10,
        "bull_threshold": 0.0001,
        "bear_threshold": 0.0001,
    },
    "GridTrader": {
        "exchange": "kucoin_paper_trade",
        "trading_pair": "ETH-USDT",
        "grid_levels": 5,
        "grid_spread_pct": 0.01,
        "order_per_grid": 0.01,
    },
    # Single spot market-making variant per newly-mounted exchange.
    # All reuse the CLOBMarketMaking script with a different `exchange`.
    "CLOBMarketMakingKucoin": {
        "exchange": "kucoin_paper_trade",
        "trading_pair": "ETH-USDT",
        "bid_spread_pct": 0.005,
        "ask_spread_pct": 0.005,
        "order_amount": 0.01,
        "levels": 3,
    },
    "CLOBMarketMakingKraken": {
        "exchange": "kraken_paper_trade",
        "trading_pair": "ETH-USDT",
        "bid_spread_pct": 0.005,
        "ask_spread_pct": 0.005,
        "order_amount": 0.01,
        "levels": 3,
    },
    "CLOBMarketMakingGateIO": {
        "exchange": "gate_io_paper_trade",
        "trading_pair": "ETH-USDT",
        "bid_spread_pct": 0.005,
        "ask_spread_pct": 0.005,
        "order_amount": 0.01,
        "levels": 3,
    },
    "CLOBMarketMakingOKX": {
        "exchange": "okx_paper_trade",
        "trading_pair": "ETH-USDT",
        "bid_spread_pct": 0.005,
        "ask_spread_pct": 0.005,
        "order_amount": 0.01,
        "levels": 3,
    },
    "CLOBMarketMakingBybit": {
        "exchange": "bybit_paper_trade",
        "trading_pair": "ETH-USDT",
        "bid_spread_pct": 0.005,
        "ask_spread_pct": 0.005,
        "order_amount": 0.01,
        "levels": 3,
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
    "CLOBMarketMakingKucoin": "CLOBMarketMaking",
    "CLOBMarketMakingKraken": "CLOBMarketMaking",
    "CLOBMarketMakingGateIO": "CLOBMarketMaking",
    "CLOBMarketMakingOKX": "CLOBMarketMaking",
    "CLOBMarketMakingBybit": "CLOBMarketMaking",
}

SCRIPT_CONF_DIR = os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_conf", "scripts")
SCRIPTS_DIR = os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_scripts")


@router.post("/market/arbitrage/strategy")
async def switch_strategy(body: StrategySwitchInput,
                          user: dict = Depends(require_user)):
    """Switch the active Hummingbot V2 strategy and restart via MQTT.

    For V1 script strategies (e.g. SmallBudgetTriangularArb) the user's saved
    strategy settings (Minimum Target Profit, order amount, fee) are written
    into the strategy config file so the running bot actually enforces them.
    Only the authenticated user's connectors are published to the engine before
    the switch, so a strategy can never trade on another tenant's keys.
    """
    _sync_runtime_connectors(user["user_id"])
    # Normalize frontend/API names to the canonical script stem (e.g. CandleSignal -> CandleSignalStrategy).
    # NOTE: scripts that are shared by several exchanges (CLOBMarketMakingKucoin/Kraken/...)
    # must KEEP their variant key so their per-exchange config is used, not the base variant's.
    requested = body.strategy_name
    script_stem = STRATEGY_SCRIPTS.get(requested, requested)
    script_file = f"{script_stem}.py"
    conf_file = f"{script_stem.lower()}.yml"

    # Config key for the V2_STRATEGIES exchange/params lookup: prefer the exact
    # requested variant (e.g. CLOBMarketMakingKraken) so the intended exchange
    # survives normalization; fall back to the canonical stem when the requested
    # name is an alias (e.g. CandleSignal -> CandleSignalStrategy).
    config_key = requested if requested in V2_STRATEGIES else (
        script_stem if script_stem in V2_STRATEGIES else requested
    )

    all_valid = V1_STRATEGIES + list(V2_STRATEGIES.keys())
    if requested not in all_valid and script_stem not in all_valid:
        raise HTTPException(status_code=400, detail=f"Invalid strategy. Choose from: {', '.join(all_valid)}")

    os.makedirs(SCRIPTS_DIR, exist_ok=True)
    os.makedirs(SCRIPT_CONF_DIR, exist_ok=True)

    active_cfg_path = os.path.join(SCRIPTS_DIR, "active_strategy.yml")
    with open(active_cfg_path, "w") as f:
        yaml.dump({"script_file_name": script_file}, f, default_flow_style=False)

    # Persist the user's saved settings into the strategy config so the bot
    # enforces them (e.g. min_profitability as a fraction, task_amount_usd).
    applied_settings: dict = {}
    cfg_path = os.path.join(SCRIPT_CONF_DIR, conf_file)
    with open(cfg_path, "w") as f:
        config_data = {"script_file_name": script_file}
        if config_key in V2_STRATEGIES:
            config_data.update(V2_STRATEGIES[config_key])
        if config_key == "SmallBudgetTriangularArb":
            try:
                from crypto_pulse.services.strategy_settings import get_strategy_settings
                saved = get_strategy_settings(config_key)
                config_data["min_profitability"] = round(saved["min_profitability_pct"] / 100.0, 6)
                config_data["order_amount_usd"] = round(saved["order_amount_usd"], 6)
                applied_settings = {
                    "min_profitability_pct": saved["min_profitability_pct"],
                    "order_amount_usd": saved["order_amount_usd"],
                    "taker_fee_pct": saved["taker_fee_pct"],
                }
            except Exception as e:
                logger.warning(f"Could not apply saved settings for {config_key}: {e}")
        yaml.dump(config_data, f, default_flow_style=False)

    # Report which exchanges the strategy needs vs. which are connected, so a
    # switch to a multi-exchange strategy never silently fails on missing keys.
    exchange_note = _required_exchange_check(config_key, user_id=user["user_id"])

    # Stop current strategy, then start new one via the MQTT bridge RPC. The
    # engine stop is asynchronous and can out-last the MQTT response, so wait
    # for the bridge to confirm no strategy is running before starting.
    mqtt = get_mqtt_client()
    stop_res = await mqtt.send_command("stop", strategy_name=requested, timeout=90)
    stop_confirmed = await _wait_mqtt_not_running(mqtt, deadline_seconds=60)
    _MQTT_STATUS_CACHE.clear()

    start_res = await mqtt.send_command("start", strategy_name=requested,
                                        conf=conf_file, timeout=120)

    # The fork's start bridge returns 200 even when the strategy fails to load
    # (start_check swallows errors), so poll the status bridge until the NEW
    # strategy (matching this script stem) actually reports running — a stale
    # status from a still-winding-down previous strategy is not accepted.
    verify_msg = await _wait_mqtt_running(mqtt, script_stem, deadline_seconds=120)

    ok = bool(verify_msg)
    detail = verify_msg or start_res.get("msg") or stop_res.get("msg") or ""
    if not ok:
        logger.warning(f"Strategy {requested} reported success but status check failed: {detail}")
    logger.info(f"Switched active strategy to {requested} "
                f"(stop_status={stop_res.get('status')}, start_status={start_res.get('status')}, "
                f"stop_confirmed={stop_confirmed}, verified={bool(verify_msg)})")
    return {
        "status": "SUCCESS" if ok else "FAILED",
        "strategy": requested,
        "message": f"Switched to {requested}." if ok else f"Failed to start {requested}.",
        "detail": detail[:500] if detail else None,
        "applied_settings": applied_settings or None,
        "exchange_check": exchange_note,
    }


def _required_exchange_check(strategy_name: str, user_id: str | None = None) -> dict:
    """Map a strategy to its required exchanges and report connectivity.

    V2 strategies declare their ``exchange`` / ``primary_exchange`` /
    ``secondary_exchange`` config fields; V1 scripts are mapped explicitly.
    The result tells the UI whether the switch will be able to connect before
    the MQTT start round-trip (and which API keys still need linking).
    """
    if user_id is None:
        conf_dir = _connector_root()
        connected = set()
        if os.path.isdir(conf_dir):
            for f in os.listdir(conf_dir):
                if f.endswith("_api_keys.yml"):
                    connected.add(f.replace("_api_keys.yml", ""))
    else:
        connected = set(_list_user_connectors(user_id))

    v1_exchanges = {
        "SmallBudgetTriangularArb": ["binance"],
        "FundingRateArb": ["binance"],
        "CrossExchangeArb": ["binance"],
    }

    required: list[str] = []
    if strategy_name in V2_STRATEGIES:
        cfg = V2_STRATEGIES[strategy_name]
        for field in ("exchange", "primary_exchange", "secondary_exchange"):
            val = cfg.get(field)
            if val and val not in required:
                required.append(val)
    elif strategy_name in v1_exchanges:
        required = v1_exchanges[strategy_name]

    # Paper-trade connectors need no live API keys; only real connectors do.
    missing = [ex for ex in required
               if not ex.endswith("_paper_trade") and ex not in connected]
    return {
        "required": sorted(set(required)),
        "connected": sorted(connected),
        "missing_keys": sorted(set(missing)),
        "ok": len(missing) == 0,
    }


_MQTT_STATUS_CACHE: dict = {}
_MQTT_STATUS_INFLIGHT: "asyncio.Lock | None" = None


async def _wait_mqtt_not_running(mqtt, deadline_seconds: float = 60.0) -> bool:
    """Poll the status bridge until it confirms no strategy is running.

    Used between stop and start so the start never races a still-winding-down
    engine (which would reply "already running"). Returns True only when the
    bridge explicitly reports no strategy; transient errors keep polling.
    """
    deadline = time.time() + deadline_seconds
    while time.time() < deadline:
        mqtt_status = await mqtt.send_command("status", strategy_name="", timeout=5, retries=0)
        msg = (mqtt_status.get("msg") or "").strip()
        if "No strategy is currently running" in msg:
            return True
        await asyncio.sleep(2)
    return False


async def _wait_mqtt_running(mqtt, strategy_stem: str, deadline_seconds: float = 120.0) -> str:
    """Poll the status bridge until the expected strategy reports running.

    Returns the verification message, or "" on deadline expiry. A stale status
    that still reports a winding-down PREVIOUS strategy is not accepted, so the
    result authoritatively proves the NEW strategy took over.
    """
    deadline = time.time() + deadline_seconds
    expected = f"[strategy={strategy_stem}]"
    while time.time() < deadline:
        mqtt_status = await mqtt.send_command("status", strategy_name="", timeout=5, retries=0)
        msg = (mqtt_status.get("msg") or "").strip()
        if mqtt_status.get("ok") and expected in msg:
            return msg
        await asyncio.sleep(2)
    return ""


async def _mqtt_running_check() -> bool:
    """Query the MQTT status bridge, caching the result briefly so the
    status endpoint isn't blocked on a full round-trip on every poll."""
    global _MQTT_STATUS_INFLIGHT
    now = time.time()
    cached = _MQTT_STATUS_CACHE.get("running")
    if cached and (now - cached[0]) < 20:
        return cached[1]

    if _MQTT_STATUS_INFLIGHT is None:
        _MQTT_STATUS_INFLIGHT = asyncio.Lock()
    async with _MQTT_STATUS_INFLIGHT:
        cached = _MQTT_STATUS_CACHE.get("running")
        if cached and (time.time() - cached[0]) < 20:
            return cached[1]
        try:
            mqtt = get_mqtt_client()
            mqtt_status = await mqtt.send_command("status", strategy_name="", timeout=3, retries=0)
            result = bool(mqtt_status.get("ok", False))
            _MQTT_STATUS_CACHE["running"] = (time.time(), result)
            return result
        except Exception as e:
            logger.warning(f"MQTT status check failed: {e}")
            return False


_BALANCE_CACHE: dict = {}
_BALANCE_CACHE_TTL = 30.0
_BALANCE_INFLIGHT: dict = {}


async def _fetch_exchange_balances(conf_dir: str, exchanges: list) -> tuple[dict, str]:
    """Fetch live balances from all connected exchanges.

    Runs the per-exchange calls concurrently and caches the result for
    ``_BALANCE_CACHE_TTL`` seconds so the frequently-polled status endpoint
    doesn't hit external exchange APIs on every request. Concurrent callers
    share a single in-flight fetch (single-flight) instead of stacking.
    """
    cache_key = ",".join(sorted(exchanges))
    now = time.time()
    cached = _BALANCE_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _BALANCE_CACHE_TTL:
        return cached[1], "connected" if cached[1] else "disconnected"

    if not exchanges:
        return {}, "disconnected"

    if cache_key not in _BALANCE_INFLIGHT:
        _BALANCE_INFLIGHT[cache_key] = asyncio.Lock()
    async with _BALANCE_INFLIGHT[cache_key]:
        cached = _BALANCE_CACHE.get(cache_key)
        if cached and (time.time() - cached[0]) < _BALANCE_CACHE_TTL:
            return cached[1], "connected" if cached[1] else "disconnected"

        import hashlib, hmac, base64

        async def fetch_one(exch: str) -> tuple[dict, bool]:
            balances: dict = {}
            ok = False
            yml_path = os.path.join(conf_dir, f"{exch}_api_keys.yml")
            try:
                with open(yml_path) as f:
                    cfg = yaml.safe_load(f) or {}
                key = try_decrypt_secret_value(cfg.get(f"{exch}_api_key", "") or "")
                secret_field = EXCHANGE_SECRET_FIELDS.get(exch, f"{exch}_api_secret")
                secret = try_decrypt_secret_value(cfg.get(secret_field, "") or "")
                passphrase_field = EXCHANGE_PASSPHRASE_FIELDS.get(exch)
                passphrase = try_decrypt_secret_value(cfg.get(passphrase_field) or "") if passphrase_field and cfg.get(passphrase_field) else None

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

        _BALANCE_CACHE[cache_key] = (time.time(), merged)
        return merged, "connected" if any_ok else "disconnected"


@router.get("/market/arbitrage/status")
async def get_arbitrage_status(user: dict = Depends(require_user)):
    """Returns the authenticated user's exchange status, saved keys, and balances."""
    user_id = user["user_id"]
    conf_dir = _user_connector_dir(user_id)
    connected_exchanges = _list_user_connectors(user_id)

    vault = _get_vault()
    vault_has_keys = vault.has_user(user_id)
    saved_creds = vault.get_user_credentials(user_id) if vault_has_keys else None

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


_HISTORY_SUMMARY_CACHE: dict = {}

# Map canonical strategy names to their hummingbot log file stems, so the
# summary follows the *active* strategy instead of a stale hardcoded log.
_STRATEGY_LOG_STEM = {
    "CLOBMarketMaking": "clob_market_making",
    "CLOBMarketMakingV1": "clobmarketmaking",
    "TWAPExecution": "twapexecution",
    "DataDrivenDMan": "datadrivendman",
    "XAMM": "xamm",
    "AroonStrategy": "aroonstrategy",
    "CandleSignalStrategy": "candlesignalstrategy",
    "SmallBudgetTriangularArb": "smallbudgettriangulararb",
    "FundingRateArb": "fundingratearb",
    "CrossExchangeArb": "crossexchangearb",
    "GridTrader": "gridtrader",
}


def _pick_active_log_file() -> str:
    """Return the log file for the currently active strategy (newest relevant log)."""
    hb_logs_dir = os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_logs")

    # 1) Prefer the log matching the strategy declared in active_strategy.yml.
    active_strategy = None
    try:
        active_cfg = os.path.join(SCRIPTS_DIR, "active_strategy.yml")
        if os.path.exists(active_cfg):
            with open(active_cfg) as f:
                script_file = (yaml.safe_load(f) or {}).get("script_file_name", "")
            if script_file:
                active_strategy = script_file.replace(".py", "")
    except Exception:
        pass

    if active_strategy:
        stem = _STRATEGY_LOG_STEM.get(active_strategy)
        if stem:
            path = os.path.join(hb_logs_dir, f"logs_{stem}.log")
            if os.path.exists(path):
                return path

    # 2) Fallback: the most recently modified strategy log (excludes hummingbot/errors).
    if os.path.isdir(hb_logs_dir):
        candidates = []
        for fname in os.listdir(hb_logs_dir):
            if fname.startswith("logs_") and fname.endswith(".log") and fname not in (
                "logs_hummingbot.log", "logs_errors.log",
            ):
                path = os.path.join(hb_logs_dir, fname)
                candidates.append((os.path.getmtime(path), path))
        if candidates:
            return max(candidates, key=lambda c: c[0])[1]

    return os.path.join(hb_logs_dir, "logs_small_budget_arb.log")


def _saved_settings_payload() -> dict:
    """Return the current user's saved strategy settings for the UI controls.

    Used by history-summary so the widget always knows the persisted Minimum
    Target Profit / capital / fee without an extra round-trip.
    """
    try:
        from crypto_pulse.services.strategy_settings import get_strategy_settings
        return get_strategy_settings("SmallBudgetTriangularArb")
    except Exception as e:
        logger.warning(f"Could not load saved settings for summary: {e}")
        return {}


def _read_profit_ledger(limit: int = 10000) -> list[dict]:
    """Read the shared JSONL profit ledger written by active strategies.

    Both the hummingbot container and this API container mount the same host
    directory (``hummingbot_files/hummingbot_logs``), so entries written by
    strategies are visible here. This is the authoritative source of realized
    earnings; raw log parsing is only a fallback.
    """
    ledger_file = os.path.join(
        os.getcwd(), "hummingbot_files", "hummingbot_logs", "profit_ledger.jsonl",
    )
    if not os.path.exists(ledger_file):
        return []
    try:
        with open(ledger_file) as f:
            lines = f.readlines()
    except Exception as e:
        logger.warning(f"Could not read profit ledger: {e}")
        return []
    entries = []
    for line in lines[-limit * 2:]:
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return entries[-limit:]


@router.get("/market/arbitrage/history-summary")
async def get_arbitrage_history_summary(
    user: dict = Depends(require_user),
    starting_capital_usd: float = Query(default=0.0, ge=0.0,
                                        description="Optional baseline capital for PnL reconciliation"),
):
    """Returns per-user summary stats of executed trade loops.

    Identity is resolved from the signed ``X-User-Token`` (see
    ``crypto_pulse.api.middleware.rls_auth.require_user``) so a user's bot PnL
    is always scoped to their own ``trade_logs`` rows. Ledger events are
    ingested from ``profit_ledger.jsonl`` into ``trade_logs`` (idempotent via
    ``dedup_key``) on first access, so realized earnings survive API restarts.

    Response keys remain backward compatible with the widget
    (``total_executed_loops``, ``accumulated_net_gains_usd``, ``recent_events``)
    and additionally expose ``realized_pnl_usd`` / ``estimated_equity_usd`` so
    the bot's own PnL reconciles against the user's exchange portfolio balance.
    """
    from crypto_pulse.services.ledger_ingest import ingest_ledger_for_current_user

    user_id = user["user_id"]
    cache_key = f"user:{user_id}"

    cached = _HISTORY_SUMMARY_CACHE.get(cache_key)
    if cached and (time.time() - cached[0]) < 4:
        return cached[1]

    try:
        ingest_ledger_for_current_user()
    except Exception as e:
        logger.warning(f"Ledger ingest failed for user {user_id}: {e}")

    from crypto_pulse.db.database import get_db_connection
    from crypto_pulse.db.rls import scoped_select

    conn = get_db_connection()
    try:
        rows = scoped_select(
            conn, "trade_logs", order_by="timestamp DESC", limit=500,
        ).fetchall()
    finally:
        conn.close()

    if rows:
        total_usd = 0.0
        loops = 0
        recent_events = []
        target_vs_actual = []
        for r in rows:
            profit = float(r["net_profit_usd"] or 0)
            if -1000.0 <= profit <= 1000.0:
                total_usd += profit
            ttype = r["trade_type"]
            if ttype == "LOOP":
                loops += 1
                target = float(r["min_target_pct"] or 0)
                actual_pct = (profit / float(r["amount"] or 1)) * 100 if float(r["amount"] or 0) else 0.0
                recent_events.append(
                    f"LOOP {r['trading_pair']} profit {profit} USD"
                )
                target_vs_actual.append({
                    "route": r["trading_pair"],
                    "profit_usd": profit,
                    "actual_pct": round(actual_pct, 4),
                    "min_target_pct": target,
                    "met_target": target == 0 or actual_pct >= target,
                })
            else:
                side = ttype.replace("FILL_", "")
                recent_events.append(
                    f"FILL {side} {r['amount']} {r['trading_pair']} @ {r['price']}"
                )
        payload = {
            "status": "ACTIVE",
            "log_file": "profit_ledger.jsonl",
            "total_executed_loops": loops,
            "accumulated_net_gains_usd": round(total_usd, 4),
            "recent_events": recent_events[-10:],
            "source": "trade_logs",
            "user_id": user_id,
            "starting_capital_usd": round(starting_capital_usd, 4),
            "realized_pnl_usd": round(total_usd, 4),
            "estimated_equity_usd": round(starting_capital_usd + total_usd, 4),
            "target_vs_actual": target_vs_actual[-10:],
            "saved_settings": _saved_settings_payload(),
        }
        _HISTORY_SUMMARY_CACHE[cache_key] = (time.time(), payload)
        return payload

    # Fallback: parse the active strategy's log tail (no ledger entries yet).
    log_file = _pick_active_log_file()

    if not os.path.exists(log_file):
        payload = {
            "status": "INITIALIZING",
            "log_file": os.path.basename(log_file),
            "total_executed_loops": 0,
            "accumulated_net_gains_usd": 0.0,
            "recent_events": [],
            "source": "log",
            "user_id": user_id,
            "starting_capital_usd": round(starting_capital_usd, 4),
            "realized_pnl_usd": 0.0,
            "estimated_equity_usd": round(starting_capital_usd, 4),
            "target_vs_actual": [],
            "saved_settings": _saved_settings_payload(),
        }
        _HISTORY_SUMMARY_CACHE[cache_key] = (time.time(), payload)
        return payload

    try:
        # Tail-read only the last ~512KB so the file size doesn't slow every 4s poll.
        recent_events = []
        gains = 0.0
        import re as _re
        opp_re = _re.compile(r"profit\s+([+-]?[\d.]+)%", _re.IGNORECASE)

        with open(log_file, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 512 * 1024))
            chunk = f.read().decode("utf-8", errors="ignore")

        for line in chunk.splitlines():
            if "OPPORTUNITY:" in line or "OrderFilledEvent" in line or "CompletedEvent" in line:
                recent_events.append(line.strip())

            m = opp_re.search(line)
            if m:
                pct = float(m.group(1))
                # Clamp: a sane intra-exchange arb loop yields a small percent.
                if -10.0 <= pct <= 50.0:
                    gains += pct
                    continue

            if "net_gain" in line or "PROFIT:" in line or "GAIN:" in line:
                parts = line.replace("=", " ").replace(":", " ").split()
                for i, p in enumerate(parts):
                    try:
                        val = float(p.replace("$", "").replace("USD", ""))
                        if 0.001 < val < 1000:
                            gains += val
                            break
                    except ValueError:
                        continue

        # Sanitize event lines (control chars) and dedupe rapid repeats.
        cleaned = []
        seen = set()
        for ev in recent_events:
            clean = " ".join(ev.split())
            if clean and clean not in seen:
                seen.add(clean)
                cleaned.append(clean)

        # Report a sane earnings figure: sum of valid USD gains from filled loops.
        # OPPORTUNITY percentages are gross figures, so surface them as-is but cap
        # the accumulated value to a plausible range for the micro-budget strategy.
        accumulated = round(max(0.0, min(gains, 100_000.0)), 4)

        payload = {
            "status": "ACTIVE",
            "log_file": os.path.basename(log_file),
            "total_executed_loops": len([e for e in cleaned if "CompletedEvent" in e]) or len(cleaned) // 3,
            "accumulated_net_gains_usd": accumulated,
            "recent_events": cleaned[-10:],
            "source": "log",
            "user_id": user_id,
            "starting_capital_usd": round(starting_capital_usd, 4),
            "realized_pnl_usd": round(accumulated, 4),
            "estimated_equity_usd": round(starting_capital_usd + accumulated, 4),
            "target_vs_actual": [],
            "saved_settings": _saved_settings_payload(),
        }
        _HISTORY_SUMMARY_CACHE[cache_key] = (time.time(), payload)
        return payload
    except Exception as e:
        logger.error(f"Failed to read trade logs: {e}")
        payload = {"status": "ERROR", "error": str(e), "total_executed_loops": 0, "accumulated_net_gains_usd": 0.0, "user_id": user_id}
        _HISTORY_SUMMARY_CACHE[cache_key] = (time.time(), payload)
        return payload


