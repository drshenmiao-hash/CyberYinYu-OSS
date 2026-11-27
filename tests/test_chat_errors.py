"""Model API timeout and error replies must reach the user and not commit history."""

from __future__ import annotations

import pytest
from openai import APIConnectionError, APIStatusError, RateLimitError

import bot
from memory.history import ConversationHistory
from tests.onebot import private_message


class DummyConnection(APIConnectionError):
    def __init__(self) -> None:
        Exception.__init__(self, "timed out")


class DummyRate(RateLimitError):
    def __init__(self) -> None:
        Exception.__init__(self, "429")


class DummyStatus(APIStatusError):
    def __init__(self, status_code: int) -> None:
        Exception.__init__(self, f"HTTP {status_code}")
        self.status_code = status_code


@pytest.fixture
def isolated_history(monkeypatch: pytest.MonkeyPatch) -> ConversationHistory:
    history = ConversationHistory(max_turns=8, ttl_seconds=3600)

    class _Summary:
        def remember(self, *args, **kwargs):
            history.remember(*args, **kwargs)

        def __getattr__(self, name):
            return getattr(bot.context_summary, name, None)

    # Keep prepare/get behaviour of the real manager; only redirect remember.
    real = bot.context_summary

    class _Proxy:
        def remember(self, *args, **kwargs):
            history.remember(*args, **kwargs)

        def __getattr__(self, name):
            return getattr(real, name)

    monkeypatch.setattr(bot, "context_summary", _Proxy())
    return history


async def _run_private_turn(monkeypatch: pytest.MonkeyPatch, exc: Exception) -> list[str]:
    sent: list[str] = []

    async def fail(*_args, **_kwargs):
        raise exc

    async def fake_send(_cid, _session, _endpoint, payload):
        sent.append(str(payload["message"]))

    monkeypatch.setattr(bot, "ask_deepseek", fail)
    monkeypatch.setattr(bot, "send_serially", fake_send)
    event = private_message("你好")
    await bot._answer_in_conversation(
        session=None,
        event=event,
        message_type="private",
        target_id=int(event["user_id"]),
        conversation_id=f"private:{event['user_id']}",
        text="你好",
        image_urls=[],
        current_message_text="你好",
        has_quote=False,
        mentioned=False,
        quoted_state=bot._QUOTE_NONE,
    )
    return sent


@pytest.mark.asyncio
async def test_connection_timeout_replies_and_skips_history(
    monkeypatch: pytest.MonkeyPatch, isolated_history: ConversationHistory
) -> None:
    sent = await _run_private_turn(monkeypatch, DummyConnection())
    assert sent
    assert "连不上" in sent[-1] or "模型" in sent[-1]
    assert isolated_history.get("private:2000000002") == []


@pytest.mark.asyncio
async def test_rate_limit_error_is_visible(
    monkeypatch: pytest.MonkeyPatch, isolated_history: ConversationHistory
) -> None:
    sent = await _run_private_turn(monkeypatch, DummyRate())
    assert sent
    assert "缓" in sent[-1] or "多" in sent[-1]
    assert isolated_history.get("private:2000000002") == []


@pytest.mark.asyncio
async def test_http_500_replies_without_committing_history(
    monkeypatch: pytest.MonkeyPatch, isolated_history: ConversationHistory
) -> None:
    sent = await _run_private_turn(monkeypatch, DummyStatus(502))
    assert sent
    assert "服务" in sent[-1] or "一会儿" in sent[-1]
    assert isolated_history.get("private:2000000002") == []


@pytest.mark.asyncio
async def test_successful_reply_commits_only_sent_parts(
    monkeypatch: pytest.MonkeyPatch, isolated_history: ConversationHistory
) -> None:
    calls = {"n": 0}

    async def answer(*_args, **_kwargs) -> str:
        return "第一段[[QQ_MSG]]第二段"

    async def flaky_send(session, endpoint, payload):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("NapCat failed")

    monkeypatch.setattr(bot, "ask_deepseek", answer)
    monkeypatch.setattr(bot, "send_message", flaky_send)
    event = private_message("你好")
    conversation_id = f"private:{event['user_id']}"
    await bot._answer_in_conversation(
        session=None,
        event=event,
        message_type="private",
        target_id=int(event["user_id"]),
        conversation_id=conversation_id,
        text="你好",
        image_urls=[],
        current_message_text="你好",
        has_quote=False,
        mentioned=False,
        quoted_state=bot._QUOTE_NONE,
    )
    stored = isolated_history.get(conversation_id)
    assert stored
    assert "第一段" in stored[-1]["content"]
    assert "第二段" not in stored[-1]["content"]
