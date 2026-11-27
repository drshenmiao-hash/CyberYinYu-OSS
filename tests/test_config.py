"""Missing config and initialisation errors. Run in a subprocess so the
already-imported config module in this process is not reused.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _run(env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    clean = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": str(ROOT),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    clean.update(env)
    return subprocess.run(
        [sys.executable, "-c", "import config"],
        cwd=str(ROOT),
        env=clean,
        capture_output=True,
        text=True,
    )


def test_missing_api_key_exits_with_message() -> None:
    result = _run({"BOT_QQ": "1000000000"})
    assert result.returncode != 0
    assert "AI_API_KEY" in result.stderr


def test_missing_bot_qq_exits_with_message() -> None:
    result = _run({"AI_API_KEY": "test-not-a-real-key"})
    assert result.returncode != 0
    assert "BOT_QQ" in result.stderr


def test_valid_placeholders_import() -> None:
    result = _run({"AI_API_KEY": "test-not-a-real-key", "BOT_QQ": "1000000000"})
    assert result.returncode == 0, result.stderr
