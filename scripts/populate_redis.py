"""Populate Redis with live sample data for CryptoPulse queues and streams.

Usage:
    python scripts/populate_redis.py                       # default: redis:6379 (Docker)
    python scripts/populate_redis.py --redis redis://redis:6379/0
    REDIS_PASSWORD=... python scripts/populate_redis.py    # with auth
"""

import json
import os
import time
import uuid
import argparse
import redis

PREFIX = "task_queue"
STREAM = "stream:trade_events"

_HOST = os.getenv("REDIS_HOST", "redis")
_PORT = os.getenv("REDIS_PORT", "6379")
_PASSWORD = os.getenv("REDIS_PASSWORD", "")

_DEFAULT_URL = (
    f"redis://:{_PASSWORD}@{_HOST}:{_PORT}/0"
    if _PASSWORD
    else f"redis://{_HOST}:{_PORT}/0"
)

SAMPLE_EVENTS = [
    ("trade_executed", {"symbol": "BTCUSDT", "side": "buy", "qty": 0.01, "price": 67500}),
    ("trade_executed", {"symbol": "ETHUSDT", "side": "sell", "qty": 0.1, "price": 3450}),
    ("regime_update", {"regime": "neutral", "confidence": 0.72}),
    ("shield_trigger", {"stance": "defensive", "reason": "volatility spike"}),
    ("signal_generated", {"strategy": "AroonStrategy", "direction": "long", "score": 0.65}),
    ("whale_alert", {"token": "BTC", "value_usd": 2_500_000, "direction": "exchange_outflow"}),
]

SAMPLE_TASKS = [
    ("critical", "halt_trading", {"reason": "circuit_breaker"}),
    ("trading", "execute_arb", {"pair": "BTCUSDT", "budget": 50}),
    ("trading", "rebalance_portfolio", {"target_btc_pct": 0.3}),
    ("routine", "sync_market_data", {"coins": ["bitcoin", "ethereum"]}),
    ("routine", "generate_report", {"type": "daily_pnl"}),
    ("routine", "cleanup_logs", {"older_than_days": 7}),
]


def populate(redis_url: str, count: int = 5):
    r = redis.from_url(redis_url, decode_responses=True)

    # Flush for clean demo state
    r.flushdb()
    print(f"Connected to {redis_url}")

    # Push events to stream
    for _ in range(count):
        for event_type, data in SAMPLE_EVENTS:
            r.xadd(STREAM, {
                "event_type": event_type,
                "data": json.dumps(data),
                "message_id": str(uuid.uuid4()),
                "timestamp": str(time.time()),
            })
    print(f"Pushed {len(SAMPLE_EVENTS) * count} events to {STREAM}")

    # Enqueue tasks
    for priority, handler, payload in SAMPLE_TASKS:
        task = {
            "id": str(uuid.uuid4()),
            "handler": handler,
            "payload": json.dumps(payload),
            "priority": priority,
            "created_at": str(time.time()),
        }
        key = f"{PREFIX}:{priority}"
        r.lpush(key, json.dumps(task))
    print(f"Enqueued {len(SAMPLE_TASKS)} tasks across queues")

    # Create some completed task hashes
    for i in range(3):
        tid = str(uuid.uuid4())
        r.hset(f"{PREFIX}:completed", tid, json.dumps({
            "task_id": tid,
            "handler": "completed_arb",
            "completed_at": time.time() - i * 60,
        }))
    print("Created 3 completed task records")

    # Print summary
    depths = {
        "critical": r.llen(f"{PREFIX}:critical"),
        "trading": r.llen(f"{PREFIX}:trading"),
        "routine": r.llen(f"{PREFIX}:routine"),
    }
    stream_len = r.xlen(STREAM)
    print(f"\nRedis state after population:")
    print(f"  Queue depths: {depths}")
    print(f"  Stream length: {stream_len}")
    print(f"\nOpen Redis Insight at http://localhost:5540/ and browse the keys!")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Populate Redis with sample CryptoPulse data")
    parser.add_argument("--redis", default=_DEFAULT_URL, help="Redis URL (defaults from env REDIS_HOST/PORT/PASSWORD)")
    parser.add_argument("--count", type=int, default=5, help="Event repeat count")
    args = parser.parse_args()
    populate(args.redis, args.count)
