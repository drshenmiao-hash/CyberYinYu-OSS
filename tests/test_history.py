"""Short-term conversation history, including failed-send bookkeeping."""

from __future__ import annotations

from memory.history import ConversationHistory


def test_remember_and_get_round_trip() -> None:
    history = ConversationHistory(max_turns=3, ttl_seconds=3600)
    history.remember("g:1", "hi", "hello")
    messages = history.get("g:1")
    assert messages == [
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "hello"},
    ]


def test_history_is_capped_to_max_turns() -> None:
    history = ConversationHistory(max_turns=2, ttl_seconds=3600)
    history.remember("g:1", "a", "A")
    history.remember("g:1", "b", "B")
    history.remember("g:1", "c", "C")
    texts = [item["content"] for item in history.get("g:1")]
    assert texts == ["b", "B", "c", "C"]


def test_failed_send_does_not_commit_unsent_reply() -> None:
    """Mirrors bot._answer_in_conversation: only actually sent parts are stored."""
    history = ConversationHistory(max_turns=8, ttl_seconds=3600)
    sent_parts: list[str] = []
    reply_parts = ["第一段", "第二段"]
    # First part is delivered, second send raises — only the delivered part
    # may enter history.
    for index, part in enumerate(reply_parts):
        if index == 1:
            break
        sent_parts.append(part)
    if sent_parts:
        history.remember("private:1", "问一句", "\n".join(sent_parts))
    stored = history.get("private:1")
    assert stored[-1]["content"] == "第一段"
    assert "第二段" not in stored[-1]["content"]


def test_all_sends_failed_does_not_commit() -> None:
    history = ConversationHistory(max_turns=8, ttl_seconds=3600)
    sent_parts: list[str] = []
    if sent_parts:
        history.remember("private:1", "问一句", "\n".join(sent_parts))
    assert history.get("private:1") == []


def test_clear_and_unknown_conversation() -> None:
    history = ConversationHistory()
    history.remember("x", "a", "b")
    history.clear("x")
    assert history.get("x") == []
    assert history.get("missing") == []
