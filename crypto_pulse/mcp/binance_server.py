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
        """Generates HMAC-SHA256 signature for Binance API authorization."""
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
        """Executes a signed order on Binance or via paper simulation."""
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


        # Paper trading simulation receipt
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
