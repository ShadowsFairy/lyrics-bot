import logging
from telegram import Update
from telegram.ext import ContextTypes
from config import settings
from handlers.command_handlers import _do_search, _check_rate_limit
from utils.sanitize import sanitize_input

logger = logging.getLogger(__name__)

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    wait = _check_rate_limit(user.id)
    if wait:
        await update.message.reply_text(
            f"⏳ You're sending too many requests. Please wait {wait} seconds."
        )
        return
    text = sanitize_input(update.message.text or "")
    if not text:
        return
    logger.info(f"User {user.id} searching: {text[:50]}")
    await _do_search(update, text, phrase_mode=False)