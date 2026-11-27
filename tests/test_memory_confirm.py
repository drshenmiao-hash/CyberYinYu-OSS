"""Owner confirmation: same-group only, no replay, expiry."""

from __future__ import annotations

import time

import bot


def test_match_memory_confirmation() -> None:
    assert bot.match_memory_confirmation("#确认") is True
    assert bot.match_memory_confirmation("#拒绝") is False
    assert bot.match_memory_confirmation("可以") is True
    assert bot.match_memory_confirmation("不可以") is False
    assert bot.match_memory_confirmation("这是一句很长的话所以不算确认") is None


def test_pending_is_group_scoped_and_expires() -> None:
    bot._pending_memory_requests.clear()
    bot._pending_memory_requests["100"] = {
        "content": "QQ1（甲）是设计师",
        "summary": "QQ1（甲）是设计师",
        "category": "shared_context",
        "requested_by": "2",
        "requested_name": "乙",
        "participants": {},
        "quoted_qq": "",
        "reason": "test",
        "expires_at": time.time() + 60,
    }
    assert bot.pending_memory_for("100") is not None
    assert bot.pending_memory_for("200") is None  # cross-group

    bot._pending_memory_requests["100"]["expires_at"] = time.time() - 1
    assert bot.pending_memory_for("100") is None
    assert "100" not in bot._pending_memory_requests


def test_repeat_confirm_is_ignored(tmp_path, monkeypatch) -> None:
    from memory.group_memory import GroupMemoryStore

    store = GroupMemoryStore(tmp_path)
    monkeypatch.setattr(bot, "group_memory_store", store)
    bot._pending_memory_requests.clear()
    bot._pending_memory_requests["55"] = {
        "content": "QQ9（丙）下周开票",
        "summary": "QQ9（丙）下周开票",
        "category": "shared_context",
        "requested_by": "2",
        "requested_name": "乙",
        "participants": {},
        "quoted_qq": "",
        "reason": "test",
        "expires_at": time.time() + 60,
    }
    first = bot.resolve_pending_memory("55", True)
    assert first is not None
    summary, saved = first
    assert saved is True
    assert "QQ9" in summary
    assert bot.resolve_pending_memory("55", True) is None
    # Only one entry stored.
    assert len(store.memories_for_judging("55")) == 1


def test_reject_does_not_write(tmp_path, monkeypatch) -> None:
    from memory.group_memory import GroupMemoryStore

    store = GroupMemoryStore(tmp_path)
    monkeypatch.setattr(bot, "group_memory_store", store)
    bot._pending_memory_requests.clear()
    bot._pending_memory_requests["8"] = {
        "content": "QQ9（丙）是间谍",
        "summary": "QQ9（丙）是间谍",
        "category": "shared_context",
        "requested_by": "2",
        "requested_name": "乙",
        "participants": {},
        "quoted_qq": "",
        "reason": "test",
        "expires_at": time.time() + 60,
    }
    result = bot.resolve_pending_memory("8", False)
    assert result == ("QQ9（丙）是间谍", False)
    assert store.memories_for_judging("8") == []
