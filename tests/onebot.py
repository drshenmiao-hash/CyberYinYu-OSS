"""Minimal OneBot 11 event builders for tests."""

from __future__ import annotations

import time
from typing import Any


BOT_QQ = "1000000000"
OWNER_QQ = "1000000001"
MEMBER_QQ = "2000000002"


def text_segment(text: str) -> dict[str, Any]:
    return {"type": "text", "data": {"text": text}}


def at_segment(qq: str) -> dict[str, Any]:
    return {"type": "at", "data": {"qq": qq}}


def image_segment(*, url: str = "", file: str = "") -> dict[str, Any]:
    data: dict[str, str] = {}
    if url:
        data["url"] = url
    if file:
        data["file"] = file
    return {"type": "image", "data": data}


def private_message(
    text: str,
    *,
    user_id: str = MEMBER_QQ,
    message_id: int = 1,
    extra_segments: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    message = [text_segment(text)]
    if extra_segments:
        message.extend(extra_segments)
    return {
        "post_type": "message",
        "message_type": "private",
        "user_id": int(user_id),
        "self_id": int(BOT_QQ),
        "message_id": message_id,
        "raw_message": text,
        "message": message,
        "sender": {"user_id": int(user_id), "nickname": "成员"},
        "time": int(time.time()),
    }


def group_message(
    text: str,
    *,
    user_id: str = MEMBER_QQ,
    group_id: str = "3000000003",
    role: str = "member",
    mention_bot: bool = False,
    card: str = "",
    nickname: str = "成员",
    message_id: int = 1,
    extra_segments: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    message: list[dict[str, Any]] = []
    raw = text
    if mention_bot:
        message.append(at_segment(BOT_QQ))
        raw = f"[CQ:at,qq={BOT_QQ}] {text}"
    if text:
        message.append(text_segment(text))
    if extra_segments:
        message.extend(extra_segments)
    return {
        "post_type": "message",
        "message_type": "group",
        "user_id": int(user_id),
        "group_id": int(group_id),
        "self_id": int(BOT_QQ),
        "message_id": message_id,
        "raw_message": raw,
        "message": message,
        "sender": {
            "user_id": int(user_id),
            "nickname": nickname,
            "card": card,
            "role": role,
        },
        "time": int(time.time()),
    }
