from pathlib import Path

from ai.rate_limit import HourlyLimiter, format_retry_after


def test_allows_until_limit_then_rejects(tmp_path: Path) -> None:
    limiter = HourlyLimiter("image_gen", db_path=tmp_path / "limits.sqlite3", window_seconds=60)
    allowed, used, retry = limiter.try_consume("u1", 2)
    assert allowed and used == 1 and retry == 0
    allowed, used, retry = limiter.try_consume("u1", 2)
    assert allowed and used == 2
    allowed, used, retry = limiter.try_consume("u1", 2)
    assert allowed is False
    assert used == 2
    assert retry >= 1
    # A different user still has quota.
    allowed, used, _ = limiter.try_consume("u2", 2)
    assert allowed and used == 1


def test_fail_closed_on_unwritable_db(tmp_path: Path) -> None:
    missing = tmp_path / "no-such-dir" / "x.sqlite3"
    limiter = HourlyLimiter("search", db_path=tmp_path / "ok.sqlite3", window_seconds=60)
    limiter.db_path = missing
    allowed, used, retry = limiter.try_consume("u", 3)
    assert allowed is False
    assert retry >= 1


def test_format_retry_after() -> None:
    assert format_retry_after(8) == "8 秒"
    assert "分钟" in format_retry_after(90)
    assert "小时" in format_retry_after(4000)
