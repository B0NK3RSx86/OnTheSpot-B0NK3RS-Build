# Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
"""Own update channel of OnTheSpot-B0NK3RS-Build.

Every release of the repository (default ``B0NK3RSx86/OnTheSpot-B0NK3RS-Build``)
carries a small ``latest.json`` next to the zips. OnTheSpot reads it from
``https://github.com/<repo>/releases/latest/download/latest.json``, picks the
zip that fits this installation, downloads it with progress, checks size and
SHA-256 and then hands it to the tested "Update from file" process
(local_update), which prepares, swaps and restarts.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

import requests

from . import local_update
from .otsconfig import config
from .runtimedata import get_logger, notification_hook

logger = get_logger("own_update")

DEFAULT_REPOSITORY = "B0NK3RSx86/OnTheSpot-B0NK3RS-Build"
PRODUCT_NAME = "OnTheSpot-B0NK3RS-Build"
MANIFEST_NAME = "latest.json"
CACHE_FILENAME = "own-update-status.json"
CACHE_MAX_AGE_SECONDS = 6 * 60 * 60
MAX_MANIFEST_BYTES = 256 * 1024
MAX_DOWNLOAD_BYTES = 1024 * 1024 * 1024
# GitHub serves release files from these hosts (after redirects).
ALLOWED_HOSTS = {
    "github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
    "github-releases.githubusercontent.com",
}
_SAFE_NAME = re.compile(r"^[A-Za-z0-9._-]{1,200}\.zip$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
VARIANTS = ("windows-onefile", "windows-onedir", "mac-app-x86_64", "mac-app-arm64")

_check_lock = threading.Lock()
_state_lock = threading.Lock()
_cancel = threading.Event()
_state: dict[str, Any] = {"phase": "idle"}
_notified_version = ""


class OwnUpdateError(Exception):
    """A problem the user can act on; the message is shown as is."""


def repository() -> str:
    """The configured ``owner/repository`` of the own update channel."""
    value = str(config.get("own_update_repository") or DEFAULT_REPOSITORY).strip().rstrip("/")
    value = re.sub(r"^https?://github\.com/", "", value, flags=re.IGNORECASE).removesuffix(".git").strip("/")
    return value if re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", value) else DEFAULT_REPOSITORY


def manifest_url(repo: str | None = None) -> str:
    return f"https://github.com/{repo or repository()}/releases/latest/download/{MANIFEST_NAME}"


def release_page(repo: str | None = None, version: str = "") -> str:
    repo = repo or repository()
    return f"https://github.com/{repo}/releases/tag/v{version}" if version else f"https://github.com/{repo}/releases/latest"


def _allowed(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme == "https" and (parsed.hostname or "").lower() in ALLOWED_HOSTS


def variant_of(runtime: dict[str, Any]) -> str:
    """Which zip of a release fits this installation ("" if none)."""
    kind = runtime.get("kind")
    if kind in ("windows-onefile", "windows-onedir"):
        return str(kind)
    if kind == "mac-app" and runtime.get("arch") in ("x86_64", "arm64"):
        return f"mac-app-{runtime['arch']}"
    return ""


def parse_manifest(data: Any, repo: str) -> dict[str, Any]:
    """Validate latest.json; raises OwnUpdateError for anything unexpected."""
    if not isinstance(data, dict):
        raise OwnUpdateError("The update information has an unknown format.")
    version = local_update.clean_version(data.get("version"))
    if not re.fullmatch(r"\d+(?:\.\d+){1,3}", version or ""):
        raise OwnUpdateError("The update information names no valid version.")
    files: dict[str, dict[str, Any]] = {}
    for variant, entry in (data.get("files") or {}).items():
        if variant not in VARIANTS or not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "")
        sha = str(entry.get("sha256") or "").lower()
        try:
            size = int(entry.get("size") or 0)
        except (TypeError, ValueError):
            size = 0
        if not _SAFE_NAME.match(name) or not _SHA256.match(sha) or not 0 < size <= MAX_DOWNLOAD_BYTES:
            continue
        url = str(entry.get("url") or f"https://github.com/{repo}/releases/download/v{version}/{name}")
        if not _allowed(url):
            continue
        files[variant] = {"name": name, "size": size, "sha256": sha, "url": url}
    return {
        "version": version,
        "published": str(data.get("published") or "")[:40],
        "notes": str(data.get("notes") or "")[:4000],
        "release_url": release_page(repo, version),
        "files": files,
    }


def _cache_path() -> Path:
    return local_update.update_dir() / CACHE_FILENAME


def _read_cache() -> dict[str, Any] | None:
    try:
        cached = json.loads(_cache_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(cached, dict) or cached.get("repository") != repository():
        return None
    return cached


def check(force: bool = False) -> dict[str, Any]:
    """Look for a newer version of this build (cached for a few hours)."""
    global _notified_version
    with _check_lock:
        current = local_update.current_version()
        if not force:
            cached = _read_cache()
            if cached and time.time() - float(cached.get("checked_at") or 0) < CACHE_MAX_AGE_SECONDS:
                cached["current_version"] = current
                cached["update_available"] = local_update.compare_versions(cached.get("latest_version", ""), current) == "newer"
                return cached
        repo = repository()
        runtime = local_update.runtime_info()
        variant = variant_of(runtime)
        result: dict[str, Any] = {
            "product": PRODUCT_NAME,
            "repository": repo,
            "current_version": current,
            "latest_version": "",
            "update_available": False,
            "published": "",
            "notes": "",
            "release_url": release_page(repo),
            "file": None,
            "variant": variant,
            "supported": bool(runtime.get("supported")) and bool(variant),
            "checked_at": time.time(),
            "error": "",
        }
        try:
            response = requests.get(
                manifest_url(repo), timeout=15, headers={"User-Agent": PRODUCT_NAME}, stream=True
            )
            if response.status_code == 404:
                raise OwnUpdateError(f"No release with update information found in {repo} yet.")
            response.raise_for_status()
            if not _allowed(response.url):
                raise OwnUpdateError("The update information came from an unexpected address.")
            raw = response.raw.read(MAX_MANIFEST_BYTES + 1, decode_content=True)
            if len(raw) > MAX_MANIFEST_BYTES:
                raise OwnUpdateError("The update information is too large.")
            manifest = parse_manifest(json.loads(raw.decode("utf-8")), repo)
            result.update(
                latest_version=manifest["version"],
                published=manifest["published"],
                notes=manifest["notes"],
                release_url=manifest["release_url"],
                file=manifest["files"].get(variant),
            )
            result["update_available"] = local_update.compare_versions(manifest["version"], current) == "newer"
            if result["update_available"] and not result["file"] and result["supported"]:
                result["error"] = "The new version has no download for this system yet."
        except OwnUpdateError as exc:
            result["error"] = str(exc)
        except (requests.RequestException, ValueError) as exc:
            logger.info("Own update check failed: %s", exc)
            result["error"] = "Could not reach GitHub. Check the internet connection and try again."
        try:
            _cache_path().write_text(json.dumps(result), encoding="utf-8")
        except OSError:
            pass
        if result["update_available"] and result["latest_version"] != _notified_version:
            _notified_version = result["latest_version"]
            try:
                notification_hook(
                    "Update available",
                    f"{PRODUCT_NAME} {result['latest_version']} is available (Diagnostics → Updates).",
                    result["release_url"],
                )
            except Exception:
                pass
        return result


def check_on_start(delay: float = 20.0) -> None:
    """Background check shortly after start (if enabled in the settings)."""
    if not config.get("own_update_check_on_start", True):
        return

    def run() -> None:
        time.sleep(delay)
        try:
            check(force=False)
        except Exception as exc:  # never disturb the start
            logger.info("Own update check on start failed: %s", exc)

    threading.Thread(target=run, name="ots-own-update-check", daemon=True).start()


# ---------------------------------------------------------------------------
# Download and install


def _set_state(**values: Any) -> None:
    with _state_lock:
        _state.update(values)


def state_snapshot() -> dict[str, Any]:
    with _state_lock:
        return dict(_state)


def cancel() -> None:
    _cancel.set()


def _download(file: dict[str, Any], target: Path) -> None:
    expected = int(file["size"])
    digest = hashlib.sha256()
    received = 0
    started = time.monotonic()
    with requests.get(file["url"], stream=True, timeout=30, headers={"User-Agent": PRODUCT_NAME}) as response:
        response.raise_for_status()
        if not _allowed(response.url):
            raise OwnUpdateError("The download came from an unexpected address.")
        with open(target, "wb") as handle:
            for chunk in response.iter_content(chunk_size=256 * 1024):
                if _cancel.is_set():
                    raise OwnUpdateError("Download cancelled.")
                if not chunk:
                    continue
                received += len(chunk)
                if received > expected:
                    raise OwnUpdateError("The download is larger than announced – stopped for safety.")
                handle.write(chunk)
                digest.update(chunk)
                elapsed = max(time.monotonic() - started, 0.001)
                _set_state(received=received, speed=received / elapsed)
    _set_state(phase="verifying")
    if received != expected:
        raise OwnUpdateError("The download is incomplete. Please try again.")
    if digest.hexdigest() != file["sha256"]:
        raise OwnUpdateError("The downloaded file does not match its checksum – it was not installed.")


def start_install(on_ready: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
    """Download the fitting zip and install it via "Update from file"."""
    with _state_lock:
        if _state.get("phase") in ("downloading", "verifying", "installing"):
            raise OwnUpdateError("An update is already running.")
    info = check(force=True)
    if info.get("error"):
        raise OwnUpdateError(info["error"])
    if not info.get("supported"):
        raise OwnUpdateError("Online updates work in the Windows and Mac builds only.")
    if not info.get("update_available"):
        raise OwnUpdateError("This is already the newest version.")
    file = info.get("file")
    if not file:
        raise OwnUpdateError("The new version has no download for this system yet.")
    _cancel.clear()
    _set_state(
        phase="downloading", received=0, total=int(file["size"]), speed=0.0, error="",
        from_version=info["current_version"], to_version=info["latest_version"], file_name=file["name"],
    )

    def run() -> None:
        part = local_update.update_dir() / "own-download.part"
        try:
            _download(file, part)
            _set_state(phase="installing")
            described = local_update.accept_upload(part, file["name"])
            if not described.get("compatible"):
                raise OwnUpdateError(described.get("problem") or "The downloaded file does not fit this installation.")
            local_update.start_apply("upload", False, on_ready)
        except Exception as exc:
            message = str(exc) if isinstance(exc, (OwnUpdateError, local_update.UpdateError)) else f"Download failed ({exc})."
            phase = "cancelled" if _cancel.is_set() else "error"
            logger.info("Own update stopped: %s", message)
            _set_state(phase=phase, error=message)
            try:
                part.unlink(missing_ok=True)
            except OSError:
                pass

    threading.Thread(target=run, name="ots-own-update", daemon=True).start()
    return state_snapshot()
