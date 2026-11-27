"""Image generation helpers and tool rate limits. No paid APIs."""

from __future__ import annotations

from pathlib import Path

import pytest
from openai import APIConnectionError, APIStatusError, AuthenticationError, RateLimitError

from ai import image_gen
from ai.rate_limit import HourlyLimiter


def test_availability_requires_key() -> None:
    ok, reason = image_gen.availability(False, "key")
    assert ok is False
    assert "关着" in reason
    ok, reason = image_gen.availability(True, "")
    assert ok is False
    assert "key" in reason.lower() or "KEY" in reason
    ok, reason = image_gen.availability(True, "sk-test")
    assert ok is True


def test_normalize_size() -> None:
    assert image_gen.normalize_size("1024x1024") == "1024x1024"
    assert image_gen.normalize_size("nope") == image_gen.DEFAULT_SIZE


def test_clean_prompt_caps_length() -> None:
    assert image_gen.clean_prompt("  a\nb  ", 100) == "a b"
    assert len(image_gen.clean_prompt("x" * 80, 20)) == 20


def test_translate_errors() -> None:
    class DummyAuth(AuthenticationError):
        def __init__(self) -> None:
            Exception.__init__(self, "bad key")

    class DummyRate(RateLimitError):
        def __init__(self) -> None:
            Exception.__init__(self, "slow")

    class DummyConn(APIConnectionError):
        def __init__(self) -> None:
            Exception.__init__(self, "down")

    auth = image_gen._translate(DummyAuth(), action="画图")
    assert "key" in auth.user_message()
    rate = image_gen._translate(DummyRate(), action="画图")
    assert "排队" in rate.user_message()
    conn = image_gen._translate(DummyConn(), action="画图")
    assert "连不上" in conn.user_message()
    timeout = image_gen._translate(TimeoutError("read timed out"), action="改图")
    assert "超时" in timeout.user_message()


@pytest.mark.asyncio
async def test_resolve_blob_rejects_private_result_url() -> None:
    class Item:
        url = "http://127.0.0.1/secret.png"
        b64_json = None

    class Session:
        def get(self, *args, **kwargs):  # pragma: no cover - must not be called
            raise AssertionError("must not download a private result URL")

    with pytest.raises(image_gen.ImageGenError) as exc:
        await image_gen._resolve_blob(Item(), Session(), 30)
    assert "不可用" in exc.value.user_message() or "不安全" in str(exc.value)


def test_hourly_and_daily_limits_are_independent(tmp_path: Path) -> None:
    hourly = HourlyLimiter("image_gen", db_path=tmp_path / "t.sqlite3", window_seconds=120)
    daily = HourlyLimiter("image_gen_daily", db_path=tmp_path / "t.sqlite3", window_seconds=86400)
    for _ in range(3):
        assert hourly.try_consume("u", 3)[0]
        assert daily.try_consume("u", 60)[0]
    assert hourly.try_consume("u", 3)[0] is False
    assert daily.try_consume("u", 60)[0] is True


@pytest.mark.asyncio
async def test_resolve_blob_rejects_redirect_to_loopback() -> None:
    class Response:
        status = 302
        headers = {"Location": "http://127.0.0.1/secret.png"}

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        @property
        def content(self):
            raise AssertionError("must not read a redirected private body")

    class Session:
        def get(self, url, *args, **kwargs):
            assert kwargs.get("allow_redirects") is False
            return Response()

    class Item:
        url = "https://example.com/image.png"
        b64_json = None

    # The first URL must look public to reach the redirect branch.
    import ai.web_fetch as web_fetch

    async def allow_first(url: str) -> str:
        if "127.0.0.1" in url:
            raise web_fetch.FetchError("这个地址指向内网，不能打开。", kind="blocked")
        return url

    # Patch via the module image_gen imports inside the function.
    from unittest.mock import patch

    with patch("ai.web_fetch.assert_public_url", side_effect=allow_first):
        with pytest.raises(image_gen.ImageGenError) as exc:
            await image_gen._resolve_blob(Item(), Session(), 30)
    assert "不可用" in exc.value.user_message() or "不安全" in str(exc.value)
