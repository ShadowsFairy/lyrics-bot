"""
LyricsBot - A Telegram bot for lyrics search and display
Main entry point
"""
from dotenv import load_dotenv
load_dotenv()

import asyncio
import logging
import sys
from pathlib import Path

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    InlineQueryHandler,
    filters,
    ContextTypes,
)

from config import settings
from handlers.command_handlers import (
    start_handler,
    help_handler,
    search_handler,
    find_handler,
    language_handler,
)
from handlers.message_handlers import message_handler
from handlers.callback_handlers import callback_handler
from handlers.inline_handlers import inline_query_handler
from middleware.rate_limiter import RateLimiter
from middleware.error_handler import error_handler
from utils.logger import setup_logger

# Setup logging
logger = setup_logger("lyricsbot", settings.LOG_LEVEL)


async def post_init(application: Application) -> None:
    """Post-initialization tasks."""
    logger.info("✅ LyricsBot started successfully!")
    logger.info(f"📊 Rate limit: {settings.RATE_LIMIT_MESSAGES} messages per {settings.RATE_LIMIT_WINDOW}s")


def main() -> None:
    """Start the bot."""
    # Validate config
    if not settings.BOT_TOKEN:
        logger.error("❌ BOT_TOKEN not set in environment variables!")
        sys.exit(1)

    # Build the Application
    app = (
        Application.builder()
        .token(settings.BOT_TOKEN)
        .post_init(post_init)
        .concurrent_updates(True)
        .build()
    )

    # Rate limiter middleware
    rate_limiter = RateLimiter(
        max_messages=settings.RATE_LIMIT_MESSAGES,
        window_seconds=settings.RATE_LIMIT_WINDOW,
    )

    # ── Command Handlers ──────────────────────────────────────────────
    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(CommandHandler("help", help_handler))
    app.add_handler(CommandHandler("search", search_handler))
    app.add_handler(CommandHandler("find", find_handler))   # find lyrics by phrase
    app.add_handler(CommandHandler("language", language_handler))

    # ── Message Handler (free-text search) ───────────────────────────
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))

    # ── Callback Query Handler (inline keyboards) ─────────────────────
    app.add_handler(CallbackQueryHandler(callback_handler))

    # ── Inline Query Handler (share via @bot in any chat) ─────────────
    app.add_handler(InlineQueryHandler(inline_query_handler))

    # ── Global Error Handler ──────────────────────────────────────────
    app.add_error_handler(error_handler)

    # Start polling
    logger.info("🚀 Starting LyricsBot...")
    app.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True,
    )


if __name__ == "__main__":
    main()
