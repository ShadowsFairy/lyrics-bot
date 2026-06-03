from __future__ import annotations
import logging
import urllib.parse
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes
from services.lyrics_service import get_lyrics
from utils.keyboards import build_lyrics_keyboard, build_share_keyboard

logger = logging.getLogger(__name__)

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    data = query.data or ""
    parts = data.split(":", 1)
    action = parts[0]
    payload = parts[1] if len(parts) > 1 else ""
    try:
        if action in ("lyrics", "l"):
            await _handle_lyrics(query, payload)
        elif action in ("share", "s"):
            await _handle_share(query, payload)
        elif action in ("text", "t"):
            await _handle_text(query, payload)
        elif action in ("back", "b"):
            await _handle_back(query, payload)
        else:
            await query.edit_message_text("Unknown action.")
    except Exception as e:
        logger.error(f"Callback error [{data}]: {e}")
        try:
            await query.edit_message_text("Something went wrong. Please search again.")
        except Exception:
            pass

async def _handle_lyrics(query, payload: str) -> None:
    genius_id, artist, title = _unpack(payload)
    await query.edit_message_text("Fetching lyrics...")
    song = await get_lyrics(artist=artist, title=title, genius_id=genius_id, source_url="")
    if not song:
        await query.edit_message_text(
            f"Could not find lyrics for {title} by {artist}.",
        )
        return
    chunks = song.lyrics_chunks
    total = len(chunks)
    header = f"{song.title} - {song.artist}\n\n"
    page_info = f"\n\nPage 1/{total}" if total > 1 else ""
    text = header + chunks[0] + page_info
    keyboard = build_lyrics_keyboard(song, chunk_index=0, total_chunks=total)
    await query.edit_message_text(text, reply_markup=keyboard)

async def _handle_share(query, payload: str) -> None:
    genius_id, artist, title = _unpack(payload)
    song = await get_lyrics(artist=artist, title=title, genius_id=genius_id, source_url="")
    if not song:
        await query.answer("Could not load song details.", show_alert=True)
        return
    text = (
        f"Share lyrics for:\n"
        f"{song.title} - {song.artist}\n\n"
        f"Lyrics page:\n{song.share_url}\n\n"
        f"Original on Genius:\n{song.source_url}"
    )
    keyboard = build_share_keyboard(song)
    await query.edit_message_text(text, reply_markup=keyboard, disable_web_page_preview=False)

async def _handle_text(query, payload: str) -> None:
    parts = payload.split(":", 3)
    if len(parts) < 4:
        await query.answer("Invalid state.", show_alert=True)
        return
    genius_id_str, artist, title, chunk_str = parts
    genius_id = int(genius_id_str) if genius_id_str.isdigit() else None
    chunk_index = int(chunk_str) if chunk_str.isdigit() else 0
    song = await get_lyrics(
        artist=urllib.parse.unquote(artist),
        title=urllib.parse.unquote(title),
        genius_id=genius_id,
        source_url="",
    )
    if not song:
        await query.answer("Could not load lyrics.", show_alert=True)
        return
    chunks = song.lyrics_chunks
    total = len(chunks)
    chunk_index = max(0, min(chunk_index, total - 1))
    header = f"{song.title} - {song.artist}\n\n"
    page_info = f"\n\nPage {chunk_index+1}/{total}" if total > 1 else ""
    text = header + chunks[chunk_index] + page_info
    keyboard = build_lyrics_keyboard(song, chunk_index=chunk_index, total_chunks=total)
    await query.edit_message_text(text, reply_markup=keyboard)

async def _handle_back(query, payload: str) -> None:
    genius_id, artist, title = _unpack(payload)
    gid = str(genius_id or "0")
    a = urllib.parse.quote(artist, safe="")[:20]
    t = urllib.parse.quote(title, safe="")[:20]
    base = f"{gid}:{a}:{t}"
    text = f"{title}\n{artist}\n\nWhat would you like to do?"
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("View Lyrics", callback_data=f"l:{base}")],
        [InlineKeyboardButton("Share Link", callback_data=f"s:{base}")],
    ])
    await query.edit_message_text(text, reply_markup=keyboard)

def _unpack(payload: str) -> tuple:
    parts = payload.split(":", 2)
    genius_id = int(parts[0]) if len(parts) > 0 and parts[0].isdigit() else None
    artist = urllib.parse.unquote(parts[1]) if len(parts) > 1 else "Unknown"
    title = urllib.parse.unquote(parts[2]) if len(parts) > 2 else "Unknown"
    return genius_id, artist, title