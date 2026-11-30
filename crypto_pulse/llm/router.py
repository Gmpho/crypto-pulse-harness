"""Multi-Provider LLM Router with automatic failover across 5 AI backends.

Supported Providers:
1. Groq (sub-100ms ultra-fast inference)
2. Ollama (local private offline LLM)
3. OpenRouter (unified multi-model gateway)
4. OpenAI (GPT-4o primary)
5. Anthropic (Claude Sonnet fallback)
"""

import logging
import os
import time
import httpx
from typing import Optional, Literal
from dataclasses import dataclass

logger = logging.getLogger(__name__)

PLACEHOLDER_MARKERS = ("your_", "_here", "changeme", "xxx")


def _is_placeholder_key(key: str) -> bool:
    """Detects unconfigured placeholder keys like 'your_openai_api_key_here'."""
    if not key:
        return True
    kl = key.strip().lower()
    return any(m in kl for m in PLACEHOLDER_MARKERS)


@dataclass
class LLMResponse:
    content: str
    model_used: str
    provider: Literal["groq", "ollama", "openrouter", "openai", "anthropic", "fallback"]
    latency_ms: float
    tokens_in: int = 0
    tokens_out: int = 0


class LLMRouter:
    """Routes LLM calls across Groq, Ollama, OpenRouter, OpenAI, and Anthropic."""

    def __init__(
        self,
        groq_api_key: str = "",
        ollama_base_url: str = "",
        openrouter_api_key: str = "",
        openai_api_key: str = "",
        anthropic_api_key: str = "",
        groq_model: str = "openai/gpt-oss-120b",
        groq_vision_model: str = "qwen/qwen3.8-27b",
        ollama_model: str = "qwen2.5:1.5b",
        openrouter_model: str = "deepseek/deepseek-r1",
        openai_model: str = "gpt-4o",
        anthropic_model: str = "claude-sonnet-4-20250514",
        preferred_provider: str = "auto",
        max_retries: int = 2,
    ):
        self.groq_api_key = groq_api_key or os.getenv("GROQ_API_KEY", "")
        self.ollama_base_url = ollama_base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.openrouter_api_key = openrouter_api_key or os.getenv("OPENROUTER_API_KEY", "")
        self.openai_api_key = openai_api_key or os.getenv("OPENAI_API_KEY", "")
        self.anthropic_api_key = anthropic_api_key or os.getenv("ANTHROPIC_API_KEY", "")


        self.groq_model = groq_model or os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        self.groq_vision_model = groq_vision_model or os.getenv("GROQ_VISION_MODEL", "qwen/qwen3.8-27b")
        self.ollama_model = ollama_model or os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b")
        self.openrouter_model = openrouter_model
        self.openai_model = openai_model
        self.anthropic_model = anthropic_model
        self.preferred_provider = preferred_provider
        self.max_retries = max_retries

        self._openai_client = None
        self._anthropic_client = None

    def _call_groq(self, system_prompt: str, user_prompt: str) -> Optional[LLMResponse]:
        if _is_placeholder_key(self.groq_api_key):
            return None
        start = time.monotonic()
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.groq_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.groq_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.3,
        }
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(url, headers=headers, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    latency = (time.monotonic() - start) * 1000
                    content = data["choices"][0]["message"]["content"]
                    usage = data.get("usage", {})
                    logger.info(f"[LLM Router] Groq success in {latency:.1f}ms")
                    return LLMResponse(
                        content=content,
                        model_used=self.groq_model,
                        provider="groq",
                        latency_ms=round(latency, 1),
                        tokens_in=usage.get("prompt_tokens", 0),
                        tokens_out=usage.get("completion_tokens", 0),
                    )
                else:
                    logger.warning(
                        f"[LLM Router] Groq failed HTTP {resp.status_code} "
                        f"(model={self.groq_model}): {resp.text[:300]}"
                    )
        except Exception as e:
            logger.warning(f"[LLM Router] Groq attempt failed: {e}")
        return None

    @staticmethod
    def _strip_think(text: str) -> str:
        """Removes <think>...</think> reasoning blocks some models emit."""
        if not text:
            return text
        import re
        cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
        return cleaned.strip()

    def generate_vision(self, system_prompt: str, user_prompt: str, image_base64: str, mime: str = "image/png") -> LLMResponse:
        """Sends an image alongside a prompt to a vision-capable model (Groq qwen)."""
        if not self.groq_api_key:
            return LLMResponse(
                content="VISION_UNAVAILABLE: GROQ_API_KEY not set.",
                model_used="none",
                provider="fallback",
                latency_ms=0,
            )
        if not image_base64:
            return LLMResponse(
                content="VISION_UNAVAILABLE: No image provided.",
                model_used="none",
                provider="fallback",
                latency_ms=0,
            )

        start = time.monotonic()
        data_uri = image_base64 if image_base64.startswith("data:") else f"data:{mime};base64,{image_base64}"
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.groq_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.groq_vision_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_prompt},
                        {"type": "image_url", "image_url": {"url": data_uri}},
                    ],
                },
            ],
            "temperature": 0.3,
        }
        try:
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(url, headers=headers, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    latency = (time.monotonic() - start) * 1000
                    content = self._strip_think(data["choices"][0]["message"]["content"])
                    usage = data.get("usage", {})
                    logger.info(f"[LLM Router] Groq vision ({self.groq_vision_model}) success in {latency:.1f}ms")
                    return LLMResponse(
                        content=content,
                        model_used=self.groq_vision_model,
                        provider="groq",
                        latency_ms=round(latency, 1),
                        tokens_in=usage.get("prompt_tokens", 0),
                        tokens_out=usage.get("completion_tokens", 0),
                    )
                else:
                    logger.warning(f"[LLM Router] Groq vision failed with HTTP {resp.status_code}: {resp.text[:300]}")
        except Exception as e:
            logger.warning(f"[LLM Router] Groq vision attempt failed: {e}")
        return LLMResponse(
            content="VISION_UNAVAILABLE: The vision model could not analyze the image.",
            model_used="none",
            provider="fallback",
            latency_ms=round((time.monotonic() - start) * 1000, 1),
        )

    def _call_ollama(self, system_prompt: str, user_prompt: str) -> Optional[LLMResponse]:
        start = time.monotonic()
        url = f"{self.ollama_base_url}/api/chat"
        payload = {
            "model": self.ollama_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
        }
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(url, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    latency = (time.monotonic() - start) * 1000
                    content = data.get("message", {}).get("content", "")
                    logger.info(f"[LLM Router] Ollama local success in {latency:.1f}ms")
                    return LLMResponse(
                        content=content,
                        model_used=self.ollama_model,
                        provider="ollama",
                        latency_ms=round(latency, 1),
                    )
        except Exception as e:
            logger.debug(f"[LLM Router] Ollama local unavailable: {e}")
        return None

    def _call_openrouter(self, system_prompt: str, user_prompt: str) -> Optional[LLMResponse]:
        if _is_placeholder_key(self.openrouter_api_key):
            return None
        start = time.monotonic()
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.openrouter_api_key}",
            "HTTP-Referer": "https://cryptopulse.ai",
            "X-Title": "CryptoPulse AI Engine",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.openrouter_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(url, headers=headers, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    latency = (time.monotonic() - start) * 1000
                    content = data["choices"][0]["message"]["content"]
                    usage = data.get("usage", {})
                    logger.info(f"[LLM Router] OpenRouter success in {latency:.1f}ms")
                    return LLMResponse(
                        content=content,
                        model_used=self.openrouter_model,
                        provider="openrouter",
                        latency_ms=round(latency, 1),
                        tokens_in=usage.get("prompt_tokens", 0),
                        tokens_out=usage.get("completion_tokens", 0),
                    )
        except Exception as e:
            logger.warning(f"[LLM Router] OpenRouter failed: {e}")
        return None

    def _call_openai(self, system_prompt: str, user_prompt: str) -> Optional[LLMResponse]:
        if _is_placeholder_key(self.openai_api_key):
            return None
        start = time.monotonic()
        if self._openai_client is None:
            from openai import OpenAI
            self._openai_client = OpenAI(api_key=self.openai_api_key)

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
        return None

    def _call_anthropic(self, system_prompt: str, user_prompt: str) -> Optional[LLMResponse]:
        if _is_placeholder_key(self.anthropic_api_key):
            return None
        start = time.monotonic()
        if self._anthropic_client is None:
            from anthropic import Anthropic
            self._anthropic_client = Anthropic(api_key=self.anthropic_api_key)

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
        return None

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        """Routes prompt to available AI provider using smart priority order."""
        if self.preferred_provider == "groq":
            res = self._call_groq(system_prompt, user_prompt)
            if res: return res
        elif self.preferred_provider == "ollama":
            res = self._call_ollama(system_prompt, user_prompt)
            if res: return res
        elif self.preferred_provider == "openrouter":
            res = self._call_openrouter(system_prompt, user_prompt)
            if res: return res

        # Automatic Priority Order: Groq -> OpenAI -> Anthropic -> OpenRouter -> Ollama
        for provider_func in [
            self._call_groq,
            self._call_openai,
            self._call_anthropic,
            self._call_openrouter,
            self._call_ollama,
        ]:
            res = provider_func(system_prompt, user_prompt)
            if res:
                return res

        return LLMResponse(
            content="LLM_UNAVAILABLE: All 5 AI model backends (Groq, OpenAI, Anthropic, OpenRouter, Ollama) failed.",
            model_used="none",
            provider="fallback",
            latency_ms=0,
        )
