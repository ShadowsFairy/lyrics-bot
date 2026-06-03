"""
LyricsService
─────────────
Multi-source lyrics fetcher with caching and graceful fallback.

Sources (tried in order):
  1. Genius API  – best metadata, rich search, supports all languages
  2. lyrics.ovh  – free fallback, no key required
"""

from __future__ import annotations

import asyncio
import hashlib
import html
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Optional

import aiohttp

from config import settings
from utils.cache import LRUCache

logger = logging.getLogger(__name__)


# ── Data Models ────────────────────────────────────────────────────────────────

@dataclass
class Song:
    title: str
    artist: str
    lyrics: str
    source_url: str          # link to original page on Genius / lyrics.ovh
    thumbnail_url: str = ""
    language: str = "unknown"
    genius_id: Optional[int] = None

    @property
    def slug(self) -> str:
        """URL-safe slug for the shareable lyrics page."""
        raw = f"{self.artist}-{self.title}".lower()
        return re.sub(r"[^a-z0-9]+", "-", raw).strip("-")

    @property
    def share_url(self) -> str:
        return f"{settings.WEB_BASE_URL}/lyrics/{self.slug}"

    @property
    def lyrics_html(self) -> str:
        """HTML-safe lyrics with preserved line breaks."""
        escaped = html.escape(self.lyrics)
        return escaped.replace("\n", "<br>")

    @property
    def lyrics_chunks(self) -> list[str]:
        """
        Split long lyrics into Telegram-safe chunks (≤ MAX_TELEGRAM_LENGTH chars).
        Splits on blank lines (verse/chorus boundaries) when possible.
        """
        limit = settings.LYRICS_MAX_TELEGRAM_LENGTH
        if len(self.lyrics) <= limit:
            return [self.lyrics]

        chunks: list[str] = []
        paragraphs = self.lyrics.split("\n\n")
        current = ""
        for para in paragraphs:
            candidate = (current + "\n\n" + para).strip() if current else para
            if len(candidate) <= limit:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                # paragraph itself might be huge – hard-split
                while len(para) > limit:
                    chunks.append(para[:limit])
                    para = para[limit:]
                current = para
        if current:
            chunks.append(current)
        return chunks


@dataclass
class SearchResult:
    title: str
    artist: str
    genius_id: Optional[int] = None
    thumbnail_url: str = ""
    source_url: str = ""

    @property
    def display(self) -> str:
        return f"🎵 {self.title} – {self.artist}"


# ── Cache ──────────────────────────────────────────────────────────────────────

_lyrics_cache: LRUCache[str, Song] = LRUCache(
    maxsize=settings.CACHE_MAX_SIZE,
    ttl=settings.CACHE_TTL_SECONDS,
)
_search_cache: LRUCache[str, list[SearchResult]] = LRUCache(
    maxsize=settings.CACHE_MAX_SIZE,
    ttl=settings.CACHE_TTL_SECONDS,
)


def _cache_key(*parts: str) -> str:
    joined = "|".join(p.lower().strip() for p in parts)
    return hashlib.md5(joined.encode()).hexdigest()


# ── HTTP Session (singleton) ────────────────────────────────────────────────────

_session: Optional[aiohttp.ClientSession] = None


async def get_session() -> aiohttp.ClientSession:
    global _session
    if _session is None or _session.closed:
        timeout = aiohttp.ClientTimeout(total=15, connect=5)
        headers = {
            "User-Agent": "LyricsBot/1.0 (Telegram Bot; contact: your@email.com)"
        }
        _session = aiohttp.ClientSession(timeout=timeout, headers=headers)
    return _session


async def close_session() -> None:
    global _session
    if _session and not _session.closed:
        await _session.close()


# ── Genius API ─────────────────────────────────────────────────────────────────

GENIUS_BASE = "https://api.genius.com"


async def _genius_search(query: str) -> list[SearchResult]:
    """Search Genius for songs matching `query`."""
    if not settings.GENIUS_ACCESS_TOKEN:
        return []

    session = await get_session()
    url = f"{GENIUS_BASE}/search"
    params = {"q": query, "per_page": settings.MAX_SEARCH_RESULTS}
    headers = {"Authorization": f"Bearer {settings.GENIUS_ACCESS_TOKEN}"}

    try:
        async with session.get(url, params=params, headers=headers) as resp:
            if resp.status != 200:
                logger.warning(f"Genius search HTTP {resp.status}")
                return []
            data = await resp.json()

        hits = data.get("response", {}).get("hits", [])
        results: list[SearchResult] = []
        for hit in hits:
            r = hit.get("result", {})
            results.append(
                SearchResult(
                    title=r.get("title", "Unknown"),
                    artist=r.get("primary_artist", {}).get("name", "Unknown"),
                    genius_id=r.get("id"),
                    thumbnail_url=r.get("song_art_image_thumbnail_url", ""),
                    source_url=r.get("url", ""),
                )
            )
        return results
    except Exception as e:
        logger.error(f"Genius search error: {e}")
        return []


async def _genius_lyrics(genius_id: int, source_url: str) -> Optional[str]:
    """
    Scrape lyrics from a Genius song page.
    Genius does not expose lyrics via the public API – we parse the page.
    """
    session = await get_session()
    try:
        async with session.get(source_url) as resp:
            if resp.status != 200:
                return None
            text = await resp.text()

        # Genius stores lyrics in <div data-lyrics-container="true"> tags
        containers = re.findall(
            r'<div[^>]+data-lyrics-container="true"[^>]*>(.*?)</div>',
            text,
            re.DOTALL,
        )
        if not containers:
            return None

        raw = "\n\n".join(containers)
        # Convert <br> to newlines
        raw = re.sub(r"<br\s*/?>", "\n", raw)
        # Remove all remaining HTML tags
        raw = re.sub(r"<[^>]+>", "", raw)
        # Decode HTML entities
        raw = html.unescape(raw)
        # Clean up excessive blank lines
        raw = re.sub(r"\n{3,}", "\n\n", raw).strip()
        return raw if raw else None
    except Exception as e:
        logger.error(f"Genius lyrics scrape error: {e}")
        return None


