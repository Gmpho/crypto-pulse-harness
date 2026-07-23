"""Tests for WebSocket streaming module."""

import pytest
from crypto_pulse.streaming.websocket_stream import WebSocketStreamer


@pytest.mark.asyncio
async def test_websocket_init():
    streamer = WebSocketStreamer(pairs=["btcusdt"])
    assert streamer.pairs == ["btcusdt"]
    assert streamer._running is False
    assert len(streamer._callbacks) == 0


@pytest.mark.asyncio
async def test_websocket_start_stop():
    streamer = WebSocketStreamer(pairs=["btcusdt"])
    await streamer.start()
    assert streamer._running is True
    await streamer.stop()
    assert streamer._running is False


def test_websocket_price_cache():
    streamer = WebSocketStreamer()
    assert streamer.get_price("btcusdt") is None
    assert streamer.get_all_prices() == {}
