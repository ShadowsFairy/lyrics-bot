from __future__ import annotations
import urllib.parse
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from services.lyrics_service import SearchResult, Song

def _short(text: str, max_len: int = 20) -> str:
    return urllib.parse.quote(text, safe="")[:max_len]

def _song_payload(result: SearchResult) -> str:
    gid = str(result.genius_id or "0")
    artist = _short(result.artist)
    title = _short(result.title)
    return f"{gid}:{artist}:{title}"

def build_search_keyboard(results: list[SearchResult]) -> InlineKeyboardMarkup:
    buttons = []
    for r in results:
        payload = _song_payload(r)
        label = f"🎵 {r.title[:25]} – {r.artist[:15]}"
        buttons.append([InlineKeyboardButton(label, callback_data=f"l:{payload}")])
    return InlineKeyboardMarkup(buttons)

def build_lyrics_keyboard(song: Song, chunk_index: int, total_chunks: int) -> InlineKeyboardMarkup:
    gid = str(song.genius_id or "0")
    artist = _short(song.artist)
    title = _short(song.title)
    base = f"{gid}:{artist}:{title}"
    rows = []
    if total_chunks > 1:
        nav_buttons = []
        if chunk_index > 0:
            nav_buttons.append(InlineKeyboardButton("◀ Prev", callback_data=f"t:{base}:{chunk_index-1}"))
        nav_buttons.append(InlineKeyboardButton(f"{chunk_index+1}/{total_chunks}", callback_data="noop"))
        if chunk_index < total_chunks - 1:
            nav_buttons.append(InlineKeyboardButton("Next ▶", callback_data=f"t:{base}:{chunk_index+1}"))
        rows.append(nav_buttons)
    rows.append([InlineKeyboardButton("🔗 Share Link", callback_data=f"s:{base}")])
    return InlineKeyboardMarkup(rows)

def build_share_keyboard(song: Song) -> InlineKeyboardMarkup:
    gid = str(song.genius_id or "0")
    artist = _short(song.artist)
    title = _short(song.title)
    base = f"{gid}:{artist}:{title}"
    rows = [
        [InlineKeyboardButton("📄 View Lyrics", callback_data=f"l:{base}")],
        [InlineKeyboardButton("⬅ Back", callback_data=f"b:{base}")],
    ]
    return InlineKeyboardMarkup(rows)