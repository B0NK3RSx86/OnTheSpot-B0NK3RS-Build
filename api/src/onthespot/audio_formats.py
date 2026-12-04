# Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
"""Output formats, best-quality presets and one-pass conversion.

Every download profile names an output format. For each format this module
picks the best settings automatically and converts, tags and embeds the
cover in a single ffmpeg run (previously three runs, each rewriting the whole
file).

Quality rules:

* Same codec as the source (e.g. MP3 → MP3, FLAC → FLAC, AAC → AAC): the
  audio is copied, never re-encoded, unless the profile asks for a *lower*
  bitrate than the source has.
* Lossless targets keep the source's sample rate and bit depth (24 bit /
  96 kHz from Qobuz or Tidal stays 24/96). Lossy sources become 16 bit.
* Lossy targets use the source sample rate, capped at 48 kHz.
* "DJ (rekordbox)" writes AIFF 16 bit / 44.1 kHz with ID3 tags and cover,
  dithered when the bit depth is reduced. "DJ Hi-Res" keeps up to 24 bit /
  96 kHz.
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass, field
from io import BytesIO

import requests
from PIL import Image

from .otsconfig import config
from .runtimedata import get_logger
from .constants import BUILTIN_PROFILES, HTTP_TIMEOUT  # noqa: F401  (re-exported)
from .utils import (
    _embed_with_music_tag,
    _save_image,
    build_metadata_args,
    fix_mp3_metadata,
)

logger = get_logger("audio_formats")

LOSSY_CODECS = {"mp3", "aac", "vorbis", "opus", "mp2", "ac3", "eac3", "wmav2"}

_ALIASES = {
    "m4a": "aac",
    "mp4": "aac",
    "aif": "aiff",
    "vorbis": "ogg",
    "wave": "wav",
    "source": "original",
    "dj-rekordbox": "dj",
}


def normalise_format(fmt: str) -> str:
    fmt = (fmt or "").lower().strip().lstrip(".")
    return _ALIASES.get(fmt, fmt)


def is_lossless_format(fmt: str) -> bool:
    return normalise_format(fmt) in {"flac", "alac", "wav", "aiff", "dj", "dj-hires"}


@dataclass
class SourceInfo:
    codec: str = ""
    sample_rate: int = 0
    bits: int = 0
    channels: int = 2
    bitrate_kbps: int = 0

    @property
    def lossy(self) -> bool:
        return self.codec in LOSSY_CODECS


_STREAM_RE = re.compile(r"Stream #\d+:\d+.*?: Audio: ([^,\s]+)[^,]*, (\d+) Hz, ([^,]+), ([^,\n]+)(?:, (\d+) kb/s)?")


def probe_audio(path: str) -> SourceInfo:
    """Read codec, sample rate, bit depth and bitrate with ``ffmpeg -i``."""
    try:
        result = subprocess.run(
            [config.get("_ffmpeg_bin_path"), "-hide_banner", "-i", path],
            capture_output=True,
            text=True,
            errors="replace",
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        logger.warning("Could not probe %s: %s", path, exc)
        return SourceInfo()
    match = _STREAM_RE.search(result.stderr)
    if not match:
        return SourceInfo()
    codec, rate, layout, sample_fmt, kbps = match.groups()
    bits_match = re.search(r"\((\d+) bit\)", sample_fmt)
    if bits_match:
        bits = int(bits_match.group(1))
    elif sample_fmt.startswith(("s32", "flt", "dbl")) and codec not in LOSSY_CODECS:
        bits = 24
    else:
        bits = 16
    count = re.match(r"\s*(\d+) channels", layout)
    if count:
        channels = int(count.group(1))
    else:
        channels = 1 if "mono" in layout else (2 if "stereo" in layout else 6)
    if not kbps:
        overall = re.search(r"bitrate: (\d+) kb/s", result.stderr)
        kbps = overall.group(1) if overall else 0
    return SourceInfo(codec.lower(), int(rate), bits, channels, int(kbps or 0))


@dataclass
class Plan:
    ext: str  # with leading dot
    args: list[str] = field(default_factory=list)
    copy: bool = False
    cover_via_ffmpeg: bool = True
    description: str = ""


# Containers that can hold each codec without re-encoding; the first entry is
# used when the download's extension does not fit the codec.
_CODEC_CONTAINERS = {
    "vorbis": (".ogg",),
    "opus": (".ogg", ".opus", ".webm"),
    "mp3": (".mp3",),
    "aac": (".m4a", ".mp4", ".aac"),
    "alac": (".m4a",),
    "flac": (".flac",),
}


def _lossy_rate(src: SourceInfo) -> list[str]:
    rate = src.sample_rate or 44100
    if rate > 48000:
        rate = 48000 if rate % 48000 == 0 else 44100
    return ["-ar", str(rate)]


def _pcm_bits(src: SourceInfo, max_bits: int = 24) -> int:
    if src.lossy or not src.bits:
        return 16
    return 24 if src.bits > 16 and max_bits >= 24 else 16


def plan_conversion(src: SourceInfo, source_ext: str, fmt: str, bitrate: int) -> Plan:
    """Decide container, codec and options for *fmt* given the source."""
    fmt = normalise_format(fmt)
    source_ext = source_ext if source_ext.startswith(".") else f".{source_ext}"
    downmix = ["-ac", "2"] if src.channels > 2 else []

    def same_codec_copy(codec: str) -> bool:
        if src.codec != codec:
            return False
        # Copy unless the user explicitly wants a lower bitrate than the source.
        return not (bitrate and src.bitrate_kbps and bitrate < src.bitrate_kbps - 8)

    if fmt in ("original", ""):
        # The container must match the codec that is actually in the file,
        # otherwise "-c:a copy" fails (e.g. Vorbis cannot go into .mp3).
        allowed = _CODEC_CONTAINERS.get(src.codec)
        if allowed and source_ext.lower() not in allowed:
            source_ext = allowed[0]
        return Plan(source_ext, ["-c:a", "copy"], copy=True, cover_via_ffmpeg=source_ext in (".mp3", ".m4a", ".flac"),
                    description="original stream, no conversion")

    if fmt == "mp3":
        if same_codec_copy("mp3"):
            return Plan(".mp3", ["-c:a", "copy"], copy=True, description="MP3 copied")
        kbps = bitrate if 0 < bitrate <= 320 else 320
        return Plan(".mp3", ["-c:a", "libmp3lame", "-b:a", f"{kbps}k", *_lossy_rate(src), *downmix],
                    description=f"MP3 {kbps} kbps")

    if fmt == "aac":
        if same_codec_copy("aac"):
            return Plan(".m4a", ["-c:a", "copy"], copy=True, description="AAC copied")
        kbps = bitrate if 0 < bitrate <= 320 else 256
        return Plan(".m4a", ["-c:a", "aac", "-b:a", f"{kbps}k", *_lossy_rate(src), *downmix],
                    description=f"AAC {kbps} kbps")

    if fmt == "opus":
        if same_codec_copy("opus"):
            return Plan(".opus", ["-c:a", "copy"], copy=True, cover_via_ffmpeg=False, description="Opus copied")
        kbps = bitrate if 0 < bitrate <= 510 else 256
        return Plan(".opus", ["-c:a", "libopus", "-b:a", f"{kbps}k", "-vbr", "on", "-ar", "48000", *downmix],
                    cover_via_ffmpeg=False, description=f"Opus {kbps} kbps")

    if fmt == "ogg":
        if same_codec_copy("vorbis"):
            return Plan(".ogg", ["-c:a", "copy"], copy=True, cover_via_ffmpeg=False, description="Vorbis copied")
        return Plan(".ogg", ["-c:a", "libvorbis", "-q:a", "10", *_lossy_rate(src), *downmix],
                    cover_via_ffmpeg=False, description="OGG Vorbis q10")

    if fmt == "flac":
        if src.codec == "flac":
            return Plan(".flac", ["-c:a", "copy"], copy=True, description="FLAC copied")
        bits = _pcm_bits(src)
        return Plan(".flac", ["-c:a", "flac", "-sample_fmt", "s16" if bits == 16 else "s32", *downmix],
                    description=f"FLAC {bits} bit")

    if fmt == "alac":
        if src.codec == "alac":
            return Plan(".m4a", ["-c:a", "copy"], copy=True, description="ALAC copied")
        bits = _pcm_bits(src)
        return Plan(".m4a", ["-c:a", "alac", "-sample_fmt", "s16p" if bits == 16 else "s32p", *downmix],
                    description=f"ALAC {bits} bit")

    if fmt == "wav":
        bits = _pcm_bits(src)
        # WAV has no reliable cover/tag support in most players.
        return Plan(".wav", ["-c:a", f"pcm_s{bits}le", *downmix], cover_via_ffmpeg=False,
                    description=f"WAV {bits} bit")

    if fmt == "aiff":
        bits = _pcm_bits(src)
        return Plan(".aiff", ["-c:a", f"pcm_s{bits}be", "-write_id3v2", "1", "-id3v2_version", "3", *downmix],
                    description=f"AIFF {bits} bit")

    if fmt == "dj":
        # rekordbox / all Pioneer players: AIFF 16 bit / 44.1 kHz, dithered.
        return Plan(
            ".aiff",
            [
                "-c:a", "pcm_s16be",
                "-af", "aresample=44100:dither_method=triangular",
                "-ac", "2",
                "-write_id3v2", "1", "-id3v2_version", "3",
            ],
            description="DJ AIFF 16 bit / 44.1 kHz",
        )

    if fmt == "dj-hires":
        bits = _pcm_bits(src)
        rate = src.sample_rate or 44100
        args = ["-c:a", f"pcm_s{bits}be", "-ac", "2", "-write_id3v2", "1", "-id3v2_version", "3"]
        if rate > 96000:
            args[2:2] = ["-af", "aresample=96000"]
        return Plan(".aiff", args, description=f"DJ Hi-Res AIFF {bits} bit / {min(rate, 96000)} Hz")

    # Unknown custom format: previous behaviour (container from the name, bitrate).
    return Plan(f".{fmt}", ["-b:a", f"{bitrate or 320}k", *_lossy_rate(src), *downmix], description=f"{fmt} (custom)")


def target_extension(fmt: str, temp_file: str, source_ext: str) -> str:
    return plan_conversion(probe_audio(temp_file), source_ext, fmt, 0).ext


def fetch_cover(target_dir: str, metadata) -> str | None:
    """Download the artwork once to ``<dir>/cover.<fmt>``; returns its path."""
    if not metadata.get("image_url"):
        return None
    image_format = config.get("album_cover_format")
    image_path = os.path.join(target_dir, f"cover.{image_format}")
    try:
        response = requests.get(metadata["image_url"], timeout=HTTP_TIMEOUT)
        response.raise_for_status()
        img = Image.open(BytesIO(response.content))
        _save_image(img, image_path, image_format)
        return image_path
    except Exception as exc:  # artwork is optional
        logger.error("Failed to download cover: %s", exc)
        return None


def _run(command: list[str]) -> None:
    logger.debug("ffmpeg: %s", command)
    kwargs = {"shell": False, "stdin": subprocess.DEVNULL}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    subprocess.check_call(command, **kwargs)


def transcode_and_tag(item: dict, metadata: dict, temp_file: str, final_stem: str, fmt: str, bitrate: int, source_ext: str) -> str:
    """Convert *temp_file* to *fmt*, write tags and cover in one ffmpeg run.

    Returns the final file path. *final_stem* is the target path without
    extension.
    """
    src = probe_audio(temp_file)
    plan = plan_conversion(src, source_ext, fmt, bitrate)
    final_path = final_stem + plan.ext
    os.makedirs(os.path.dirname(os.path.abspath(final_path)), exist_ok=True)
    logger.info("Converting: %s → %s", src.codec or source_ext, plan.description)

    want_cover = config.get("embed_cover") or config.get("save_album_cover")
    cover_path = fetch_cover(os.path.dirname(os.path.abspath(final_path)), metadata) if want_cover else None
    embed_in_pass = bool(
        cover_path
        and config.get("embed_cover")
        and plan.cover_via_ffmpeg
        and not config.get("windows_10_explorer_thumbnails")
    )

    command = [config.get("_ffmpeg_bin_path"), "-y", "-i", temp_file]
    if not config.get("debug_mode", False):
        command += ["-loglevel", "error", "-hide_banner", "-nostats"]
    if embed_in_pass:
        command += ["-i", cover_path, "-map", "0:a", "-map", "1:v", "-c:v", "copy",
                    "-disposition:v:0", "attached_pic",
                    "-metadata:s:v", "title=Cover", "-metadata:s:v", "comment=Cover (front)"]
    else:
        command += ["-map", "0:a"]
    command += ["-threads", "0", *plan.args]
    if plan.ext == ".mp3":
        command += ["-id3v2_version", "3"]
    item_for_tags = dict(item)
    item_for_tags["file_path"] = final_path
    command += build_metadata_args(item_for_tags, metadata, plan.ext)
    for param in config.get("ffmpeg_args") or []:
        command.append(param)
    command.append(final_path)
    _run(command)

    # Formats ffmpeg cannot attach pictures to (Opus/OGG) or the Windows
    # Explorer compatibility mode use music_tag after the pass.
    if cover_path and config.get("embed_cover") and not embed_in_pass and plan.ext != ".wav":
        try:
            _embed_with_music_tag(final_path, cover_path)
        except Exception as exc:
            logger.warning("Could not embed cover into %s: %s", final_path, exc)
    if plan.ext == ".mp3":
        fix_mp3_metadata(final_path)

    if cover_path and not config.get("save_album_cover") and os.path.exists(cover_path):
        os.remove(cover_path)
    if os.path.exists(temp_file) and os.path.abspath(temp_file) != os.path.abspath(final_path):
        os.remove(temp_file)
    return final_path
