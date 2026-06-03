"""
Configuration – all settings loaded from environment variables.
Never hard-code secrets here.
"""

import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Settings:
    # ── Telegram ──────────────────────────────────────────────────────
    BOT_TOKEN: str = field(default_factory=lambda: os.getenv("BOT_TOKEN", ""))
    WEBHOOK_URL: Optional[str] = field(default_factory=lambda: os.getenv("WEBHOOK_URL"))
    WEBHOOK_PORT: int = field(default_factory=lambda: int(os.getenv("WEBHOOK_PORT", "8443")))

    # ── Genius API ───────────────────────────────────────────────────
    GENIUS_ACCESS_TOKEN: str = field(
        default_factory=lambda: os.getenv("GENIUS_ACCESS_TOKEN", "")
    )

    # ── Lyrics.ovh (free, no key required) ───────────────────────────
    LYRICSOVH_BASE: str = "https://api.lyrics.ovh/v1"
    LYRICSOVH_SUGGEST: str = "https://api.lyrics.ovh/suggest"

    # ── Rate Limiting ─────────────────────────────────────────────────
    RATE_LIMIT_MESSAGES: int = field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_MESSAGES", "10"))
    )
    RATE_LIMIT_WINDOW: int = field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_WINDOW", "60"))
    )

    # ── Cache ─────────────────────────────────────────────────────────
    CACHE_TTL_SECONDS: int = field(
        default_factory=lambda: int(os.getenv("CACHE_TTL_SECONDS", "3600"))
    )
    CACHE_MAX_SIZE: int = field(
        default_factory=lambda: int(os.getenv("CACHE_MAX_SIZE", "500"))
    )

    # ── Lyrics Page Hosting ───────────────────────────────────────────
    # Public base URL where your web server serves lyrics pages.
    # Example: https://yourbot.example.com
    WEB_BASE_URL: str = field(
        default_factory=lambda: os.getenv("WEB_BASE_URL", "https://yourbot.example.com")
    )

    # ── Logging ───────────────────────────────────────────────────────
    LOG_LEVEL: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))

    # ── Search Result Limits ──────────────────────────────────────────
    MAX_SEARCH_RESULTS: int = 5
    MAX_PHRASE_RESULTS: int = 8
    LYRICS_MAX_TELEGRAM_LENGTH: int = 3800  # Telegram message limit is 4096


settings = Settings()
