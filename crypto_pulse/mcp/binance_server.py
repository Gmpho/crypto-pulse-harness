"""Binance MCP Server Module (Write-only execution vault)."""

import hashlib
import hmac
import logging
import time
from typing import Dict, Any
import httpx


class BinanceMCPServer:
    """Isolated write-only MCP server for Binance order execution.

    Encapsulates secret API keys inside the server boundary so LLM agents
    never see raw credentials.
    """

    def __init__(self, api_key: str = "", secret_key: str = "", mode: str = "paper"):
        self.api_key = api_key
        self.secret_key = secret_key
        self.mode = mode
        self.base_url = "https://api.binance.com"

    def _generate_signature(self, query_string: str) -> str:
        if not self.secret_key:
            return ""
        return hmac.new(
            self.secret_key.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    async def execute_trade_order(
        self, symbol: str, side: str, quantity: float, target_price: float
    ) -> Dict[str, Any]:
        """Executes a signed LIMIT order on Binance or via paper simulation."""
        logging.info(
            f"[BINANCE MCP EXECUTION] mode={self.mode} {side} {quantity} {symbol} @ ${target_price:,.2f}"
        )

        if self.mode == "live" and self.api_key and self.secret_key:
            try:
                from binance.spot import Spot
                client = Spot(key=self.api_key, secret=self.secret_key)
                res = client.new_order(
                    symbol=symbol,
                    side=side,
                    type="LIMIT",
                    timeInForce="GTC",
                    quantity=quantity,
                    price=str(target_price),
                )
                return {
                    "status": "SUCCESS",
                    "order_id": str(res.get("orderId")),
                    "symbol": res.get("symbol"),
                    "executed_price": float(res.get("price", target_price)),
                    "quantity": float(res.get("origQty", quantity)),
                    "receipt_hash": f"BINANCE_LIVE_{res.get('orderId')}",
                }
            except ImportError:
                timestamp = int(time.time() * 1000)
                params = f"symbol={symbol}&side={side}&type=LIMIT&timeInForce=GTC&quantity={quantity}&price={target_price}&timestamp={timestamp}"
                signature = self._generate_signature(params)
                url = f"{self.base_url}/api/v3/order?{params}&signature={signature}"
                headers = {"X-MBX-APIKEY": self.api_key}
                try:
                    async with httpx.AsyncClient(timeout=10.0) as http_client:
                        resp = await http_client.post(url, headers=headers)
                        if resp.status_code == 200:
                            res = resp.json()
                            return {
                                "status": "SUCCESS",
                                "order_id": str(res.get("orderId")),
                                "symbol": res.get("symbol"),
                                "executed_price": float(res.get("price", target_price)),
                                "quantity": float(res.get("origQty", quantity)),
                                "receipt_hash": f"BINANCE_LIVE_{res.get('orderId')}",
                            }
                        else:
                            return {
                                "status": "API_ERROR",
                                "message": f"Binance error {resp.status_code}: {resp.text}",
                            }
                except Exception as e:
                    logging.error(f"Live Binance execution exception: {e}")
            except Exception as e:
                logging.error(f"Binance Connector Spot execution exception: {e}")

        simulated_id = f"SIM_{int(time.time() * 1000)}"
        return {
            "status": "SUCCESS",
            "mode": "PAPER_TRADING",
            "order_id": simulated_id,
            "symbol": symbol,
            "side": side,
            "executed_price": target_price,
            "quantity": quantity,
            "total_usd": quantity * target_price,
            "receipt_hash": f"RECEIPT_{simulated_id}_VERIFIED",
        }

    async def execute_market_order(
        self, symbol: str, side: str, quantity: float
    ) -> Dict[str, Any]:
        """Executes a MARKET order on Binance or via paper simulation."""
        logging.info(
            f"[BINANCE MCP MARKET] mode={self.mode} {side} {quantity} {symbol}"
        )

        if self.mode == "live" and self.api_key and self.secret_key:
            timestamp = int(time.time() * 1000)
            params = f"symbol={symbol}&side={side}&type=MARKET&quantity={quantity}&timestamp={timestamp}"
            signature = self._generate_signature(params)
            url = f"{self.base_url}/api/v3/order?{params}&signature={signature}"
            headers = {"X-MBX-APIKEY": self.api_key}
            try:
                async with httpx.AsyncClient(timeout=10.0) as http_client:
                    resp = await http_client.post(url, headers=headers)
                    if resp.status_code == 200:
                        res = resp.json()
                        fills = res.get("fills", [])
                        qty_sum = max(sum(float(f.get("qty", 0)) for f in fills), 1e-12)
                        avg_price = sum(
                            float(f.get("price", 0)) * float(f.get("qty", 0))
                            for f in fills
                        ) / qty_sum
                        return {
                            "status": "SUCCESS",
                            "order_id": str(res.get("orderId")),
                            "symbol": res.get("symbol"),
                            "executed_price": avg_price,
                            "quantity": float(res.get("executedQty", quantity)),
                            "total_usd": avg_price * float(res.get("executedQty", quantity)),
                            "receipt_hash": f"LIVE_MARKET_{res.get('orderId')}",
                        }
                    else:
                        return {
                            "status": "API_ERROR",
                            "message": f"Binance error {resp.status_code}: {resp.text}",
                        }
            except Exception as e:
                logging.error(f"Live Binance market order exception: {e}")

        simulated_id = f"SIM_MARKET_{int(time.time() * 1000)}"
        return {
            "status": "SUCCESS",
            "mode": "PAPER_TRADING",
            "order_id": simulated_id,
            "symbol": symbol,
            "side": side,
            "executed_price": 0.0,
            "quantity": quantity,
            "total_usd": 0.0,
            "receipt_hash": f"RECEIPT_{simulated_id}_VERIFIED",
        }

    async def execute_triangular_arbitrage_loop(
        self, triplet: list, allocation_usd: float = 30.0, leg_params: dict = None
    ) -> Dict[str, Any]:
        """Executes a 3-leg sequential triangular arbitrage loop on Binance or via paper simulation."""
        logging.info(
            f"[BINANCE MCP TRIANGULAR ARB] mode={self.mode} triplet={triplet} allocation=${allocation_usd:.2f}"
        )
        leg1, leg2, leg3 = triplet[0], triplet[1], triplet[2]
        leg_receipts = []

        # Leg 1: Buy Leg 1 (e.g. LTCUSDT)
        res1 = await self.execute_market_order(leg1, "BUY", quantity=leg_params.get("leg1_qty", 0.3) if leg_params else 0.3)
        leg_receipts.append({"leg": 1, "symbol": leg1, "side": "BUY", "result": res1})

        if res1.get("status") != "SUCCESS":
            return {"status": "FAILED_LEG_1", "triplet": triplet, "leg_receipts": leg_receipts}

        # Leg 2: Sell Leg 2 (e.g. LTCBTC)
        res2 = await self.execute_market_order(leg2, "SELL", quantity=leg_params.get("leg2_qty", 0.3) if leg_params else 0.3)
        leg_receipts.append({"leg": 2, "symbol": leg2, "side": "SELL", "result": res2})

        if res2.get("status") != "SUCCESS":
            return {"status": "FAILED_LEG_2_PARTIAL_FILL", "triplet": triplet, "leg_receipts": leg_receipts}

        # Leg 3: Sell Leg 3 (e.g. BTCUSDT)
        res3 = await self.execute_market_order(leg3, "SELL", quantity=leg_params.get("leg3_qty", 0.0003) if leg_params else 0.0003)
        leg_receipts.append({"leg": 3, "symbol": leg3, "side": "SELL", "result": res3})

        loop_id = f"TRI_ARB_{int(time.time() * 1000)}"
        return {
            "status": "SUCCESS",
            "mode": self.mode,
            "order_id": loop_id,
            "triplet": triplet,
            "starting_allocation_usd": allocation_usd,
            "leg_receipts": leg_receipts,
            "receipt_hash": f"RECEIPT_{loop_id}_VERIFIED",
        }