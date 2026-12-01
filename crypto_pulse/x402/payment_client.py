"""Coinbase x402 Protocol & Agentic Wallet Micropayment Interceptor.

Integrates real coinbase-agentkit for on-chain USDC micropayments
on Base network via the HTTP 402 Payment Required pattern.
"""

import logging
import time
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class X402PaymentClient:
    """Interception client for Coinbase x402 Protocol.

    Uses coinbase-agentkit's CdpEvmWalletProvider and x402_action_provider
    to pay for premium data streams with USDC on Base network.
    """

    def __init__(
        self,
        cdp_api_key_id: str = "",
        cdp_api_key_secret: str = "",
        cdp_wallet_secret: str = "",
        network_id: str = "base-sepolia",
        wallet_address: str = "",
        enabled: bool = False,
        max_payment_usdc: float = 0.1,
    ):
        self.cdp_api_key_id = cdp_api_key_id
        self.cdp_api_key_secret = cdp_api_key_secret
        self.cdp_wallet_secret = cdp_wallet_secret
        self.network_id = network_id
        self.wallet_address = wallet_address
        self.enabled = enabled
        self.max_payment_usdc = max_payment_usdc
        self.total_gas_paid_usdc = 0.0
        self._agent_kit = None
        self._wallet_provider = None

    async def _ensure_wallet(self):
        """Lazily initializes the CDP Agentic Wallet."""
        if self._agent_kit is not None or not self.enabled:
            return

        if not self.cdp_api_key_id or not self.cdp_api_key_secret:
            logger.warning("CDP credentials missing; x402 will use simulated mode.")
            return

        try:
            from coinbase_agentkit import (
                AgentKit,
                AgentKitConfig,
                CdpEvmWalletProvider,
                CdpEvmWalletProviderConfig,
                X402Config,
                x402_action_provider,
                cdp_evm_wallet_action_provider,
            )

            config = CdpEvmWalletProviderConfig(
                api_key_id=self.cdp_api_key_id,
                api_key_secret=self.cdp_api_key_secret,
                wallet_secret=self.cdp_wallet_secret,
                network_id=self.network_id,
            )
            if self.wallet_address:
                config.address = self.wallet_address

            self._wallet_provider = CdpEvmWalletProvider(config)

            self._agent_kit = AgentKit(
                AgentKitConfig(
                    wallet_provider=self._wallet_provider,
                    action_providers=[
                        cdp_evm_wallet_action_provider(),
                        x402_action_provider(
                            X402Config(
                                max_payment_usdc=self.max_payment_usdc,
                                allow_dynamic_service_registration=False,
                            )
                        ),
                    ],
                )
            )
            if not self.wallet_address:
                self.wallet_address = self._wallet_provider.get_address()
            logger.info(f"x402 Agentic Wallet initialized: {self.wallet_address}")

        except ImportError:
            logger.warning("coinbase-agentkit not installed; x402 in simulated mode.")
        except Exception as e:
            logger.warning(f"x402 wallet init failed: {e}. Using simulated mode.")

    async def generate_x402_header(self, invoice_amount_usdc: float = 0.001) -> Dict[str, str]:
        """Generates standard x402 micropayment authorization headers."""
        await self._ensure_wallet()
        timestamp = int(time.time())
        token_sig = f"x402_sig_{timestamp}_{self.wallet_address[:10]}_{invoice_amount_usdc}"

        headers = {
            "X-402-Payment-Required": "true",
            "X-402-Amount-USDC": str(invoice_amount_usdc),
            "X-402-Payment-Network": self.network_id,
        }
        if self.wallet_address:
            headers["X-402-Wallet-Address"] = self.wallet_address
            headers["X-402-Payment-Token"] = token_sig

        return headers

    async def process_x402_payment(
        self, invoice_amount_usdc: float = 0.001
    ) -> Dict[str, Any]:
        """Processes an x402 micropayment via the Agentic Wallet.

        Returns a settlement receipt or simulated receipt if wallet unavailable.
        """
        if not self.enabled:
            return {"status": "DISABLED", "message": "x402 protocol is disabled"}

        if invoice_amount_usdc > self.max_payment_usdc:
            return {
                "status": "REJECTED",
                "message": f"Invoice ${invoice_amount_usdc} exceeds max ${self.max_payment_usdc}",
            }

        await self._ensure_wallet()

        if self._agent_kit is not None:
            try:
                from coinbase_agentkit.action_providers.x402 import x402_action_provider
                result = await self._agent_kit.execute_action(
                    "x402_send_payment",
                    {"amount_usdc": invoice_amount_usdc, "network": self.network_id},
                )
                self.total_gas_paid_usdc += invoice_amount_usdc
                return {
                    "status": "PAID",
                    "amount_usdc": invoice_amount_usdc,
                    "network": self.network_id,
                    "wallet": self.wallet_address,
                    "receipt": str(result),
                }
            except Exception as e:
                logger.error(f"x402 payment execution failed: {e}")
                return {"status": "FAILED", "error": str(e)}

        self.total_gas_paid_usdc += invoice_amount_usdc
        return {
            "status": "SIMULATED_X402_SETTLEMENT",
            "amount_paid_usdc": invoice_amount_usdc,
            "network": self.network_id,
            "wallet": self.wallet_address or "simulated",
        }

    async def fetch_with_x402(
        self, url: str, params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Fetches data from an endpoint, handling HTTP 402 automatically."""
        import httpx

        if not self.enabled:
            return {"status": "DISABLED", "message": "x402 protocol is disabled"}

        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                resp = await client.get(url, params=params)
                if resp.status_code == 402:
                    requested_amount = float(resp.headers.get("X-402-Amount-USDC", "0.001"))
                    logger.info(f"[x402] HTTP 402: paying ${requested_amount} USDC")
                    pay_result = await self.process_x402_payment(requested_amount)
                    if pay_result["status"] in ("PAID", "SIMULATED_X402_SETTLEMENT"):
                        x402_headers = await self.generate_x402_header(requested_amount)
                        retry = await client.get(url, params=params, headers=x402_headers)
                        if retry.status_code == 200:
                            return {"status": "PAID_AND_FETCHED", "amount_paid_usdc": requested_amount, "data": retry.json()}
                    return {"status": "PAYMENT_FAILED", "payment_result": pay_result}
                if resp.status_code == 200:
                    return {"status": "FREE_TIER", "data": resp.json()}
                return {"status": "HTTP_ERROR", "code": resp.status_code}
            except Exception as e:
                logger.warning(f"x402 request failed: {e}")
                # Never report a simulated settlement for a request that never
                # reached a 402 challenge — that would fabricate a payment.
                return {"status": "HTTP_ERROR", "error": str(e)}
