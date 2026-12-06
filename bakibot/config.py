"""Settings from environment variables (see .env.example)."""
from __future__ import annotations

import os
from datetime import time
from zoneinfo import ZoneInfo


def _load_dotenv(path: str = ".env") -> None:
    """Minimal .env loader so local runs need no extra package."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
DB_PATH = os.environ.get("DB_PATH", "bakibot.db")
TZ = ZoneInfo(os.environ.get("TZ_NAME", "Asia/Kuala_Lumpur"))

WEB_URL = os.environ.get("WEB_URL", "")  # public https address of the dashboard
PORT = int(os.environ.get("PORT", "0") or 0)  # set by Railway; 0 turns the web dashboard off

DEFAULT_LUNCH = time(13, 30)
DEFAULT_DINNER = time(20, 0)
DEFAULT_RECAP = time(22, 0)
DEFAULT_FLOOR = 10.0
