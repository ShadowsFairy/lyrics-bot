"""
Lyrics Web Server
──────────────────
A lightweight FastAPI server that serves beautiful shareable lyrics pages.
Run alongside the bot: python web_server.py

Routes:
  GET /lyrics/<slug>  – HTML lyrics page
  GET /health         – Health check
"""

from __future__ import annotations

import re
import urllib.parse
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from services.lyrics_service import search_songs, get_lyrics

app = FastAPI(title="LyricsBot Web", docs_url=None, redoc_url=None)

# CORS – allow embedding on any site
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/lyrics/{slug}", response_class=HTMLResponse)
async def lyrics_page(slug: str, request: Request) -> HTMLResponse:
    """
    Resolve the slug to a song and render a beautiful HTML page.
    Slug format: artist-name-song-title (URL-safe, lowercase, hyphens)
    """
    # Convert slug back to searchable form
    query = slug.replace("-", " ").strip()
    if not query:
        raise HTTPException(status_code=404, detail="Not found")

    results = await search_songs(query)
    if not results:
        raise HTTPException(status_code=404, detail="Song not found")

    best = results[0]
    song = await get_lyrics(
        artist=best.artist,
        title=best.title,
        genius_id=best.genius_id,
        source_url=best.source_url,
    )

    if not song:
        raise HTTPException(status_code=404, detail="Lyrics not available")

    return HTMLResponse(content=_render_page(song, str(request.url)))


