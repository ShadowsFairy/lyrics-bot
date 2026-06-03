import logging
import traceback
from telegram import Update
from telegram.error import BadRequest, Forbidden, NetworkError, TelegramError, TimedOut
from telegram.ext import ContextTypes

logger = logging.getLogger(__name__)

GENERIC_ERROR_MSG = (
    "⚠️ Something went wrong on our end. Please try again in a moment.\n"
    "If this keeps happening, try /help for usage tips."
)

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    err = context.error
    if isinstance(err, TimedOut):
        logger.warning("Telegram API timed out.")
        return
    if isinstance(err, NetworkError):
        logger.warning(f"Network error: {err}")
        return
    if isinstance(err, Forbidden):
        logger.info(f"Bot blocked by user: {err}")
        return
    if isinstance(err, BadRequest) and "Message is not modified" in str(err):
        return
    tb = "".join(traceback.format_exception(type(err), err, err.__traceback__))
    logger.error(f"Unhandled exception:\n{tb}")
    if isinstance(update, Update):
        msg = update.effective_message
        if msg:
            try:
                await msg.reply_text(GENERIC_ERROR_MSG)
            except TelegramError:
                pass