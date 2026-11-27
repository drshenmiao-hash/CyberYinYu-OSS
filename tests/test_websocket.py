"""OneBot WebSocket auth, single-connection reconnect, and cleanup."""

from __future__ import annotations

import pytest
from aiohttp.test_utils import TestClient, TestServer

import bot
from tests.onebot import group_message


@pytest.mark.asyncio
async def test_websocket_rejects_missing_or_wrong_token() -> None:
    app = bot.create_app()
    async with TestClient(TestServer(app)) as client:
        forbidden = await client.get(bot.ONEBOT_WS_PATH)
        assert forbidden.status == 401
        forbidden.close()
        wrong = await client.get(
            bot.ONEBOT_WS_PATH,
            headers={"Authorization": "Bearer wrong-token"},
        )
        assert wrong.status == 401
        wrong.close()


@pytest.mark.asyncio
async def test_new_connection_closes_the_old_one() -> None:
    app = bot.create_app()
    headers = {"Authorization": f"Bearer {bot.NAPCAT_TOKEN}"}
    async with TestClient(TestServer(app)) as client:
        first = await client.ws_connect(bot.ONEBOT_WS_PATH, headers=headers)
        assert bot.diagnostics["ws_connected"] is True
        second = await client.ws_connect(bot.ONEBOT_WS_PATH, headers=headers)
        # Give the server a tick to close the previous socket.
        await first.receive(timeout=2)
        assert first.closed is True
        assert second.closed is False
        assert bot.diagnostics["ws_connected"] is True
        await second.close()
        await second.receive(timeout=2)
        assert bot.diagnostics["ws_connected"] is False


@pytest.mark.asyncio
async def test_cleanup_cancels_background_and_gate_tasks() -> None:
    from concurrency import ConversationGate

    started = __import__("asyncio").Event()
    release = __import__("asyncio").Event()

    async def hang() -> None:
        started.set()
        await release.wait()

    gate = ConversationGate(max_concurrency=1, max_pending_per_conversation=3, max_inflight=8)
    original = bot.reply_gate
    bot.reply_gate = gate
    try:
        assert gate.submit("g:1", hang)
        await started.wait()
        app = bot.create_app()
        app["http_session"] = __import__("aiohttp").ClientSession()
        await bot.on_cleanup(app)
        assert gate.snapshot_tasks() == []
        assert gate.stats()["inflight"] == 0
    finally:
        release.set()
        bot.reply_gate = original
