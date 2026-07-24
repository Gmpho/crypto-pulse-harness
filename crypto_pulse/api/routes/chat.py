"""AI Chat Assistant API Endpoint for CryptoPulse with Web Search RAG & 8GB RAM Optimization.

Provides conversational AI responses for market intelligence, web research, strategy queries,
and live bot status using Multi-Provider LLM Router (Ollama local/cloud, Groq, OpenRouter).
"""

import logging
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from crypto_pulse.llm.router import LLMRouter
from crypto_pulse.mcp.regime_server import RegimeMCPServer
from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer
from crypto_pulse.mcp.web_search import WebSearchProvider

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/chat", tags=["chat"])

# Module-level singletons for API route
llm_router = LLMRouter(ollama_model="tinyllama")
regime_mcp = RegimeMCPServer()
coingecko_mcp = CoinGeckoMCPServer()
web_search_provider = WebSearchProvider()


class ChatRequest(BaseModel):
    message: str = Field(..., json_schema_extra={"example": "What is the latest news and market regime for Bitcoin?"})
    symbol: Optional[str] = Field("BTCUSDT", json_schema_extra={"example": "BTCUSDT"})
    enable_web_search: bool = Field(True, json_schema_extra={"example": True})


class ChatResponse(BaseModel):
    reply: str
    provider: str
    model_used: str
    latency_ms: float
    web_sources: Optional[list] = None


@router.post("", response_model=ChatResponse)
async def chat_assistant_endpoint(payload: ChatRequest) -> ChatResponse:
    """Conversational AI Assistant endpoint for market queries, web search, and bot intelligence."""
    try:
        # 1. Fetch real-time market context
        regime_data = await regime_mcp.fetch_regime()
        market_snapshot = await coingecko_mcp.fetch_market_snapshot(coin_id="bitcoin")

        # 2. Web Search RAG context injection
        web_snippets = []
        web_context_str = ""
        if payload.enable_web_search:
            web_snippets = await web_search_provider.search_web(payload.message, max_results=3)
            if web_snippets:
                web_context_str = "\nLive Web Search Context:\n" + "\n".join(
                    [f"- [{s['source']}]: {s['snippet']}" for s in web_snippets]
                )

        system_prompt = (
            "You are CryptoPulse AI, an expert agentic crypto trading assistant.\n"
            f"Current Market Regime: {regime_data.get('regime', 'unknown').upper()} "
            f"({regime_data.get('confidence', 0)}% confidence).\n"
            f"Bitcoin Price: ${market_snapshot.get('price_usd', 0):,.2f}.\n"
            f"{web_context_str}\n"
            "INSTRUCTIONS:\n"
            "1. When Live Web Search Context is provided above, directly synthesize those specific live news headlines and information into your response.\n"
            "2. Cite the news topics or findings accurately.\n"
            "3. Keep responses concise, clear, and mathematically sound."
        )

        user_prompt = payload.message

        # Route through Multi-Provider LLM Router (Groq -> OpenAI -> Anthropic -> OpenRouter -> Ollama)
        llm_res = llm_router.generate(system_prompt=system_prompt, user_prompt=user_prompt)

        return ChatResponse(
            reply=llm_res.content,
            provider=llm_res.provider,
            model_used=llm_res.model_used,
            latency_ms=llm_res.latency_ms,
            web_sources=[s["source"] for s in web_snippets] if web_snippets else None,
        )

    except Exception as e:
        logger.error(f"Chat assistant error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
