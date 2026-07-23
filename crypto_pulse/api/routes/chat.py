"""AI Chat Assistant API Endpoint for CryptoPulse.

Provides conversational AI responses for market intelligence, strategy queries,
and live bot status using Multi-Provider LLM Router & MCP context.
"""

import logging
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from crypto_pulse.llm.router import LLMRouter
from crypto_pulse.mcp.regime_server import RegimeMCPServer
from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/chat", tags=["chat"])

# Module-level singletons for API route
llm_router = LLMRouter()
regime_mcp = RegimeMCPServer()
coingecko_mcp = CoinGeckoMCPServer()


class ChatRequest(BaseModel):
    message: str = Field(..., example="What is the current market regime for Bitcoin?")
    symbol: Optional[str] = Field("BTCUSDT", example="BTCUSDT")


class ChatResponse(BaseModel):
    reply: str
    provider: str
    model_used: str
    latency_ms: float


@router.post("", response_model=ChatResponse)
async def chat_assistant_endpoint(payload: ChatRequest) -> ChatResponse:
    """Conversational AI Assistant endpoint for market queries and bot intelligence."""
    try:
        # Fetch real-time market context to inject into RAG prompt
        regime_data = await regime_mcp.fetch_regime()
        market_snapshot = await coingecko_mcp.fetch_market_snapshot(coin_id="bitcoin")

        system_prompt = (
            "You are CryptoPulse AI, an expert agentic crypto trading assistant.\n"
            f"Current Market Regime: {regime_data.get('regime', 'unknown').upper()} "
            f"({regime_data.get('confidence', 0)}% confidence).\n"
            f"Bitcoin Price: ${market_snapshot.get('price_usd', 0):,.2f}.\n"
            "Provide helpful, concise, and mathematically sound market insights."
        )

        user_prompt = payload.message

        # Route through Multi-Provider LLM Router (Groq -> OpenAI -> Anthropic -> OpenRouter -> Ollama)
        llm_res = llm_router.generate(system_prompt=system_prompt, user_prompt=user_prompt)

        return ChatResponse(
            reply=llm_res.content,
            provider=llm_res.provider,
            model_used=llm_res.model_used,
            latency_ms=llm_res.latency_ms,
        )

    except Exception as e:
        logger.error(f"Chat assistant error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
