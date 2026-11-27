"""OneBot message parsing, @-gate, and command permission checks."""

from __future__ import annotations

from tests.onebot import (
    BOT_QQ,
    MEMBER_QQ,
    OWNER_QQ,
    at_segment,
    group_message,
    image_segment,
    private_message,
    text_segment,
)


def test_unpack_private_and_group_text() -> None:
    import bot

    text, mentioned, images = bot.unpack_message(private_message("你好"))
    assert text == "你好"
    assert mentioned is False
    assert images == []

    text, mentioned, images = bot.unpack_message(
        group_message("在吗", mention_bot=True)
    )
    assert text == "在吗"
    assert mentioned is True


def test_unpack_at_segment_and_nickname() -> None:
    import bot

    event = group_message("帮我看看")
    event["message"] = [at_segment(BOT_QQ), text_segment(" 帮我看看")]
    event["raw_message"] = f"[CQ:at,qq={BOT_QQ}] 帮我看看"
    text, mentioned, _ = bot.unpack_message(event)
    assert mentioned is True
    assert "帮我看看" in text

    nick = group_message(f"@{bot.BOT_NICKNAME} 在吗")
    nick["message"] = [text_segment(f"@{bot.BOT_NICKNAME} 在吗")]
    nick["raw_message"] = f"@{bot.BOT_NICKNAME} 在吗"
    text, mentioned, _ = bot.unpack_message(nick)
    assert mentioned is True
    assert text == "在吗"


def test_unpack_images_and_ignores_file_paths() -> None:
    import bot

    event = private_message(
        "看图",
        extra_segments=[image_segment(url="https://example.com/a.png")],
    )
    text, _, images = bot.unpack_message(event)
    assert text.startswith("看图")
    assert images == ["https://example.com/a.png"]

    local = private_message(
        "本地图",
        extra_segments=[image_segment(file="/etc/passwd")],
    )
    _, _, images = bot.unpack_message(local)
    assert images == []


def test_bot_own_messages_are_ignored(monkeypatch) -> None:
    import bot

    called = []

    async def fake_send(*_args, **_kwargs):
        called.append("sent")

    monkeypatch.setattr(bot, "send_serially", fake_send)
    event = private_message("#model", user_id=BOT_QQ)
    event["user_id"] = int(BOT_QQ)

    import asyncio

    asyncio.get_event_loop()  # noqa: keep import used in asyncio.run below
    asyncio.run(bot.handle_event(event, session=None))
    assert called == []


def test_delete_memory_is_owner_only(monkeypatch) -> None:
    import bot

    replies: list[str] = []

    async def fake_send(_cid, _session, _endpoint, payload):
        replies.append(payload["message"])

    monkeypatch.setattr(bot, "send_serially", fake_send)

    import asyncio

    event = group_message("#删除记忆 1", user_id=MEMBER_QQ, mention_bot=False)
    asyncio.run(bot.handle_event(event, session=None))
    assert replies
    assert "只有owner" in replies[-1]

    replies.clear()
    owner_event = group_message("#删除记忆 1", user_id=OWNER_QQ)
    asyncio.run(bot.handle_event(event := owner_event, session=None))
    assert replies
    assert "只有owner" not in replies[-1]


def test_memory_switch_requires_role_or_owner(monkeypatch) -> None:
    import bot
    import asyncio

    replies: list[str] = []

    async def fake_send(_cid, _session, _endpoint, payload):
        replies.append(payload["message"])

    async def fake_role(*_args, **_kwargs):
        return "member"

    monkeypatch.setattr(bot, "send_serially", fake_send)
    monkeypatch.setattr(bot, "sender_group_role", fake_role)

    event = group_message("#关闭记忆", user_id=MEMBER_QQ)
    asyncio.run(bot.handle_event(event, session=None))
    assert replies and "只有群主" in replies[-1]


def test_is_contentless_mention() -> None:
    import bot

    event = group_message("", mention_bot=True)
    event["message"] = [at_segment(BOT_QQ)]
    event["raw_message"] = f"[CQ:at,qq={BOT_QQ}]"
    assert bot.is_contentless_message(event) is True
    event["message"] = [at_segment(BOT_QQ), text_segment("你好")]
    assert bot.is_contentless_message(event) is False
