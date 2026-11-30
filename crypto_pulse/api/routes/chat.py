"""AI Chat Assistant API Endpoint for CryptoPulse with Web Search RAG & Conversation Memory.

Provides conversational AI responses for market intelligence, web research, strategy queries,
and live bot status using Multi-Provider LLM Router (Ollama local/cloud, Groq, OpenRouter).
"""

import json
import asyncio
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from crypto_pulse.llm.router import LLMRouter
from crypto_pulse.mcp.regime_server import RegimeMCPServer
from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer
from crypto_pulse.mcp.web_search import WebSearchProvider
from crypto_pulse.rag.vector_rag import rag_engine
from crypto_pulse.api.middleware.auth import require_api_key
from crypto_pulse.config.settings import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/chat", tags=["chat"])

# Module-level singletons for API route
llm_router = LLMRouter(
    groq_api_key=settings.groq_api_key,
    groq_model=settings.groq_model,
    groq_vision_model=settings.groq_vision_model,
    ollama_base_url=settings.ollama_base_url,
    ollama_model=settings.ollama_model,
    openrouter_api_key=settings.openrouter_api_key,
    openai_api_key=settings.openai_api_key,
    anthropic_api_key=settings.anthropic_api_key,
    preferred_provider=settings.preferred_llm_provider,
)
regime_mcp = RegimeMCPServer()
coingecko_mcp = CoinGeckoMCPServer()
web_search_provider = WebSearchProvider()

SMALL_TALK_PHRASES = {
    "hello", "hi", "hey", "thanks", "thank you", "cool", "you god",
    "good morning", "good evening", "bye", "cool thanks", "thanks you very much"
}


def should_trigger_web_search(message: str) -> bool:
    """Determines if a query requires live web search or is small talk/greeting."""
    clean = message.strip().lower().rstrip("!.,?")
    if clean in SMALL_TALK_PHRASES:
        return False
    # Skip search if it's a very short greeting/acknowledgment without market terms
    words = clean.split()
    if len(words) <= 2 and clean in {"hello", "hi", "hey", "you god", "thanks"}:
        return False
    return True


class ChatMessageItem(BaseModel):
    sender: str = Field(..., json_schema_extra={"example": "user"})
    text: str = Field(..., json_schema_extra={"example": "What is the latest news for Bitcoin?"})


class ChatRequest(BaseModel):
    message: str = Field(..., json_schema_extra={"example": "What is the latest news and market regime for Bitcoin?"})
    history: Optional[List[ChatMessageItem]] = Field(default_factory=list)
    symbol: Optional[str] = Field("BTCUSDT", json_schema_extra={"example": "BTCUSDT"})
    enable_web_search: bool = Field(True, json_schema_extra={"example": True})


class ChatResponse(BaseModel):
    reply: str
    provider: str
    model_used: str
    latency_ms: float
    web_sources: Optional[list] = None


class ChartScanRequest(BaseModel):
    text: Optional[str] = Field("", description="Optional user question/context about the chart")
    image_base64: Optional[str] = Field(None, description="Base64 data URI of a chart screenshot")
    image_mime: Optional[str] = Field("image/png", description="MIME type of the image")
    coin: Optional[str] = Field(None, description="CoinGecko coin id for live-data analysis")
    days: int = Field(7, ge=1, le=90, description="History window in days for live-data analysis")


