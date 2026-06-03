import logging
from telegram import InlineQueryResultArticle, InputTextMessageContent, Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes
from services.lyrics_service import search_songs
from utils.sanitize import sanitize_input

logger = logging.getLogger(__name__)

async def inline_query_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query_text = sanitize_input(update.inline_query.query)
    if len(query_text) < 2:
        await update.inline_query.answer([], cache_time=5)
        return
    results_data = await search_songs(query_text)
    inline_results = []
    for song in results_data[:5]:
        title_display = f"🎵 {song.title} – {song.artist}"
        msg_text = (
            f"🎵 <b>{song.title}</b> – <i>{song.artist}</i>\n\n"
            f"Find the lyrics here: {song.source_url}"
        )
        inline_results.append(
            InlineQueryResultArticle(
                id=str(song.genius_id or hash(f"{song.title}{song.artist}")),
                title=title_display,
                description="Tap to share this song in chat",
                thumb_url=song.thumbnail_url or None,
                input_message_content=InputTextMessageContent(
                    message_text=msg_text,
                    parse_mode=ParseMode.HTML,
                ),
            )
        )
    await update.inline_query.answer(inline_results, cache_time=30)