"""Tests for x402 Payment Client with Agentic Wallet."""

import pytest
from crypto_pulse.x402.payment_client import X402PaymentClient


@pytest.mark.asyncio
async def test_x402_client_init():
    client = X402PaymentClient(enabled=True)
    assert client.enabled is True
    assert client.network_id == "base-sepolia"
    assert client.max_payment_usdc == 0.1


@pytest.mark.asyncio
async def test_x402_generate_header():
    client = X402PaymentClient(enabled=True)
    headers = await client.generate_x402_header(0.005)
    assert "X-402-Payment-Required" in headers
    assert "X-402-Amount-USDC" in headers
    assert headers["X-402-Amount-USDC"] == "0.005"


@pytest.mark.asyncio
async def test_x402_process_payment_simulated():
    client = X402PaymentClient(enabled=True)
    result = await client.process_x402_payment(0.001)
    assert result["status"] == "SIMULATED_X402_SETTLEMENT"
    assert result["amount_paid_usdc"] == 0.001
    assert client.total_gas_paid_usdc > 0


@pytest.mark.asyncio
async def test_x402_disabled():
    client = X402PaymentClient(enabled=False)
    result = await client.process_x402_payment(0.001)
    assert result["status"] == "DISABLED"


@pytest.mark.asyncio
async def test_x402_exceeds_max():
    client = X402PaymentClient(enabled=True, max_payment_usdc=0.05)
    result = await client.process_x402_payment(1.0)
    assert result["status"] == "REJECTED"
