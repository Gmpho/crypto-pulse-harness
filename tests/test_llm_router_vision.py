"""Tests for vision-capable generate_vision in the LLM Router."""

import pytest
from unittest.mock import patch, MagicMock

from crypto_pulse.llm.router import LLMRouter, LLMResponse


class FakeResponse:
    def __init__(self, status_code, json_data=None):
        self.status_code = status_code
        self._json = json_data or {}
        self.text = str(json_data or {})

    def json(self):
        return self._json


class FakeClient:
    def __init__(self, response):
        self._response = response
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def post(self, url, headers, json):
        self.calls.append((url, headers, json))
        return self._response


def _fake_success_client():
    return FakeClient(
        FakeResponse(
            200,
            {
                "choices": [{"message": {"content": "<think>some reasoning</think>\nThe image is red."}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 20},
            },
        )
    )


def test_generate_vision_no_api_key_returns_unavailable():
    router = LLMRouter()
    resp = router.generate_vision("sys", "user", "aGVsbG8=", "image/png")
    assert isinstance(resp, LLMResponse)
    assert resp.provider == "fallback"
    assert "VISION_UNAVAILABLE" in resp.content


def test_generate_vision_no_image_returns_unavailable():
    router = LLMRouter()
    resp = router.generate_vision("sys", "user", "", "image/png")
    assert resp.provider == "fallback"
    assert "VISION_UNAVAILABLE" in resp.content


def test_generate_vision_success_strips_think_blocks():
    router = LLMRouter(groq_api_key="test-key")
    client = _fake_success_client()
    with patch("httpx.Client", return_value=client):
        resp = router.generate_vision("sys", "user", "aGVsbG8=", "image/png")
    assert resp.provider == "groq"
    assert resp.model_used == "qwen/qwen3.6-27b"
    assert "<think>" not in resp.content
    assert "The image is red." in resp.content
    assert resp.tokens_in == 100
    assert resp.tokens_out == 20


def test_generate_vision_builds_data_uri_payload():
    router = LLMRouter(groq_api_key="test-key")
    client = _fake_success_client()
    with patch("httpx.Client", return_value=client):
        router.generate_vision("sys", "user", "aGVsbG8=", "image/png")
    _, _, payload = client.calls[0]
    assert payload["model"] == "qwen/qwen3.6-27b"
    content = payload["messages"][1]["content"]
    assert content[0]["type"] == "text"
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"] == "data:image/png;base64,aGVsbG8="


def test_generate_vision_accepts_existing_data_uri():
    router = LLMRouter(groq_api_key="test-key")
    client = _fake_success_client()
    uri = "data:image/jpeg;base64,aGVsbG8="
    with patch("httpx.Client", return_value=client):
        router.generate_vision("sys", "user", uri, "image/jpeg")
    _, _, payload = client.calls[0]
    url = payload["messages"][1]["content"][1]["image_url"]["url"]
    assert url == uri


def test_generate_vision_http_error_falls_back():
    router = LLMRouter(groq_api_key="test-key")
    client = FakeClient(FakeResponse(503, {"error": {"message": "over capacity"}}))
    with patch("httpx.Client", return_value=client):
        resp = router.generate_vision("sys", "user", "aGVsbG8=", "image/png")
    assert resp.provider == "fallback"
    assert "VISION_UNAVAILABLE" in resp.content


def test_generate_vision_exception_falls_back():
    router = LLMRouter(groq_api_key="test-key")

    class RaisingClient:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers, json):
            raise TimeoutError("boom")

    with patch("httpx.Client", return_value=RaisingClient()):
        resp = router.generate_vision("sys", "user", "aGVsbG8=", "image/png")
    assert resp.provider == "fallback"
    assert "VISION_UNAVAILABLE" in resp.content


def test_strip_think_removes_nested_and_keeps_rest():
    router = LLMRouter()
    text = "<think>reasoning\nline</think>\nAnswer here.\n<think>another</think> trailing"
    assert router._strip_think(text) == "Answer here.\n trailing"


def test_strip_think_empty():
    assert LLMRouter()._strip_think("") == ""
    assert LLMRouter()._strip_think(None) is None
