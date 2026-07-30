"""Tests for multi-tier priority queue and event stream engine."""

import pytest
from crypto_pulse.devops.priority_queue import (
    InMemoryTaskQueue,
    PriorityTaskWorker,
    Task,
    StreamEvent,
    Priority,
)


@pytest.fixture
def queue():
    return InMemoryTaskQueue()


@pytest.fixture
def worker(queue):
    return PriorityTaskWorker(queue)


@pytest.mark.asyncio
async def test_enqueue_and_dequeue_critical_first(queue):
    routine = Task(handler="telegram_dispatch", payload={"msg": "hello"}, priority=Priority.ROUTINE)
    critical = Task(handler="halt_all_strategies", payload={"reason": "crash"}, priority=Priority.CRITICAL)
    trading = Task(handler="execute_arb_trade", payload={"pair": "BTCUSDT"}, priority=Priority.TRADING)

    await queue.enqueue(routine)
    await queue.enqueue(critical)
    await queue.enqueue(trading)

    t1 = await queue.dequeue([Priority.CRITICAL, Priority.TRADING, Priority.ROUTINE])
    assert t1 is not None
    assert t1.handler == "halt_all_strategies"
    assert t1.priority == Priority.CRITICAL

    t2 = await queue.dequeue([Priority.CRITICAL, Priority.TRADING, Priority.ROUTINE])
    assert t2 is not None
    assert t2.handler == "execute_arb_trade"
    assert t2.priority == Priority.TRADING

    t3 = await queue.dequeue([Priority.CRITICAL, Priority.TRADING, Priority.ROUTINE])
    assert t3 is not None
    assert t3.handler == "telegram_dispatch"
    assert t3.priority == Priority.ROUTINE


@pytest.mark.asyncio
async def test_dequeue_empty_returns_none(queue):
    task = await queue.dequeue([Priority.CRITICAL, Priority.TRADING, Priority.ROUTINE])
    assert task is None


@pytest.mark.asyncio
async def test_enqueue_assigns_id_and_timestamp(queue):
    task = Task(handler="test", payload={}, priority=Priority.TRADING)
    task_id = await queue.enqueue(task)
    assert task_id.startswith("task:trading:")
    assert task.created_at > 0


@pytest.mark.asyncio
async def test_ack_moves_task_to_completed(queue):
    task = Task(handler="test", payload={}, priority=Priority.ROUTINE)
    await queue.enqueue(task)
    await queue.ack(task.id)
    completed = queue.get_task(task.id)
    assert completed is not None
    assert completed.status == "completed"


@pytest.mark.asyncio
async def test_worker_processes_task(worker):
    results = []

    async def test_handler(payload):
        results.append(payload)
        return {"status": "done"}

    worker.register_handler("test_handler", test_handler)

    task = Task(handler="test_handler", payload={"key": "value"}, priority=Priority.TRADING)
    await worker.backend.enqueue(task)
    processed = await worker.run_once()

    assert processed is not None
    assert processed.status == "completed"
    assert processed.result == {"status": "done"}
    assert results == [{"key": "value"}]


@pytest.mark.asyncio
async def test_worker_unknown_handler(worker):
    task = Task(handler="nonexistent", payload={}, priority=Priority.ROUTINE)
    await worker.backend.enqueue(task)
    processed = await worker.run_once()

    assert processed is not None
    assert processed.status == "failed"
    assert "Unknown handler" in processed.error


@pytest.mark.asyncio
async def test_worker_handler_exception(worker):
    async def failing_handler(payload):
        raise ValueError("simulated failure")

    worker.register_handler("failing", failing_handler)

    task = Task(handler="failing", payload={}, priority=Priority.ROUTINE)
    await worker.backend.enqueue(task)
    processed = await worker.run_once()

    assert processed is not None
    assert processed.status == "failed"
    assert "simulated failure" in processed.error


@pytest.mark.asyncio
async def test_publish_and_read_events(queue):
    event = StreamEvent(event_type="TRADE_EXECUTED", data={"pair": "BTCUSDT", "price": 65000})
    msg_id = await queue.publish_event(event)
    assert msg_id.startswith("event:")

    events = await queue.read_events(count=5)
    assert len(events) == 1
    assert events[0].event_type == "TRADE_EXECUTED"
    assert events[0].data["pair"] == "BTCUSDT"


@pytest.mark.asyncio
async def test_event_order_preserved(queue):
    for i in range(5):
        e = StreamEvent(event_type="tick", data={"seq": i})
        await queue.publish_event(e)

    events = await queue.read_events(count=5)
    assert len(events) == 5
    assert [e.data["seq"] for e in events] == [0, 1, 2, 3, 4]


@pytest.mark.asyncio
async def test_queue_priority_strict_order(worker):
    results = []

    async def h(payload):
        results.append(payload["name"])

    worker.register_handler("h", h)
    for p, name in [(Priority.ROUTINE, "r1"), (Priority.CRITICAL, "c1"),
                     (Priority.TRADING, "t1"), (Priority.CRITICAL, "c2"),
                     (Priority.ROUTINE, "r2")]:
        await worker.backend.enqueue(Task(handler="h", payload={"name": name}, priority=p))

    for _ in range(5):
        await worker.run_once()

    assert results == ["c1", "c2", "t1", "r1", "r2"]


@pytest.mark.asyncio
async def test_worker_loop_respects_stop(worker):
    async def slow_handler(payload):
        pass

    worker.register_handler("slow", slow_handler)
    await worker.backend.enqueue(Task(handler="slow", payload={}, priority=Priority.ROUTINE))

    worker.running = False
    result = await worker.run_loop()
    assert result is None


@pytest.mark.asyncio
async def test_get_task_nonexistent(queue):
    assert queue.get_task("nonexistent") is None