async def _build_scan_context(question: str) -> str:
    """Shared RAG context (regime + BTC snapshot + vector RAG + web search) for scan endpoint."""
    regime_data = await regime_mcp.fetch_regime()
    market_snapshot = await coingecko_mcp.fetch_market_snapshot(coin_id="bitcoin")
    current_date_str = datetime.now(timezone.utc).strftime("%A, %B %d, %Y")

    rag_hits = rag_engine.query(question, top_k=2)
    rag_str = ""
    if rag_hits:
        rag_str = "\nVector RAG Knowledge:\n" + "\n".join([f"- {h['content']}" for h in rag_hits])

    web_snippets = []
    web_context_str = ""
    if should_trigger_web_search(question):
        web_snippets = await web_search_provider.search_web(question, max_results=2)
        if web_snippets:
            web_context_str = "\nLive Web Search Context:\n" + "\n".join(
                [f"- [{s['source']}]: {s['snippet']}" for s in web_snippets]
            )

    return (
        f"Today's Date: {current_date_str} (UTC).\n"
        f"Current Market Regime: {regime_data.get('regime', 'unknown').upper()} "
        f"({regime_data.get('confidence', 0)}% confidence).\n"
        f"Bitcoin Price: ${market_snapshot.get('price_usd', 0):,.2f}.\n"
        f"{rag_str}\n"
        f"{web_context_str}\n"
    ), [s["source"] for s in web_snippets]


CHART_SYSTEM_PROMPT = (
    "You are CryptoPulse AI, an expert cryptocurrency technical analyst.\n"
    "{context}"
    "INSTRUCTIONS — analyze the provided chart image and respond as a professional trader:\n"
    "1. Identify the timeframe and the asset if visible.\n"
    "2. Describe the current trend (up/down/sideways), momentum, and key price levels (support/resistance).\n"
    "3. Point out visible chart patterns (triangles, head & shoulders, breakouts, double tops/bottoms).\n"
    "4. Comment on volume, volatility, and any indicators visible on the chart.\n"
    "5. State a clear, actionable outlook with realistic price targets and risks.\n"
    "6. If you cannot read the chart clearly, say so honestly and note what data is missing.\n"
    "Keep the analysis concise (under 250 words) and professional."
)

LIVE_DATA_SYSTEM_PROMPT = (
    "You are CryptoPulse AI, an expert cryptocurrency technical analyst.\n"
    "{context}"
    "INSTRUCTIONS — analyze the price series below and respond as a professional trader:\n"
    "1. Describe the trend, momentum, and volatility of the series.\n"
    "2. Identify support/resistance levels and any patterns (breakouts, consolidation, exhaustion).\n"
    "3. Note the overall market regime provided above.\n"
    "4. State a clear, actionable outlook with realistic price targets and risks.\n"
    "Keep the analysis concise (under 200 words) and professional.\n\n"
    "Price series (timestamp → price USD):\n"
    "{series}"
)