async def _genius_get_song(genius_id: int) -> Optional[dict]:
    """Fetch full song metadata from Genius."""
    if not settings.GENIUS_ACCESS_TOKEN:
        return None
    session = await get_session()
    url = f"{GENIUS_BASE}/songs/{genius_id}"
    headers = {"Authorization": f"Bearer {settings.GENIUS_ACCESS_TOKEN}"}
    try:
        async with session.get(url, headers=headers) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()
        return data.get("response", {}).get("song")
    except Exception as e:
        logger.error(f"Genius get_song error: {e}")
        return None


# ── Lyrics.ovh API ─────────────────────────────────────────────────────────────

async def _ovh_search(query: str) -> list[SearchResult]:
    """Suggest songs via lyrics.ovh (free, no key)."""
    session = await get_session()
    url = f"{settings.LYRICSOVH_SUGGEST}/{query}"
    try:
        async with session.get(url) as resp:
            if resp.status != 200:
                return []
            data = await resp.json()
        results: list[SearchResult] = []
        for item in data.get("data", [])[:settings.MAX_SEARCH_RESULTS]:
            artist_name = item.get("artist", {}).get("name", "Unknown")
            results.append(
                SearchResult(
                    title=item.get("title", "Unknown"),
                    artist=artist_name,
                    source_url=item.get("link", ""),
                )
            )
        return results
    except Exception as e:
        logger.error(f"lyrics.ovh suggest error: {e}")
        return []


async def _ovh_lyrics(artist: str, title: str) -> Optional[str]:
    """Fetch lyrics from lyrics.ovh."""
    session = await get_session()
    # URL-safe encoding
    url = f"{settings.LYRICSOVH_BASE}/{artist}/{title}"
    try:
        async with session.get(url) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()
        lyrics = data.get("lyrics", "").strip()
        return lyrics if lyrics else None
    except Exception as e:
        logger.error(f"lyrics.ovh fetch error: {e}")
        return None


# ── Public API ─────────────────────────────────────────────────────────────────

async def search_songs(query: str) -> list[SearchResult]:
    """
    Search for songs by title / artist name.
    Returns a merged, deduplicated list from all sources.
    """
    key = _cache_key("search", query)
    if cached := _search_cache.get(key):
        return cached

    # Run both sources concurrently
    genius_task = asyncio.create_task(_genius_search(query))
    ovh_task = asyncio.create_task(_ovh_search(query))
    genius_results, ovh_results = await asyncio.gather(genius_task, ovh_task)

    # Merge: prefer Genius (richer metadata), fill with ovh
    seen: set[str] = set()
    merged: list[SearchResult] = []
    for r in genius_results + ovh_results:
        dedup_key = f"{r.title.lower()}|{r.artist.lower()}"
        if dedup_key not in seen:
            seen.add(dedup_key)
            merged.append(r)
        if len(merged) >= settings.MAX_SEARCH_RESULTS:
            break

    _search_cache.set(key, merged)
    return merged


async def get_lyrics(artist: str, title: str, genius_id: Optional[int] = None, source_url: str = "") -> Optional[Song]:
    """
    Fetch full lyrics for a specific song.
    Tries Genius first (via scraping), falls back to lyrics.ovh.
    """
    key = _cache_key("lyrics", artist, title)
    if cached := _lyrics_cache.get(key):
        return cached

    lyrics: Optional[str] = None
    thumbnail = ""
    final_source_url = source_url
    language = "unknown"

    # ── Source 1: Genius scrape ────────────────────────────────────
    if genius_id and source_url:
        song_meta = await _genius_get_song(genius_id)
        if song_meta:
            thumbnail = song_meta.get("song_art_image_url", "")
            # language hint
            lang = song_meta.get("language", "")
            if lang:
                language = lang
        lyrics = await _genius_lyrics(genius_id, source_url)

    # ── Source 2: lyrics.ovh fallback ─────────────────────────────
    if not lyrics:
        lyrics = await _ovh_lyrics(artist, title)
        if lyrics and not final_source_url:
            final_source_url = f"https://api.lyrics.ovh/v1/{artist}/{title}"

    if not lyrics:
        return None

    song = Song(
        title=title,
        artist=artist,
        lyrics=lyrics,
        source_url=final_source_url,
        thumbnail_url=thumbnail,
        language=language,
        genius_id=genius_id,
    )
    _lyrics_cache.set(key, song)
    return song


async def search_by_phrase(phrase: str) -> list[SearchResult]:
    """
    Search for songs containing a specific lyric phrase.
    Uses Genius full-text search endpoint.
    """
    key = _cache_key("phrase", phrase)
    if cached := _search_cache.get(key):
        return cached

    # Genius search also works well for lyric phrases
    results = await _genius_search(phrase)

    # Also try a quoted search for more precise results
    if len(results) < 3:
        quoted_results = await _genius_search(f'"{phrase}"')
        seen = {f"{r.title}|{r.artist}" for r in results}
        for r in quoted_results:
            if f"{r.title}|{r.artist}" not in seen:
                results.append(r)

    results = results[: settings.MAX_PHRASE_RESULTS]
    _search_cache.set(key, results)
    return results
