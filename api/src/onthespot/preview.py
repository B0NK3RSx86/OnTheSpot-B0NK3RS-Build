# Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
"""Track previews for the search list.

Resolution order:

1. A preview link the search result already carries (Deezer, Apple Music,
   Spotify when it still provides one) is played directly by the browser.
2. Deezer by id, then by ISRC, then by "artist + title" search: Deezer's
   30-second MP3 previews are public. This covers Spotify (which mostly
   returns no preview for new apps), Tidal and Qobuz.
3. SoundCloud, YouTube Music and Bandcamp: yt-dlp finds the stream and
   ffmpeg cuts 30 seconds from the middle of the track into an MP3 that the
   browser can play (also for HLS streams browsers cannot play natively).
"""

from __future__ import annotations

import secrets
import subprocess
import threading
import time
from typing import Any, Iterator

import requests

from .constants import HTTP_TIMEOUT
from .otsconfig import config
from .runtimedata import get_logger

logger = get_logger("preview")

PREVIEW_SECONDS = 30
_STREAM_TTL = 15 * 60
_DEEZER_API = "https://api.deezer.com"
_YTDLP_SERVICES = {"soundcloud", "youtube_music", "youtube", "bandcamp"}

_streams: dict[str, tuple[float, str, dict, float]] = {}
_lock = threading.Lock()


class PreviewNotFound(Exception):
    pass


def _deezer_get(path: str, params: dict | None = None) -> dict:
    resp = requests.get(f"{_DEEZER_API}{path}", params=params, timeout=HTTP_TIMEOUT)
    resp.raise_for_status()
    data = resp.json()
    if isinstance(data, dict) and data.get("error"):
        return {}
    return data


def deezer_preview(item_id: str = "", isrc: str = "", title: str = "", artist: str = "") -> str:
    """Find a Deezer 30-second preview by id, ISRC or artist/title."""
    if item_id:
        url = _deezer_get(f"/track/{item_id}").get("preview")
        if url:
            return url
    if isrc:
        url = _deezer_get(f"/track/isrc:{isrc}").get("preview")
        if url:
            return url
    if title:
        query = f'track:"{title}"' + (f' artist:"{artist}"' if artist else "")
        for hit in (_deezer_get("/search", {"q": query, "limit": 5}).get("data") or []):
            if hit.get("preview"):
                return hit["preview"]
    return ""


def _register_stream(url: str, headers: dict, start: float) -> str:
    key = secrets.token_urlsafe(16)
    now = time.time()
    with _lock:
        for old in [k for k, v in _streams.items() if now - v[0] > _STREAM_TTL]:
            _streams.pop(old, None)
        _streams[key] = (now, url, headers or {}, start)
    return key


def _ytdlp_stream(url: str, duration: float) -> str:
    from yt_dlp import YoutubeDL

    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "format": "bestaudio/best",
    }
    with YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False) or {}
    stream_url = info.get("url")
    if not stream_url and info.get("requested_formats"):
        stream_url = info["requested_formats"][0].get("url")
    if not stream_url:
        raise PreviewNotFound("No playable stream found")
    length = float(info.get("duration") or duration or 0)
    # Start a bit into the track: intros are often quiet.
    start = 0.0 if length <= PREVIEW_SECONDS + 5 else min(max(length * 0.3, 0.0), length - PREVIEW_SECONDS)
    return _register_stream(stream_url, info.get("http_headers") or {}, start)


def resolve(service: str, item_id: str = "", url: str = "", isrc: str = "", title: str = "",
            artist: str = "", duration: float = 0) -> dict[str, Any]:
    service = (service or "").lower()
    if service == "deezer":
        found = deezer_preview(item_id=item_id)
        if found:
            return {"url": found, "source": "deezer"}
    if service in _YTDLP_SERVICES and url:
        try:
            key = _ytdlp_stream(url, duration)
            return {"url": f"/preview/audio/{key}", "source": service}
        except Exception as exc:
            logger.info("No stream preview for %s: %s", url, exc)
    # Spotify, Tidal, Qobuz, Apple Music and everything else: same recording on Deezer.
    found = deezer_preview(isrc=isrc, title=title, artist=artist)
    if found:
        return {"url": found, "source": "deezer"}
    raise PreviewNotFound("No preview available for this track")


def has_stream(key: str) -> bool:
    with _lock:
        return key in _streams


def stream_audio(key: str) -> Iterator[bytes]:
    """Yield an MP3 cut of the registered stream (ffmpeg → stdout)."""
    with _lock:
        entry = _streams.get(key)
    if not entry:
        raise PreviewNotFound("Preview expired")
    _created, url, headers, start = entry
    command = [config.get("_ffmpeg_bin_path"), "-hide_banner", "-loglevel", "error"]
    if headers:
        command += ["-headers", "".join(f"{k}: {v}\r\n" for k, v in headers.items())]
    command += ["-ss", f"{start:.1f}", "-t", str(PREVIEW_SECONDS), "-i", url,
                "-vn", "-ac", "2", "-c:a", "libmp3lame", "-b:a", "160k", "-f", "mp3", "pipe:1"]
    proc = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        while True:
            chunk = proc.stdout.read(16384)
            if not chunk:
                break
            yield chunk
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
