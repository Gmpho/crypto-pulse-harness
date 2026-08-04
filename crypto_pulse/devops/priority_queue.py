"""Multi-tier priority queue and event stream engine for CryptoPulse.

Designed for Redis 8.x Streams in production. Ships with an in-memory
fallback implementation for testing and development environments.
"""

import json
import logging
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

logger = logging.getLogger(__name__)


class Priority(Enum):
    CRITICAL = "critical"
    TRADING = "trading"
    ROUTINE = "routine"


@dataclass
class Task:
    id: str = ""
    handler: str = ""
    payload: dict = field(default_factory=dict)
    priority: Priority = Priority.ROUTINE
    status: str = "pending"
    created_at: float = 0.0
    result: Optional[dict] = None
    error: Optional[str] = None


class StreamEvent:
    def __init__(self, event_type: str, data: dict, message_id: str = ""):
        self.event_type = event_type
        self.data = data
        self.message_id = message_id
        self.timestamp = time.time()

    def to_dict(self) -> dict:
        return {
            "event_type": self.event_type,
            "data": self.data,
            "message_id": self.message_id,
            "timestamp": self.timestamp,
        }


class TaskQueueBackend(ABC):
    @abstractmethod
    async def enqueue(self, task: Task) -> str:
        ...

    @abstractmethod
    async def dequeue(self, priorities: list[Priority]) -> Optional[Task]:
        ...

    @abstractmethod
    async def ack(self, task_id: str):
        ...

    @abstractmethod
    async def publish_event(self, event: StreamEvent) -> str:
        ...

    @abstractmethod
    async def read_events(self, count: int = 10) -> list[StreamEvent]:
        ...


class InMemoryTaskQueue(TaskQueueBackend):
    """In-memory fallback for testing and development."""

    def __init__(self):
        self._critical: list[Task] = []
        self._trading: list[Task] = []
        self._routine: list[Task] = []
        self._completed: dict[str, Task] = {}
        self._events: list[StreamEvent] = []
        self._counter = 0

    async def enqueue(self, task: Task) -> str:
        self._counter += 1
        task.id = f"task:{task.priority.value}:{self._counter}"
        task.created_at = time.time()

        queue = self._queue_for_priority(task.priority)
        queue.append(task)
        logger.debug(f"Enqueued {task.id} ({task.handler}) at {task.priority.value} priority")
        return task.id

    async def dequeue(self, priorities: list[Priority]) -> Optional[Task]:
        for p in priorities:
            queue = self._queue_for_priority(p)
            if queue:
                task = queue.pop(0)
                task.status = "processing"
                return task
        return None

    async def ack(self, task_id: str):
        for q in (self._critical, self._trading, self._routine):
            for t in q:
                if t.id == task_id:
                    t.status = "completed"
                    self._completed[task_id] = t
                    return

    async def publish_event(self, event: StreamEvent) -> str:
        event.message_id = f"event:{self._counter}:{int(time.time() * 1_000_000)}"
        self._events.append(event)
        logger.debug(f"Published event {event.message_id}: {event.event_type}")
        return event.message_id

    async def read_events(self, count: int = 10) -> list[StreamEvent]:
        return self._events[-count:]

    async def queue_depth(self) -> dict:
        return {
            "critical": len(self._critical),
            "trading": len(self._trading),
            "routine": len(self._routine),
        }

    def get_task(self, task_id: str) -> Optional[Task]:
        for q in (self._critical, self._trading, self._routine):
            for t in q:
                if t.id == task_id:
                    return t
        return self._completed.get(task_id)

    def _queue_for_priority(self, p: Priority) -> list:
        return {
            Priority.CRITICAL: self._critical,
            Priority.TRADING: self._trading,
            Priority.ROUTINE: self._routine,
        }[p]


class PriorityTaskWorker:
    """Worker that polls priority queues in strict order.

    Iterates CRITICAL → TRADING → ROUTINE. Critical tasks (Bear Market Shield,
    emergency halt) never wait behind routine background jobs.
    """

    def __init__(self, backend: TaskQueueBackend):
        self.backend = backend
        self.running = True
        self.handlers: dict[str, callable] = {}

    def register_handler(self, name: str, handler: callable):
        self.handlers[name] = handler

    async def run_once(self) -> Optional[Task]:
        task = await self.backend.dequeue([Priority.CRITICAL, Priority.TRADING, Priority.ROUTINE])
        if task is None:
            return None

        handler = self.handlers.get(task.handler)
        if handler is None:
            task.status = "failed"
            task.error = f"Unknown handler: {task.handler}"
            await self.backend.ack(task.id)
            return task

        try:
            result = await handler(task.payload)
            task.status = "completed"
            task.result = result if isinstance(result, dict) else {"status": str(result)}
        except Exception as e:
            task.status = "failed"
            task.error = str(e)
            logger.exception(f"Handler {task.handler} failed for task {task.id}")

        await self.backend.ack(task.id)
        return task

    async def run_loop(self):
        while self.running:
            await self.run_once()
