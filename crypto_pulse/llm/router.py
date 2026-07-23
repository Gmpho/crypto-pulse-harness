"""Multi-Provider LLM Router with automatic failover.

Primary: OpenAI GPT-4o
Fallback: Anthropic Claude Sonnet
Detects rate limits, timeouts, and API errors transparently.
"""

import logging
import time
from typing import Optional, Literal
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    content: str
    model_used: str
    provider: Literal["openai", "anthropic", "fallback"]
    latency_ms: float
    tokens_in: int = 0
    tokens_out: int = 0


class LLMRouter:
    """Routes LLM calls to primary provider with automatic fallback."""

    def __init__(
        self,
        openai_api_key: str = "",
        anthropic_api_key: str = "",
        openai_model: str = "gpt-4o",
        anthropic_model: str = "claude-sonnet-4-20250514",
        max_retries: int = 2,
    ):
        self.openai_api_key = openai_api_key
        self.anthropic_api_key = anthropic_api_key
        self.openai_model = openai_model
        self.anthropic_model = anthropic_model
        self.max_retries = max_retries

        self._openai_client = None
        self._anthropic_client = None

    def _init_openai(self):
        if self._openai_client is None and self.openai_api_key:
            from openai import OpenAI
            self._openai_client = OpenAI(api_key=self.openai_api_key)

    def _init_anthropic(self):
        if self._anthropic_client is None and self.anthropic_api_key:
            from anthropic import Anthropic
            self._anthropic_client = Anthropic(api_key=self.anthropic_api_key)

    def _call_openai(self, system_prompt: str, user_prompt: str) -> Optional[LLMResponse]:
        self._init_openai()
        if not self._openai_client:
            return None
        start = time.monotonic()
        for attempt in range(self.max_retries + 1):
            try:
                resp = self._openai_client.chat.completions.create(
                    model=self.openai_model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.3,
                    timeout=30,
                )
                latency = (time.monotonic() - start) * 1000
                choice = resp.choices[0]
                return LLMResponse(
                    content=choice.message.content or "",
                    model_used=self.openai_model,
                    provider="openai",
                    latency_ms=round(latency, 1),
                    tokens_in=resp.usage.prompt_tokens if resp.usage else 0,
                    tokens_out=resp.usage.completion_tokens if resp.usage else 0,
                )
            except Exception as e:
                logger.warning(f"OpenAI attempt {attempt + 1} failed: {e}")
                if attempt < self.max_retries:
                    time.sleep(2 ** attempt)
        return None

    def _call_anthropic(self, system_prompt: str, user_prompt: str) -> Optional[LLMResponse]:
        self._init_anthropic()
        if not self._anthropic_client:
            return None
        start = time.monotonic()
        for attempt in range(self.max_retries + 1):
            try:
                resp = self._anthropic_client.messages.create(
                    model=self.anthropic_model,
                    system=system_prompt,
                    messages=[{"role": "user", "content": user_prompt}],
                    max_tokens=1024,
                    temperature=0.3,
                )
                latency = (time.monotonic() - start) * 1000
                return LLMResponse(
                    content=resp.content[0].text if resp.content else "",
                    model_used=self.anthropic_model,
                    provider="anthropic",
                    latency_ms=round(latency, 1),
                    tokens_in=resp.usage.input_tokens if resp.usage else 0,
                    tokens_out=resp.usage.output_tokens if resp.usage else 0,
                )
            except Exception as e:
                logger.warning(f"Anthropic attempt {attempt + 1} failed: {e}")
                if attempt < self.max_retries:
                    time.sleep(2 ** attempt)
        return None

    def generate(
        self, system_prompt: str, user_prompt: str
    ) -> LLMResponse:
        """Generate with primary OpenAI, fallback to Anthropic on failure."""
        result = self._call_openai(system_prompt, user_prompt)
        if result is not None:
            return result

        logger.info("OpenAI failed, falling back to Anthropic.")
        result = self._call_anthropic(system_prompt, user_prompt)
        if result is not None:
            result.provider = "fallback"
            return result

        return LLMResponse(
            content="LLM_UNAVAILABLE: Both OpenAI and Anthropic providers failed.",
            model_used="none",
            provider="fallback",
            latency_ms=0,
        )
