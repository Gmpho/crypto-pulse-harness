"""Tests for Multi-Provider LLM Router."""

import pytest
from crypto_pulse.llm.router import LLMRouter, LLMResponse


def test_llm_router_init():
    router = LLMRouter()
    assert router.openai_model == "gpt-4o"
    assert router.anthropic_model == "claude-sonnet-4-20250514"
    assert router.groq_model == "openai/gpt-oss-120b"
    assert router.max_retries == 2


def test_llm_router_no_keys_returns_unavailable(monkeypatch):
    # Ensure no provider is accidentally enabled by environment variables
    # (Docker/CI may inject real keys via env_file).
    for key in ("GROQ_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    router = LLMRouter(
        groq_api_key="",
        ollama_base_url="http://127.0.0.1:1",
        openrouter_api_key="",
        openai_api_key="",
        anthropic_api_key="",
    )
    resp = router.generate("system", "user")
    assert isinstance(resp, LLMResponse)
    assert "UNAVAILABLE" in resp.content
    assert resp.provider == "fallback"


def test_llm_response_dataclass():
    resp = LLMResponse(
        content="test", model_used="gpt-4o", provider="openai",
        latency_ms=100.0, tokens_in=50, tokens_out=10,
    )
    assert resp.content == "test"
    assert resp.model_used == "gpt-4o"
    assert resp.provider == "openai"
    assert resp.latency_ms == 100.0
    assert resp.tokens_in == 50
    assert resp.tokens_out == 10