@router.post("/scan", response_model=ChatResponse, dependencies=[Depends(require_api_key)])
async def chart_scan_endpoint(payload: ChartScanRequest) -> ChatResponse:
    """Protected chart/image analysis endpoint with RAG context."""
    question = (payload.text or "").strip() or "Analyze this cryptocurrency chart."
    try:
        context_str, web_sources = await _build_scan_context(question)

        if payload.image_base64:
            system_prompt = CHART_SYSTEM_PROMPT.format(context=context_str)
            llm_res = llm_router.generate_vision(
                system_prompt=system_prompt,
                user_prompt=question,
                image_base64=payload.image_base64,
                mime=payload.image_mime or "image/png",
            )
        elif payload.coin:
            cg = CoinGeckoMCPServer(api_key=settings.coingecko_api_key)
            history = await cg.fetch_market_history(payload.coin.lower(), payload.days)
            prices = history.get("prices", [])
            series_lines = [f"- {idx}: {price:.6f}" for idx, (_, price) in enumerate(prices)]
            series_str = "\n".join(series_lines[:180]) or "No price data available."
            system_prompt = LIVE_DATA_SYSTEM_PROMPT.format(context=context_str, series=series_str)
            user_prompt = (
                f"Analyze {payload.coin} over the last {payload.days} days. "
                f"Market regime: context above. Question: {question}"
            )
            llm_res = llm_router.generate(system_prompt=system_prompt, user_prompt=user_prompt)
        else:
            return ChatResponse(
                reply="Please attach a chart screenshot or provide a coin id for live-data analysis.",
                provider="none",
                model_used="none",
                latency_ms=0,
                web_sources=None,
            )

        return ChatResponse(
            reply=llm_res.content,
            provider=llm_res.provider,
            model_used=llm_res.model_used,
            latency_ms=llm_res.latency_ms,
            web_sources=web_sources or None,
        )
    except Exception as e:
        logger.error(f"Chart scan error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("", response_model=ChatResponse)
async def chat_assistant_endpoint(payload: ChatRequest) -> ChatResponse:
    """Conversational AI Assistant endpoint for market queries, web search, vector RAG, and bot intelligence."""
    try:
        # 1. Fetch real-time market context
        regime_data = await regime_mcp.fetch_regime()
        market_snapshot = await coingecko_mcp.fetch_market_snapshot(coin_id="bitcoin")
        current_date_str = datetime.now(timezone.utc).strftime("%A, %B %d, %Y")

        # 2. Vector RAG Search Context
        rag_hits = rag_engine.query(payload.message, top_k=2)
        rag_str = ""
        if rag_hits:
            rag_str = "\nVector RAG Knowledge:\n" + "\n".join([f"- {h['content']}" for h in rag_hits])

        # 3. Web Search RAG context injection (with smart small talk filtering)
        web_snippets = []
        web_context_str = ""
        need_search = payload.enable_web_search and should_trigger_web_search(payload.message)

        if need_search:
            web_snippets = await web_search_provider.search_web(payload.message, max_results=3)
            if web_snippets:
                web_context_str = "\nLive Web Search Context:\n" + "\n".join(
                    [f"- [{s['source']}]: {s['snippet']}" for s in web_snippets]
                )

        # 4. Format Multi-Turn Conversation History
        history_str = ""
        if payload.history:
            turns = [
                f"{'User' if item.sender == 'user' else 'Assistant'}: {item.text}"
                for item in payload.history[-6:]
            ]
            history_str = "\nRecent Conversation History:\n" + "\n".join(turns) + "\n"

        system_prompt = (
            "You are CryptoPulse AI, an expert agentic crypto trading assistant.\n"
            f"Today's Date: {current_date_str} (UTC).\n"
            f"Current Market Regime: {regime_data.get('regime', 'unknown').upper()} "
            f"({regime_data.get('confidence', 0)}% confidence).\n"
            f"Bitcoin Price: ${market_snapshot.get('price_usd', 0):,.2f}.\n"
            f"{rag_str}\n"
            f"{web_context_str}\n"
            f"{history_str}\n"
            "INSTRUCTIONS:\n"
            "1. Maintain multi-turn context continuity using Recent Conversation History when relevant.\n"
            "2. Respond naturally and politely to greetings or general chat.\n"
            "3. Synthesize Vector RAG SOPs and Live Web Search Context into concise, actionable insights.\n"
            "4. Keep responses clear, professional, and mathematically sound."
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


@router.get("/stream")
async def chat_assistant_stream(message: str, enable_web_search: bool = True):
    """Server-Sent Events (SSE) streaming endpoint for real-time trader UI token delivery."""
    async def event_generator():
        yield "data: {\"type\": \"start\"}\n\n"
        
        web_snippets = []
        if enable_web_search and should_trigger_web_search(message):
            web_snippets = await web_search_provider.search_web(message, max_results=2)
            
        web_str = "\n".join([f"- [{s['source']}]: {s['snippet']}" for s in web_snippets]) if web_snippets else ""
        rag_hits = rag_engine.query(message, top_k=2)
        rag_str = "\n".join([f"- {h['content']}" for h in rag_hits]) if rag_hits else ""
        
        system_prompt = (
            "You are CryptoPulse AI trading assistant.\n"
            f"{rag_str}\n{web_str}\nProvide a direct, helpful answer."
        )
        llm_res = llm_router.generate(system_prompt, message)
        
        # Stream output token/word by word via SSE
        tokens = llm_res.content.split(" ")
        for token in tokens:
            data_payload = json.dumps({"chunk": token + " "})
            yield f"data: {data_payload}\n\n"
            await asyncio.sleep(0.01)

        yield "data: {\"type\": \"end\"}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")

