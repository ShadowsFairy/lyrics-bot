from __future__ import annotations
import logging
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes
from config import settings
from middleware.rate_limiter import RateLimiter
from services.lyrics_service import search_songs, search_by_phrase
from utils.keyboards import build_search_keyboard
from utils.sanitize import sanitize_input

logger = logging.getLogger(__name__)
_rate_limiter = RateLimiter(
    max_messages=settings.RATE_LIMIT_MESSAGES,
    window_seconds=settings.RATE_LIMIT_WINDOW,
)

WELCOME_TEXT = (
    "🎶 <b>Welcome to LyricsBot!</b>\n\n"
    "I can help you find lyrics for songs in <b>any language</b> – "
    "English, Spanish, Korean, Russian, French, Arabic, Japanese and more.\n\n"
    "🔍 <b>Search a song:</b>\n"
    "  Just type a song title or artist name\n"
    "  <code>/search Bohemian Rhapsody Queen</code>\n\n"
    "📝 <b>Find songs by phrase:</b>\n"
    "  <code>/find I'll always love you</code>\n\n"
    "🔗 <b>Share lyrics:</b>\n"
    "  Every song has a shareable page link\n\n"
    "Type anything to start searching! 🎵"
)

HELP_TEXT = (
    "📖 <b>LyricsBot Help</b>\n\n"
    "<b>Commands:</b>\n"
    "• /search <code>&lt;artist&gt; &lt;song&gt;</code> – Search for a song\n"
    "• /find <code>&lt;lyric phrase&gt;</code> – Find songs by a lyric snippet\n"
    "• /language – Supported languages\n"
    "• /help – Show this message\n\n"
    "<b>Quick search:</b>\n"
    "Just type any song title or artist name directly.\n\n"
    "<b>Sharing lyrics:</b>\n"
    "After finding a song tap <b>🔗 Share Link</b> to get a public page URL "
    "you can share anywhere.\n\n"
    "<b>Inline mode:</b>\n"
    "Use me in any chat: type <code>@YourBotUsername &lt;song name&gt;</code>\n\n"
    "<b>Rate limit:</b>\n"
    f"Up to {settings.RATE_LIMIT_MESSAGES} requests per {settings.RATE_LIMIT_WINDOW}s per user."
)

LANGUAGE_TEXT = (
    "🌍 <b>Supported Languages</b>\n\n"
    "LyricsBot fetches lyrics from <b>Genius</b> and <b>lyrics.ovh</b>, "
    "which together cover millions of songs in virtually every language:\n\n"
    "🇬🇧 English  🇪🇸 Spanish  🇫🇷 French  🇵🇹 Portuguese\n"
    "🇩🇪 German  🇮🇹 Italian  🇷🇺 Russian  🇺🇦 Ukrainian\n"
    "🇯🇵 Japanese  🇰🇷 Korean  🇨🇳 Chinese  🇸🇦 Arabic\n"
    "🇮🇳 Hindi  🇹🇷 Turkish  🇵🇱 Polish  🇳🇱 Dutch\n"
    "… and many more.\n\n"
    "Just search in your language – the bot handles the rest!"
)

def _check_rate_limit(user_id: int) -> int:
    if _rate_limiter.is_allowed(user_id):
        return 0
    return _rate_limiter.seconds_until_reset(user_id)

async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(WELCOME_TEXT, parse_mode=ParseMode.HTML)

async def help_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(HELP_TEXT, parse_mode=ParseMode.HTML)

async def language_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(LANGUAGE_TEXT, parse_mode=ParseMode.HTML)

async def search_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    wait = _check_rate_limit(user.id)
    if wait:
        await update.message.reply_text(f"⏳ Slow down! Try again in {wait} seconds.")
        return
    query = " ".join(context.args).strip() if context.args else ""
    query = sanitize_input(query)
    if not query:
        await update.message.reply_text(
            "ℹ️ Usage: <code>/search Artist Song Title</code>",
            parse_mode=ParseMode.HTML,
        )
        return
    await _do_search(update, query, phrase_mode=False)

async def find_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    wait = _check_rate_limit(user.id)
    if wait:
        await update.message.reply_text(f"⏳ Slow down! Try again in {wait} seconds.")
        return
    phrase = " ".join(context.args).strip() if context.args else ""
    phrase = sanitize_input(phrase)
    if not phrase:
        await update.message.reply_text(
            "ℹ️ Usage: <code>/find I'll always love you</code>",
            parse_mode=ParseMode.HTML,
        )
        return
    await _do_search(update, phrase, phrase_mode=True)

async def _do_search(update: Update, query: str, phrase_mode: bool) -> None:
    thinking = await update.message.reply_text("🔍 Searching…")
    try:
        if phrase_mode:
            results = await search_by_phrase(query)
            header = f"🎤 Songs containing <i>\"{query}\"</i>:"
        else:
            results = await search_songs(query)
            header = f"🎵 Results for <i>\"{query}\"</i>:"
        if not results:
            await thinking.edit_text(
                f"😕 No results found for <i>\"{query}\"</i>.\n\n"
                "Tips:\n• Try different spelling\n• Use the artist name too\n• For phrases use /find",
                parse_mode=ParseMode.HTML,
            )
            return
        keyboard = build_search_keyboard(results)
        await thinking.edit_text(header, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.error(f"Search error: {e}")
        await thinking.edit_text("⚠️ Search failed. Please try again.")