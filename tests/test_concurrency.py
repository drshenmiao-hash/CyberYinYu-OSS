"""ConversationGate: per-session serialisation, cross-session parallelism, limits."""

from __future__ import annotations

import asyncio

import pytest

from concurrency import ConversationGate


@pytest.mark.asyncio
async def test_same_conversation_is_strictly_serial() -> None:
    gate = ConversationGate(max_concurrency=4, max_pending_per_conversation=8, max_inflight=32)
    order: list[int] = []

    async def job(index: int, started: asyncio.Event, wait_for: asyncio.Event) -> None:
        started.set()
        await wait_for.wait()
        order.append(index)

    first_started = asyncio.Event()
    release_first = asyncio.Event()
    second_started = asyncio.Event()
    release_second = asyncio.Event()

    assert gate.submit("group:1", lambda: job(1, first_started, release_first))
    assert gate.submit("group:1", lambda: job(2, second_started, release_second))
    await asyncio.wait_for(first_started.wait(), 1)
    await asyncio.sleep(0.05)
    assert not second_started.is_set()
    release_first.set()
    await asyncio.wait_for(second_started.wait(), 1)
    release_second.set()
    await asyncio.sleep(0.05)
    assert order == [1, 2]
    assert gate.stats()["inflight"] == 0
    assert gate.pending_for("group:1") == 0


@pytest.mark.asyncio
async def test_different_conversations_run_in_parallel() -> None:
    gate = ConversationGate(max_concurrency=4, max_pending_per_conversation=3, max_inflight=32)
    started = asyncio.Event()
    release = asyncio.Event()
    running = 0
    peak = 0

    async def job() -> None:
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        if running == 2:
            started.set()
        await release.wait()
        running -= 1

    assert gate.submit("private:1", job)
    assert gate.submit("group:2", job)
    await asyncio.wait_for(started.wait(), 1)
    assert peak == 2
    release.set()
    await asyncio.sleep(0.05)
    assert gate.stats()["inflight"] == 0


@pytest.mark.asyncio
async def test_per_conversation_backlog_limit_drops_excess() -> None:
    gate = ConversationGate(max_concurrency=1, max_pending_per_conversation=2, max_inflight=32)
    release = asyncio.Event()

    async def block() -> None:
        await release.wait()

    assert gate.submit("c", block) is True
    assert gate.submit("c", block) is True
    assert gate.submit("c", block) is False
    assert gate.dropped == 1
    release.set()
    await asyncio.sleep(0.05)
    assert gate.pending_for("c") == 0


@pytest.mark.asyncio
async def test_global_inflight_limit() -> None:
    gate = ConversationGate(max_concurrency=1, max_pending_per_conversation=8, max_inflight=2)
    release = asyncio.Event()

    async def block() -> None:
        await release.wait()

    assert gate.submit("a", block)
    assert gate.submit("b", block)
    assert gate.submit("c", block) is False
    release.set()
    await asyncio.sleep(0.05)


@pytest.mark.asyncio
async def test_exception_does_not_leak_counters() -> None:
    gate = ConversationGate(max_concurrency=2, max_pending_per_conversation=3, max_inflight=8)

    async def boom() -> None:
        raise RuntimeError("job failed")

    ran = asyncio.Event()

    async def ok() -> None:
        ran.set()

    assert gate.submit("s", boom)
    assert gate.submit("s", ok)
    await asyncio.wait_for(ran.wait(), 1)
    await asyncio.sleep(0.05)
    stats = gate.stats()
    assert stats["inflight"] == 0
    assert stats["active"] == 0
    assert gate.pending_for("s") == 0
    assert stats["completed"] == 2  # failed job still settles as completed, not cancelled


@pytest.mark.asyncio
async def test_cancel_all_settles_counters() -> None:
    gate = ConversationGate(max_concurrency=2, max_pending_per_conversation=4, max_inflight=8)
    started = asyncio.Event()

    async def hang() -> None:
        started.set()
        await asyncio.Event().wait()

    assert gate.submit("s", hang)
    await asyncio.wait_for(started.wait(), 1)
    gate.cancel_all()
    await asyncio.sleep(0.05)
    stats = gate.stats()
    assert stats["inflight"] == 0
    assert stats["cancelled"] >= 1
    assert gate.pending_for("s") == 0
    assert gate.snapshot_tasks() == []
