"""Shared test setup.

This suite uses only simulated QQ events and local/mocked network services.
It never calls real model providers or NapCat, and it must not require paid
API keys. config.py reads AI_API_KEY and BOT_QQ at import time, so those
placeholders are set here before any project module is imported.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("AI_API_KEY", "test-not-a-real-key")
os.environ.setdefault("BOT_QQ", "1000000000")
os.environ.setdefault("BOT_NAME", "CyberYinYu")
os.environ.setdefault("BOT_NICKNAME", "CyberYinYu")
os.environ.setdefault("OWNER_QQ", "1000000001")
os.environ.setdefault("NAPCAT_TOKEN", "test-napcat-token")
os.environ.setdefault("HEAT_MODE_ENABLED", "false")
os.environ.setdefault("WEBUI_ENABLED", "false")
os.environ.setdefault("DEEPSEEK_TOOLS_FETCH_ENABLED", "false")
os.environ.setdefault("DEEPSEEK_TOOLS_SEARCH_ENABLED", "false")
os.environ.setdefault("DEEPSEEK_TOOLS_ENABLED", "false")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
