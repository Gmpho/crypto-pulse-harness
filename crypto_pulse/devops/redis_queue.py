"""Redis-backed priority queue implementing TaskQueueBackend."""

import json
import os
import time
import uuid
import logging
from typing import Optional
from crypto_pulse.devops.priority_queue import (
    TaskQueueBackend, Task, Priority, StreamEvent,
)

logger = logging.getLogger(__name__)

_REDIS_HOST = os.getenv("REDIS_HOST", "redis")
_REDIS_PORT = os.getenv("REDIS_PORT", "6379")
_REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "")

if _REDIS_PASSWORD:
    REDIS_URL = f"redis://:{_REDIS_PASSWORD}@{_REDIS_HOST}:{_REDIS_PORT}/0"
else:
    REDIS_URL = f"redis://{_REDIS_HOST}:{_REDIS_PORT}/0"


class RedisTaskQueue(TaskQueueBackend):
    def __init__(self, redis_url: str = REDIS_URL):
        import redis.asyncio as aioredis
        self._redis = aioredis.from_url(redis_url, decode_responses=True)
        self._prefix = "task_queue"

    async def enqueue(self, task: Task) -> str:
        task.id = str(uuid.uuid4())
        task.created_at = time.time()
        key = f"{self._prefix}:{task.priority.value}"
        data = json.dumps({
            "id": task.id,
            "handler": task.handler,
            "payload": task.payload,
            "priority": task.priority.value,
            "created_at": task.created_at,
        })
        await self._redis.lpush(key, data)
        await self._redis.publish(f"{self._prefix}:events", json.dumps({
            "event": "enqueued",
            "task_id": task.id,
            "handler": task.handler,
            "priority": task.priority.value,
        }))
        return task.id

    async def dequeue(self, priorities: list[Priority]) -> Optional[Task]:
        for p in priorities:
            key = f"{self._prefix}:{p.value}"
            raw = await self._redis.rpop(key)
            if raw:
                data = json.loads(raw)
                return Task(
                    id=data["id"], handler=data["handler"],
                    payload=data["payload"], priority=Priority(data["priority"]),
                    created_at=data["created_at"], status="processing",
                )
        return None

    async def ack(self, task_id: str):
        await self._redis.hset(f"{self._prefix}:completed", task_id, json.dumps({"completed_at": time.time()}))

    async def publish_event(self, event: StreamEvent) -> str:
        mid = str(uuid.uuid4())
        await self._redis.xadd("stream:trade_events", event.to_dict())
        return mid

    async def read_events(self, count: int = 10) -> list[StreamEvent]:
        raw = await self._redis.xrevrange("stream:trade_events", count=count)
        events = []
        for mid, fields in raw:
            events.append(StreamEvent(
                event_type=fields.get("event_type", "unknown"),
                data=json.loads(fields.get("data", "{}")) if isinstance(fields.get("data"), str) else fields.get("data", {}),
                message_id=mid,
            ))
        return events

    async def queue_depth(self) -> dict:
        return {
            "critical": await self._redis.llen(f"{self._prefix}:critical"),
            "trading": await self._redis.llen(f"{self._prefix}:trading"),
            "routine": await self._redis.llen(f"{self._prefix}:routine"),
        }