def _render_page(song, canonical_url: str) -> str:
    lyrics_html = song.lyrics_html
    title_esc = _esc(song.title)
    artist_esc = _esc(song.artist)
    og_img = song.thumbnail_url or ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title_esc} – {artist_esc} | LyricsBot</title>

  <!-- SEO / OpenGraph -->
  <meta name="description" content="Lyrics for {title_esc} by {artist_esc}" />
  <meta property="og:title" content="{title_esc} – {artist_esc}" />
  <meta property="og:description" content="Read the full lyrics on LyricsBot" />
  <meta property="og:image" content="{og_img}" />
  <meta property="og:url" content="{canonical_url}" />
  <meta property="og:type" content="music.song" />
  <meta name="twitter:card" content="summary_large_image" />
  <link rel="canonical" href="{canonical_url}" />

  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@700&family=Source+Serif+4:ital,wght@0,300;0,400;1,300&display=swap" rel="stylesheet" />

  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}

    :root {{
      --bg: #0f0e13;
      --surface: #1a1825;
      --accent: #c9a84c;
      --accent2: #7c5cbf;
      --text: #e8e3d8;
      --muted: #8a8490;
      --border: rgba(201,168,76,0.2);
    }}

    body {{
      background: var(--bg);
      color: var(--text);
      font-family: 'Source Serif 4', Georgia, serif;
      min-height: 100vh;
      padding: 0 1rem;
    }}

    /* Ambient glow */
    body::before {{
      content: '';
      position: fixed;
      inset: 0;
      background:
        radial-gradient(ellipse 60% 40% at 20% 10%, rgba(124,92,191,0.15) 0%, transparent 70%),
        radial-gradient(ellipse 50% 30% at 80% 90%, rgba(201,168,76,0.10) 0%, transparent 70%);
      pointer-events: none;
      z-index: 0;
    }}

    .container {{
      position: relative;
      z-index: 1;
      max-width: 680px;
      margin: 0 auto;
      padding: 3rem 0 5rem;
    }}

    /* Header */
    .header {{
      display: flex;
      align-items: flex-start;
      gap: 1.5rem;
      margin-bottom: 2.5rem;
      padding-bottom: 2rem;
      border-bottom: 1px solid var(--border);
    }}

    .cover {{
      width: 96px;
      height: 96px;
      border-radius: 8px;
      object-fit: cover;
      flex-shrink: 0;
      box-shadow: 0 4px 24px rgba(0,0,0,0.6);
      background: var(--surface);
    }}

    .cover-placeholder {{
      width: 96px;
      height: 96px;
      border-radius: 8px;
      background: linear-gradient(135deg, var(--accent2), var(--accent));
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 2.5rem;
      flex-shrink: 0;
    }}

    .meta {{ flex: 1; min-width: 0; }}
    .song-title {{
      font-family: 'Playfair Display', Georgia, serif;
      font-size: clamp(1.4rem, 5vw, 2rem);
      font-weight: 700;
      line-height: 1.2;
      color: #fff;
      margin-bottom: 0.4rem;
    }}
    .artist {{
      font-size: 1.05rem;
      color: var(--accent);
      font-weight: 300;
      font-style: italic;
      margin-bottom: 0.8rem;
    }}
    .badge {{
      display: inline-block;
      font-size: 0.7rem;
      font-family: monospace;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      background: rgba(124,92,191,0.2);
      color: var(--accent2);
      border: 1px solid rgba(124,92,191,0.3);
      border-radius: 4px;
      padding: 2px 8px;
    }}

    /* Lyrics */
    .lyrics-wrap {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 2rem 2rem 2.5rem;
    }}

    .lyrics {{
      font-size: 1.05rem;
      line-height: 1.9;
      font-weight: 300;
      white-space: pre-wrap;
      word-break: break-word;
      color: var(--text);
    }}

    /* Section headers like [Verse], [Chorus] */
    .lyrics .section-header {{
      display: block;
      color: var(--muted);
      font-size: 0.78rem;
      font-family: monospace;
      letter-spacing: 0.1em;
      text-transform: uppercase;
      margin: 1.2em 0 0.3em;
    }}

    /* Footer */
    .footer {{
      margin-top: 2rem;
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 1rem;
    }}

    .source-link {{
      color: var(--muted);
      font-size: 0.82rem;
      text-decoration: none;
      transition: color .2s;
    }}
    .source-link:hover {{ color: var(--accent); }}

    .tg-btn {{
      display: inline-flex;
      align-items: center;
      gap: 0.5rem;
      background: linear-gradient(135deg, #2AABEE, #229ED9);
      color: #fff;
      text-decoration: none;
      font-size: 0.88rem;
      font-family: sans-serif;
      font-weight: 600;
      padding: 0.5rem 1.1rem;
      border-radius: 8px;
      transition: opacity .2s;
    }}
    .tg-btn:hover {{ opacity: 0.85; }}

    .copy-btn {{
      background: transparent;
      border: 1px solid var(--border);
      color: var(--accent);
      font-size: 0.82rem;
      padding: 0.4rem 0.9rem;
      border-radius: 6px;
      cursor: pointer;
      transition: background .2s;
    }}
    .copy-btn:hover {{ background: rgba(201,168,76,0.08); }}

    @media (max-width: 480px) {{
      .header {{ flex-direction: column; }}
      .lyrics-wrap {{ padding: 1.2rem; }}
    }}
  </style>
</head>
<body>
<div class="container">
  <div class="header">
    {"<img class='cover' src='" + og_img + "' alt='Album Art' loading='lazy'/>" if og_img else "<div class='cover-placeholder'>🎵</div>"}
    <div class="meta">
      <div class="song-title">{title_esc}</div>
      <div class="artist">{artist_esc}</div>
      <span class="badge">Lyrics</span>
    </div>
  </div>

  <div class="lyrics-wrap">
    <div class="lyrics" id="lyrics-text">{lyrics_html}</div>
  </div>

  <div class="footer">
    {"<a class='source-link' href='" + _esc(song.source_url) + "' target='_blank' rel='noopener'>View on Genius ↗</a>" if song.source_url else "<span></span>"}
    <div style="display:flex;gap:.6rem;align-items:center;">
      <button class="copy-btn" onclick="copyLyrics()">📋 Copy</button>
      <a class="tg-btn" href="https://t.me/YourBotUsername">Open in Telegram</a>
    </div>
  </div>
</div>

<script>
function copyLyrics() {{
  const el = document.getElementById('lyrics-text');
  const text = el.innerText;
  navigator.clipboard.writeText(text).then(() => {{
    const btn = document.querySelector('.copy-btn');
    btn.textContent = '✅ Copied!';
    setTimeout(() => btn.textContent = '📋 Copy', 2000);
  }});
}}
</script>
</body>
</html>"""


def _esc(text: str) -> str:
    import html
    return html.escape(str(text))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("web_server:app", host="0.0.0.0", port=8000, reload=False)
