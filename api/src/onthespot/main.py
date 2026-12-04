# Modified for OnTheSpot-B0NK3RS-Build by B0NK3RS (2026). Changes: see docs/CHANGELOG.md
import asyncio
import json
import mimetypes
import logging
import os
import re
import secrets
import shutil
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, Request, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from starlette.concurrency import iterate_in_threadpool
import requests
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import (
    FileResponse,
    JSONResponse,
    StreamingResponse,
)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, TypeAdapter
from pydantic_core import ValidationError

# librespot currently ships protobuf files generated for the compatibility
# runtime. Keep source launches aligned with Docker, which sets this variable
# in its runtime environment, so local Windows starts do not fail on import.
os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")


from .accounts import FillAccountPool, get_account_token
from .api.apple_music import apple_music_add_account
from .api.bandcamp import bandcamp_add_account
from .api.crunchyroll import crunchyroll_add_account
from .api.deezer import deezer_add_account
from .api.generic import generic_add_account
from .api.qobuz import qobuz_add_account
from .api.registry import SERVICE_SEARCH_FUNCTIONS
from .api.soundcloud import soundcloud_add_account
from .api.spotify import (
    add_spotify_zeroconf_login,
    spotify_connect_status,
    spotify_get_search_results,
    spotify_new_session,
)
from .api.tidal import tidal_add_account_pt1, tidal_add_account_pt2
from .api.youtube_music import youtube_music_add_account
from .basemodels import *
from .constants import _SEARCH_FILTER_TYPES, _SEARCH_SERVICE_FILTER_KEYS, ItemStatus
from .downloader import DownloadWorker, RetryWorker
from .export_locations import (
    default_export_directory,
    set_default_export_directory,
    write_export_file,
)
from .library import (
    verify_file,
)
from . import backup_transfer, own_update
from .otsconfig import config
from . import local_update
from .parse_item import search
from .parsingworker import ParsingWorker
from .resources.exceptions import UnsupportedItemError
from .runtimedata import (
    account_pool,
    adopt_loggers,
    download_paused,
    stop_requeue_ids,
    download_queue,
    download_queue_lock,
    get_logger,
    get_rate_limit_state,
    notification_hook,
    parsing,
    pending,
    progress_hook,
    subscribe_websocket,
    unsubscribe_websocket,
)
from .statistics import export_history, import_history
from .updater import (
    check_for_updates,
)
from .utils import open_item, reveal_in_file_manager
from . import history_store, preview, queue_store
from .log_index import log_index
from .youtube_auth import (
    managed_youtube_cookie_path,
    store_youtube_cookie_file,
    validate_youtube_browser,
    validate_youtube_cookie_file,
    youtube_auth_status,
)

log_level = os.environ.get("LOG_LEVEL", "INFO")
logger = get_logger("gui")
# ---------------------------------------------------------------------------
# ONTHESPOT BOOTSTRAP
# ---------------------------------------------------------------------------

# define workers here to allow app to access them
# but start/stop them on lifespan events
parsing_worker = ParsingWorker()


def _configured_download_workers() -> int:
    """Number of parallel download workers from ``maximum_download_workers``."""
    try:
        count = int(config.get("maximum_download_workers") or 1)
    except (TypeError, ValueError):
        count = 1
    return max(1, min(count, 8))


# Previously only one worker was ever started, so the setting had no effect.
# Each worker pulls the next waiting item, so N workers = N parallel downloads.
download_workers = [DownloadWorker() for _ in range(_configured_download_workers())]
for _index, _worker in enumerate(download_workers):
    _worker.thread.name = f"ots-download-{_index + 1}"
downloadworker = download_workers[0]
queue_saver = queue_store.QueueSaver()
# spotifymirrorworker = MirrorSpotifyPlayback()
retryworker = RetryWorker()
fillaccountpool = FillAccountPool()
_spotify_companion_pairings: dict[str, float] = {}
_spotify_companion_pairing_lock = threading.Lock()
_SPOTIFY_COMPANION_PAIRING_TTL = 10 * 60


##ONTHESPOT BRIDGE FUNCTIONS
def add_spotify_account():
    """
    Initiates the process to add a Spotify account.
    """
    logger.info("Add spotify account clicked")
    login_worker = threading.Thread(target=add_spotify_account_worker)
    login_worker.daemon = True
    login_worker.start()


def add_spotify_account_worker():
    """
    Worker function to add a Spotify account.
    """
    try:
        if spotify_new_session():
            config.set("active_account_number", len(account_pool))
            config.save()
        else:
            logger.info("Spotify account already exists or sign-in was cancelled")
    except Exception as exc:
        logger.exception("Spotify Connect sign-in worker failed")
        notification_hook(
            "Spotify Connect sign-in failed",
            f"Could not start the local Spotify Connect worker: {exc}",
        )


def add_tidal_account():
    """
    Initiates the process to add a Tidal account.
    """
    logger.info("Add Tidal account clicked")
    device_code, verification_url = tidal_add_account_pt1()
    logger.info(
        "Login Service Started head to <a style='color: #6495ed;' href='https://%s'>https://%s</a> to continue.",
        verification_url,
        verification_url,
    )
    notification_hook(title="Continue Login - Go to the URL", url=f"https://{verification_url}")
    login_worker = threading.Thread(target=add_tidal_account_worker, args=(device_code,))
    login_worker.daemon = True
    login_worker.start()


def add_tidal_account_worker(device_code):
    """
    Worker function to complete the Tidal account addition.

    :param device_code: Device code required for Tidal login.
    """
    if tidal_add_account_pt2(device_code):
        config.set("active_account_number", len(account_pool))
        config.save()
        logger.info("Tidal Worker Authorized. Account Added.")
        fillaccountpool.stop()
        time.sleep(1)
        relogin()
        notification_hook("Tidal Login Complete", "The account is signing in.")
    else:
        logger.error("Error Adding Account or Account already exists")
        notification_hook("Login Error", "Check the logs")


def _positive_int(value: Any) -> int | None:
    """Return *value* as a positive int, or None when missing/invalid."""
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def search_service_catalogs(
    search_term: str,
    search_filters: dict[str, Any] | None = None,
    selected_services: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Search every currently authenticated worker service.

    Provider search functions are blocking and independent, so they run in a
    small bounded thread pool.  A failing provider is isolated from the other
    workers and simply contributes no results.
    """
    query = search_term.strip()
    if not query:
        return []

    filters = search_filters or {}
    if selected_services is None and isinstance(filters.get("services"), list):
        selected_services = [str(value) for value in filters["services"]]
    allowed_services = (
        {service for service in selected_services if service in SERVICE_SEARCH_FUNCTIONS}
        if selected_services is not None
        else None
    )
    if allowed_services == set():
        return []
    selected_filter_keys = {key for key in _SEARCH_FILTER_TYPES if filters.get(key, True)}
    if not selected_filter_keys:
        return []

    services = list(
        dict.fromkeys(
            str(account.get("service", ""))
            for account in account_pool
            if account.get("service") in SERVICE_SEARCH_FUNCTIONS
            and (allowed_services is None or account.get("service") in allowed_services)
        )
    )
    jobs: list[tuple[str, Any, Any]] = []
    for service in services:
        try:
            token = get_account_token(service)
        except (IndexError, KeyError, TypeError) as exc:
            logger.warning("Unable to obtain a %s search token: %s", service, exc)
            continue
        if token is False:
            continue
        jobs.append((service, token, SERVICE_SEARCH_FUNCTIONS[service]))

    def run_provider(
        job: tuple[str, Any, Any],
    ) -> tuple[str, list[dict[str, Any]], set[str]]:
        service, token, search_function = job
        service_filter_keys = selected_filter_keys.intersection(
            _SEARCH_SERVICE_FILTER_KEYS.get(service, selected_filter_keys)
        )
        if not service_filter_keys:
            return service, [], set()

        provider_types: list[str] = []
        accepted_result_types: set[str] = set()
        for key in service_filter_keys:
            for item_type in _SEARCH_FILTER_TYPES[key]:
                if item_type not in provider_types:
                    provider_types.append(item_type)
                accepted_result_types.add(item_type)
        if "podcasts" in service_filter_keys:
            accepted_result_types.update({"podcast", "podcast_episode"})

        try:
            raw = search_function(token, query, provider_types)
            return (
                service,
                raw if isinstance(raw, list) else [],
                accepted_result_types,
            )
        except Exception as exc:  # A provider outage must not blank every service.
            logger.warning("%s catalogue search failed: %s", service, exc)
            return service, [], accepted_result_types

    if not jobs:
        return []
    worker_count = min(4, len(jobs))
    with ThreadPoolExecutor(max_workers=worker_count, thread_name_prefix="ots-search") as executor:
        provider_results = list(executor.map(run_provider, jobs))

    # Keep each provider's own relevance ordering, but interleave provider
    # batches below.  Appending an entire provider at once made a healthy
    # multi-service search look broken: SoundCloud could occupy the first 40
    # cards while equally valid Spotify results were hidden several screens
    # below it.
    provider_batches: list[list[dict[str, Any]]] = []
    seen: set[tuple[str, str, str]] = set()
    for service, items, accepted_result_types in provider_results:
        batch: list[dict[str, Any]] = []
        for item in items:
            item_type = str(item.get("item_type") or "track")
            if item_type not in accepted_result_types:
                continue
            item_id = str(item.get("item_id") or item.get("id") or "").strip()
            item_url = str(item.get("item_url") or item.get("url") or "").strip()
            if not item_id or not item_url:
                continue
            identity = (service, item_type, item_id)
            if identity in seen:
                continue
            seen.add(identity)
            # Spotify puts the explicit label in front of the title. Report it
            # as a flag and strip it, so the list can show its own "E" badge
            # whatever label is configured.
            item_name = str(item.get("item_name") or item.get("name") or "Untitled").strip()
            explicit = bool(item.get("item_explicit") or item.get("explicit"))
            label = str(config.get("explicit_label") or "").strip()
            if label and item_name.startswith(label):
                explicit = True
                item_name = item_name[len(label):].strip() or item_name
            batch.append(
                {
                    "id": f"{service}:{item_type}:{item_id}",
                    "item_id": item_id,
                    "item_service": str(item.get("item_service") or service),
                    "item_type": item_type,
                    "name": item_name,
                    "explicit": explicit,
                    "artist": str(item.get("item_by") or item.get("artist") or ""),
                    "album": str(item.get("item_album") or item.get("album") or ""),
                    "thumbnail": str(item.get("item_thumbnail_url") or item.get("thumbnail") or ""),
                    "url": item_url,
                    "item_url": item_url,
                    "duration_seconds": _positive_int(item.get("item_duration")),
                    "preview_url": str(item.get("item_preview_url") or ""),
                    "unavailable_reason": str(item.get("item_unavailable_reason") or ""),
                    "isrc": str(item.get("item_isrc") or ""),
                    "item_count": _positive_int(item.get("item_count")),
                }
            )

        if batch:
            provider_batches.append(batch)

    results: list[dict[str, Any]] = []
    longest_batch = max((len(batch) for batch in provider_batches), default=0)
    for item_index in range(longest_batch):
        for batch in provider_batches:
            if item_index < len(batch):
                results.append(batch[item_index])
    return results


def relogin():
    """
    Reloads the account pool to refresh accounts.
    """

    global fillaccountpool
    previous_worker = fillaccountpool
    if previous_worker is not None and previous_worker.is_running:
        previous_worker.stop()
    fillaccountpool = FillAccountPool()
    account_pool.clear()
    fillaccountpool.start()


# Set by the first request from a browser. After an update the launcher only
# opens a new browser tab when the old tab did not reconnect by itself.
client_seen = threading.Event()


def _notify_when_connected(title: str, message: str) -> None:
    """Startup messages would get lost while no browser is connected yet, so
    send them once the page has opened its event connection (max. 5 min)."""

    def run() -> None:
        from . import runtimedata

        for _ in range(600):
            with runtimedata.websocket_queue_lock:
                connected = bool(runtimedata._websocket_subscribers)
            if connected:
                time.sleep(1.0)
                break
            time.sleep(0.5)
        notification_hook(title, message)

    threading.Thread(target=run, daemon=True, name="ots-startup-notice").start()


def _report_finished_update() -> None:
    """Tell the user how the update/restore before this start went."""
    try:
        marker = local_update.consume_restart_marker()
        if not marker:
            return
        local_update.cleanup_after_start()
        running = local_update.current_version()
        restore = marker.get("source") == "backup"
        if running == local_update.clean_version(marker.get("to")):
            _notify_when_connected(
                "Previous version restored" if restore else "Update installed",
                f"OnTheSpot {running} is running"
                + (f" – {marker.get('from')} was kept as backup." if marker.get("from") else "."),
            )
        else:
            _notify_when_connected(
                "Restore failed" if restore else "Update failed",
                f"OnTheSpot is still at {running}. Details: update.log in the config folder.",
            )
    except Exception:
        logger.exception("Reporting the update result failed")


# ---------------------------------------------------------------------------
# FASTAPI INIT
# ---------------------------------------------------------------------------
# START ONTHESPOT WORKERS HERE
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Context manager for FastAPI application lifecycle events.

    :param app: The FastAPI application instance.
    """
    logger.info("OnTheSpot Version: %s", config.get("version"))
    _report_finished_update()
    own_update.check_on_start()
    try:
        _runtime = local_update.runtime_info()
        if _runtime.get("translocated"):
            logger.warning(
                "macOS runs OnTheSpot from a read-only copy (%s). Updates are not possible until "
                "OnTheSpot.app is in Applications and '%s' was run once in Terminal.",
                _runtime.get("app_path"),
                local_update.TRANSLOCATION_COMMAND,
            )
    except Exception:
        pass
    adopted = adopt_loggers("Librespot:") + adopt_loggers("librespot.")
    logger.debug("Routing %d librespot loggers into the app log", len(adopted))
    # Bring back the queue from the last session before any worker runs.
    try:
        restored = queue_store.restore()
        if restored["waiting"] or restored["parsing"]:
            _notify_when_connected(
                "Download queue restored",
                f"{restored['waiting']} track(s) still to download"
                + (" – press Resume to continue." if restored["paused"] else " – continuing now."),
            )
    except Exception:
        logger.exception("Restoring the download queue failed")
    queue_saver.start()
    parsing_worker.start()
    for worker in download_workers:
        worker.start()
    logger.info("Started %s download worker(s)", len(download_workers))
    if config.get("enable_retry_worker"):
        retryworker.start()

    fillaccountpool.start()

    logger.info("Initializing...")

    yield

    queue_saver.stop()
    parsing_worker.stop()
    for worker in download_workers:
        worker.is_running = False
    for worker in download_workers:
        worker.thread.join(timeout=5)

    fillaccountpool.stop()
    # stop_spotify_connect_service()

    # Stopped with Ctrl+C in the console/Terminal: close the app window too.
    if not _shutdown_started.is_set():
        await run_in_threadpool(_close_app_window)

    logger.info("Application shutdown")


app = FastAPI(
    title="OnTheSpot API",
    version=str(config.get("version") or "2.0.0"),
    lifespan=lifespan,
)

# Production requests are same-origin because FastAPI serves the UI. Vite's
# local development origins remain enabled, and operators can add explicit
# cross-origin frontends with a comma-separated ONTHESPOT_CORS_ORIGINS value.
cors_origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
cors_origins.extend(
    origin.strip() for origin in os.environ.get("ONTHESPOT_CORS_ORIGINS", "").split(",") if origin.strip()
)
cors_origins = list(dict.fromkeys(cors_origins))

# Register correct MIME types for frontend files
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/wasm", ".wasm")

# ---------------------------------------------------------------------------
# Only OnTheSpot's own page may control OnTheSpot.
#
# The server has no login, so two browser tricks have to be stopped here:
# - other websites sending requests to 127.0.0.1 (CSRF): every request a
#   browser marks as coming from another site is refused, except opening the
#   start page itself;
# - "DNS rebinding", where a foreign host name is pointed at 127.0.0.1: on a
#   loopback connection only loopback host names are accepted.
# Local tools (curl, scripts) send neither marker and are not affected. A
# server reached over the network (e.g. Docker) keeps working; extra host
# names can be allowed with ONTHESPOT_ALLOWED_HOSTS (comma-separated, "*" = all).

_LOOPBACK_NAMES = {"127.0.0.1", "localhost", "::1"}
_ALLOWED_HOSTS = {
    name.strip().lower().strip("[]")
    for name in os.environ.get("ONTHESPOT_ALLOWED_HOSTS", "").split(",")
    if name.strip()
}
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _host_name(value: str) -> str:
    value = (value or "").strip().lower()
    if value.startswith("["):  # [::1]:6767
        return value[1:].split("]", 1)[0]
    return value.rsplit(":", 1)[0] if value.count(":") == 1 else value


def _is_loopback(address: str) -> bool:
    return address in _LOOPBACK_NAMES or address.startswith("127.") or address == "::ffff:127.0.0.1"


def _request_refusal(request: Request) -> str:
    """Return why a request must be refused, or "" when it is fine."""
    headers = request.headers
    host_header = headers.get("host", "")
    host = _host_name(host_header)
    server = request.scope.get("server") or ("", 0)
    if (
        "*" not in _ALLOWED_HOSTS
        and _is_loopback(str(server[0] or ""))
        and host
        and not _is_loopback(host)
        and host not in _ALLOWED_HOSTS
    ):
        return f"unknown host name {host!r}"

    origin = headers.get("origin")
    if origin is not None:
        origin = origin.strip().lower().rstrip("/")
        same_origin = origin.split("://", 1)[-1] == host_header.strip().lower()
        if same_origin or origin in cors_origins:
            return ""
        if request.method not in _SAFE_METHODS or origin == "null":
            return f"request from another website ({origin})"

    site = headers.get("sec-fetch-site", "").lower()
    if site in ("cross-site", "same-site"):
        opens_start_page = (
            request.method in ("GET", "HEAD")
            and headers.get("sec-fetch-mode", "").lower() == "navigate"
            and request.url.path in ("/", "/index.html")
        )
        if not opens_start_page:
            return "request from another website"
    return ""


_REVALIDATE_SUFFIXES = (".html", ".png", ".ico", ".svg", ".webmanifest")


@app.middleware("http")
async def _note_client(request: Request, call_next):
    client_seen.set()
    response = await call_next(request)
    # The page itself must always be fetched fresh: after an update an old
    # cached index.html would load the previous version's scripts (until F5).
    # The same goes for logos, icons and the manifest, which keep their names
    # across versions (2.5.0: the app window kept showing the previous logo).
    # The script files under /assets carry a hash in their name and can stay cached.
    path = request.url.path
    if request.method == "GET" and (
        path == "/" or (not path.startswith("/assets/") and path.endswith(_REVALIDATE_SUFFIXES))
    ):
        response.headers["Cache-Control"] = "no-cache"
    return response


# Registered after _note_client so it runs first: refused requests do not count
# as "the page is open".
@app.middleware("http")
async def _only_own_page(request: Request, call_next):
    reason = _request_refusal(request)
    if reason:
        logger.warning("Refused %s %s: %s", request.method, request.url.path, reason)
        return JSONResponse(status_code=403, content={"detail": "Refused: only OnTheSpot's own page may use this server."})
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


##PROFILES ENDPOINTS
@app.get("/profiles")
async def get_download_profiles():
    return {
        "active": config.get("active_download_profile", ""),
        "profiles": config.get("download_profiles", []) or [],
    }


@app.post("/profiles")
async def save_download_profile(profile: DownloadProfile):
    profiles = list(config.get("download_profiles", []) or [])
    clean_id = re.sub(r"[^a-z0-9_-]+", "-", profile.id.lower()).strip("-")
    if not clean_id:
        clean_id = f"profile-{uuid.uuid4().hex[:8]}"
    value = profile.model_dump()
    value["id"] = clean_id
    value["format"] = profile.format.lstrip(".").lower()
    if value["format"] not in {"mp3", "flac", "m4a", "opus", "ogg", "wav"}:
        return {"success": False, "error": "Unsupported audio format"}
    value["bitrate"] = int(profile.bitrate or 320)
    value["download_path"] = os.path.abspath(profile.download_path) if profile.download_path else ""
    profiles = [entry for entry in profiles if entry.get("id") != clean_id]
    profiles.append(value)
    config.set("download_profiles", profiles)
    if not config.get("active_download_profile"):
        config.set("active_download_profile", clean_id)
    config.save()
    return value


@app.post("/profiles/active")
async def set_active_download_profile(profile: ActiveProfile):
    profiles = config.get("download_profiles", []) or []
    if not any(entry.get("id") == profile.profile_id for entry in profiles):
        return {"success": False, "error": "Unknown profile"}
    config.set("active_download_profile", profile.profile_id)
    config.save()
    return {"success": True, "active": profile.profile_id}


@app.delete("/profiles/{profile_id}")
async def delete_download_profile(profile_id: str):
    profiles = [entry for entry in (config.get("download_profiles", []) or []) if entry.get("id") != profile_id]
    if not profiles:
        return {"success": False, "error": "At least one profile is required"}
    config.set("download_profiles", profiles)
    if config.get("active_download_profile") == profile_id:
        config.set("active_download_profile", profiles[0].get("id"))
    config.save()
    return {"success": True}


##SEARCH ENDPOINT
@app.post("/query/url")
async def query_url(q: str | None = None, filters: dict | None = None):
    """
    Endpoint to perform a URL-based search.

    :param q: The search url.
    :param filters: Optional dictionary of filters for the search !! Not Implemented Yet.
    :return: True or False depending on the result of the search function.
    :raises HTTPException: 400 with the reason when the URL is recognised but
        not supported (Spotify Liked Songs, Your Episodes).
    """
    result = None
    if q:
        try:
            result = search(q)
        except UnsupportedItemError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return result


class CatalogSearchRequest(BaseModel):
    """Body for ``POST /search``."""

    q: str = ""
    filters: dict[str, bool] | None = None
    services: list[str] | None = None


@app.post("/search")
async def search_catalog(payload: CatalogSearchRequest):
    """Search all configured worker catalogues without enqueueing anything.

    ``filters`` maps the category keys (tracks, albums, playlists, artists,
    podcasts, movies) to booleans; omitted keys default to enabled.
    ``services`` restricts the search to the given connected services.
    """
    return await run_in_threadpool(
        search_service_catalogs, payload.q, payload.filters, payload.services or None
    )


@app.get("/catalog/spotify")
async def search_spotify_catalog(q: str, types: str = "track"):
    """Search the Spotify public catalogue for the browse view."""
    raise NotImplementedError
    content_types = [
        value for value in types.split(",") if value in {"track", "album", "artist", "playlist", "show", "episode"}
    ]
    if not content_types:
        content_types = ["track"]

    token = None
    try:
        if account_pool:
            token = get_account_token("spotify")
    except (IndexError, KeyError, TypeError):
        token = None

    # Client-credentials catalog searches do not need the paired user session,
    # but a paired session remains the fallback when no override is configured.
    if token is False and not config.get("spotify_webapi_override_client_id"):
        return []

    raw_results = spotify_get_search_results(
        token,
        q.strip(),
        content_types,
        search_prefix="",
    )
    return [
        {
            "id": item.get("item_id", ""),
            "item_id": item.get("item_id", ""),
            "item_service": item.get("item_service", "spotify"),
            "item_type": item.get("item_type", "track"),
            "name": item.get("item_name", ""),
            "artist": item.get("item_by", ""),
            "thumbnail": item.get("item_thumbnail_url", ""),
            "url": item.get("item_url", ""),
            "item_url": item.get("item_url", ""),
        }
        for item in raw_results
        if item.get("item_id") and item.get("item_url")
    ]


@app.post("/spotify/mirror")
async def mirror_spotify(state: bool = False):
    """Enable or disable automatic downloads of the currently playing Spotify track."""
    raise NotImplementedError
    config.set("mirror_spotify_playback", state)
    config.save()
    worker_action = spotifymirrorworker.start if state else spotifymirrorworker.stop
    await asyncio.to_thread(worker_action)
    return {"enabled": state}


## QUEUES ENDPOINTS
def _public_queue_item(item: dict[str, Any]) -> dict[str, Any]:
    """Return stable, serializable queue fields without worker internals."""
    fields = (
        "local_id",
        "item_service",
        "service",
        "item_type",
        "item_name",
        "name",
        "item_by",
        "artist",
        "item_status",
        "progress",
        "item_progress",
        "queue_position",
        "priority",
        "playlist_name",
    )
    snapshot = {key: item.get(key) for key in fields if key in item}
    if "item_status" in snapshot:
        status = snapshot["item_status"]
        snapshot["item_status"] = str(getattr(status, "value", status))
    return snapshot


@app.get("/queue/downloads")
async def query_download_queue():
    """
    Endpoint to get the current download queue.

    :return: Sorted dictionary of items in the download queue.
    """

    def sort_key(entry):
        local_id, item = entry
        position = item.get("queue_position", 10**9)
        priority = item.get("priority", 0)
        try:
            numeric_id = int(local_id)
        except (TypeError, ValueError):
            numeric_id = 10**9
        return (position, -priority, numeric_id)

    with download_queue_lock:
        return download_queue.items()


@app.get("/queue/downloads/state")
async def query_download_state():
    with download_queue_lock:
        active = [
            item for item in download_queue.values() if item.item_status in (ItemStatus.DOWNLOADING, ItemStatus.PAUSED)
        ]
        return {
            "paused": download_paused.is_set(),
            "active": len(active),
            "speed": "nd",
            "eta_seconds": "nd",
        }


@app.post("/queue/downloads/pause")
async def pause_downloads(paused: bool = True):
    """Pause (finish running tracks, start nothing new) or resume the queue."""
    if paused:
        download_paused.set()
    else:
        download_paused.clear()
    notification_hook("Downloads paused" if paused else "Downloads resumed")
    return {"paused": download_paused.is_set()}


@app.post("/queue/downloads/stop")
async def stop_downloads():
    """Stop now: interrupt running downloads, put them back as Waiting at the
    front of the queue and pause. Resume restarts them from the beginning."""
    download_paused.set()
    stopped = 0
    with download_queue_lock:
        for item in download_queue.values():
            if item.item_status not in (
                ItemStatus.WAITING,
                ItemStatus.DOWNLOADED,
                ItemStatus.ALREADY_EXISTS,
                ItemStatus.FAILED,
                ItemStatus.CANCELLED,
                ItemStatus.UNAVAILABLE,
                ItemStatus.DELETED,
            ):
                stop_requeue_ids.add(item.local_id)
                item.item_status = ItemStatus.CANCELLED  # makes the worker abort
                stopped += 1
    notification_hook(
        "Downloads stopped",
        f"{stopped} running download(s) were put back in the queue. Press Resume to continue.",
    )
    return {"paused": True, "stopped": stopped}


@app.post("/system/open-download-folder")
async def open_download_folder(kind: str = "audio"):
    """Open the configured music (or video) download folder in Explorer/Finder."""
    key = "video_download_path" if kind == "video" else "audio_download_path"
    folder = config.get(key)
    if not folder:
        raise HTTPException(status_code=404, detail="No download folder configured")
    os.makedirs(folder, exist_ok=True)
    try:
        await run_in_threadpool(open_item, folder)
    except OSError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return {"success": True, "path": folder}


@app.post("/queue/downloads/reveal")
async def reveal_downloaded_file(lid: int):
    """Show a finished queue item's file in Explorer/Finder."""
    with download_queue_lock:
        item = download_queue.get(lid)
    path = getattr(item, "file_path", "") if item is not None else ""
    if not path or not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File not found")
    try:
        await run_in_threadpool(reveal_in_file_manager, path)
    except OSError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return {"success": True, "path": path}


@app.post("/queue/downloads/batch")
async def batch_download_queue_action(batch: QueueBatch):
    """Apply one control to several queue items at once."""
    action = batch.action.strip().lower()
    allowed = {"retry", "cancel", "delete", "profile"}
    if action not in allowed:
        raise HTTPException(status_code=400, detail="Unsupported queue batch action")
    if action == "profile" and not batch.profile_id:
        raise HTTPException(status_code=400, detail="A profile is required")
    if action == "profile" and not any(
        entry.get("id") == batch.profile_id for entry in (config.get("download_profiles", []) or [])
    ):
        raise HTTPException(status_code=400, detail="Unknown download profile")

    selected: list[QueueItem] = []
    retry_items: list[QueueItem] = []
    changed = 0
    with download_queue_lock:
        temp_queue = download_queue.copy()
        try:
            for item in temp_queue.values():
                if item.local_id in batch.local_ids:
                    local_id = item.local_id
                    if item is None:
                        continue
                    selected.append(item)
                    if action == "cancel":
                        item.item_status = ItemStatus.CANCELLED
                        item.error = "Cancelled by the user."
                    elif action == "delete":
                        if item.item_status == ItemStatus.DOWNLOADING:
                            item.item_status = ItemStatus.CANCELLED
                            item.error = "Deleted by the user."
                        else:
                            item.item_status = ItemStatus.DELETED
                            pending.discard(local_id)
                            download_queue.pop(local_id, None)
                    elif action == "retry":
                        retry_items.append(item)
                    elif action == "profile":
                        profile = next(
                            entry
                            for entry in (config.get("download_profiles", []) or [])
                            if entry.get("id") == batch.profile_id
                        )
                        item.download_profile.id = profile.get("id")
                        item.download_profile.name = profile.get("name", profile.get("id", "Default"))
                    changed += 1

            for item in retry_items:
                retry_item = item
                retry_item.item_status = ItemStatus.WAITING
                retry_item.error = ""
                retry_item.retry_count = 0
                download_queue.pop(retry_item.local_id, None)
                pending.put_nowait(retry_item)
        except Exception:
            logger.exception("Exception durint batch action:")
    for item in selected:
        if action in {"pause", "resume", "cancel"}:
            progress_hook(item, item.progress, item.item_status)

    if action == "resume" and selected:
        notification_hook("Downloads resumed", f"Resumed {len(selected)} selected item(s).")
    return {"success": True, "changed": changed, "action": action}


@app.post("/queue/downloads/verify")
async def verify_download_queue(request: QueueVerify):
    """Check completed queue files and optionally put corrupt ones back in the queue."""
    with download_queue_lock:
        candidates = [
            item
            for item in download_queue.values()
            if item.item_status in (ItemStatus.DOWNLOADED, ItemStatus.ALREADY_EXISTS)
            and (not request.local_ids or item.local_id in request.local_ids)
        ]

    corrupt: list[QueueItem] = []
    for item in candidates:
        path = item.file_path or ""
        try:
            result = verify_file(path)
        except ValueError as exc:
            result = {"path": path, "valid": False, "reason": str(exc), "size": 0}
        if not result.get("valid"):
            item.item_status = ItemStatus.FAILED
            item.progress = 0
            item.error = f"Verification failed: {result.get('reason', 'invalid file')}"
            corrupt.append(item)

    if request.retry:
        for item in corrupt:
            retry_item = item
            retry_item.item_status = ItemStatus.WAITING
            retry_item.error = ""
            retry_item.retry_count = 0
            download_queue.pop(retry_item.local_id, None)
            pending.put_nowait(retry_item)
    return {
        "checked": len(candidates),
        "healthy": len(candidates) - len(corrupt),
        "corrupt": len(corrupt),
        "retried": len(corrupt) if request.retry else 0,
        "items": [{"local_id": item.local_id, "error": item.error} for item in corrupt],
    }


@app.get("/queue/downloads/clear")
async def remove_queue_items(status: str = "Completed"):
    """
    Endpoint to clear items from the download queue based on their status.

    :param status: Status of items to be removed. Defaults to "Completed".
    """
    with download_queue_lock:
        if status.lower() == "all":
            removed_count = len(download_queue)
            for item in download_queue.values():
                if item.item_status == ItemStatus.WAITING:
                    item.item_status = ItemStatus.DELETED
                    pending.discard(item.local_id)
            download_queue.clear()
            return removed_count

        normalized_status = status.lower()
        completed_status = normalized_status in {"completed", "downloaded"}
        failed_status = normalized_status in {"failed", "errors", "error"}
        failure_values = {
            ItemStatus.FAILED,
            ItemStatus.CANCELLED,
            ItemStatus.UNAVAILABLE,
        }
        keys_to_remove = [
            key
            for key, item in download_queue.items()
            if item.item_status == status
            or (completed_status and item.item_status == ItemStatus.ALREADY_EXISTS)
            or (failed_status and item.item_status in failure_values)
        ]
        for key in keys_to_remove:
            download_queue.pop(key, None)
        return len(keys_to_remove)


@app.post("/queue/pending/action")
async def pending_action(lid: str, action: str):
    """
    Endpoint to perform actions on a specific item in the pending queue.

    :param lid: Local ID of the item.
    :param action: Action to perform (e.g., retry, cancel, delete).
    :return: Boolean indicating success or failure of the action.
    """

    for item in pending.get_items():
        if isinstance(item, QueueItem) and item.local_id == int(lid):
            match action:
                case "cancel":
                    pending.remove(item)
                    return True
                case _:
                    return False


@app.post("/queue/downloads/action")
async def queue_action(lid: str, action: str):
    """
    Endpoint to perform actions on a specific item in the download queue.

    :param lid: Local ID of the item.
    :param action: Action to perform (e.g., retry, cancel, delete).
    :return: Boolean indicating success or failure of the action.
    """

    retry_item = None
    changed_item = None
    notification = None
    result_status = None
    with download_queue_lock:
        for key, item in download_queue.items():
            if item.local_id == int(lid):
                match action:
                    case "retry":
                        # need to retry later to free the lock
                        retry_item = item
                    case "cancel":
                        item.item_status = ItemStatus.CANCELLED
                        item.error = "Cancelled by the user."
                        changed_item = item
                        notification = (
                            "Download cancelled",
                            item.item_id,
                        )
                        result_status = ItemStatus.CANCELLED
                    case "delete":
                        if item.item_status == ItemStatus.DOWNLOADING:
                            item.item_status = ItemStatus.CANCELLED
                            item.error = "Deleted by the user."
                            changed_item = item
                            notification = (
                                "Download removed",
                                item.item_id,
                            )
                            result_status = ItemStatus.CANCELLED
                        else:
                            item.item_status = ItemStatus.DELETED
                            pending.discard(item.local_id)
                            download_queue.pop(key)
                            result_status = ItemStatus.DELETED
                    case _:
                        return {"success": False, "error": "Unknown queue action."}
                break
    if changed_item is not None:
        raw_progress = changed_item.progress
        try:
            current_progress = int(float(raw_progress or 0))
        except (TypeError, ValueError):
            current_progress = 0
        # Publish the terminal state immediately. The worker will observe the
        # same state and stop at its next cancellation checkpoint.
        progress_hook(changed_item, current_progress, ItemStatus.CANCELLED)
        if notification is not None:
            notification_hook(*notification)
        return {"success": True, "action": action, "status": result_status}
    if retry_item is not None:
        retry_item.item_status = ItemStatus.WAITING
        retry_item.error = ""
        retry_item.retry_count = 0
        download_queue.pop(retry_item.local_id, None)
        pending.put_nowait(retry_item)
        return {"success": True, "action": action, "status": ItemStatus.WAITING}
    if result_status == ItemStatus.DELETED:
        return {"success": True, "action": action, "status": result_status}
    return {"success": False, "error": "Queue item not found."}


@app.get("/queue/downloads/retryfailed")
async def retry_failed_items():
    """
    Endpoint to retry all failed or cancelled items in the download queue.
    """
    retryable_statuses = {
        ItemStatus.CANCELLED,
        ItemStatus.FAILED,
    }
    with download_queue_lock:
        found_items = [item for item in download_queue.values() if item.item_status in retryable_statuses]
        for item in found_items:
            item.item_status = ItemStatus.WAITING
            item.error = ""
            item.retry_count = item.retry_count + 1
            download_queue.pop(item.local_id, None)

    for item in found_items:
        pending.put_nowait(item)
    return {"success": True, "count": len(found_items)}


@app.get("/queue/downloads/download")
async def download_file(lid):
    """
    Endpoint to download a file by its local ID.

    :param lid: Local ID of the item to download.
    :return: File response containing the downloaded file.
    """
    file_path = None
    with download_queue_lock:
        for item in download_queue.values():
            if item.local_id == int(lid) and item.file_path != "":
                file_path = item.file_path
    if not file_path or not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="Downloaded file not found")
    file_name = os.path.basename(file_path)
    media_type = mimetypes.guess_type(file_path)[0] or "application/octet-stream"
    return FileResponse(file_path, media_type=media_type, filename=file_name)


@app.get("/queue/pending")
async def query_pending_queue():
    """
    Endpoint to get the current pending queue.

    :return: Public snapshot of items waiting to enter the download queue.
    """
    items = [item for item in pending.get_items()]
    return {"items": items, "count": len(items)}


@app.get("/queue/parsing")
async def query_parsing_queue():
    """
    Endpoint to get the current parsing queue.

    :return: Public snapshot of items currently being parsed.
    """

    items = [_public_queue_item(item) for item in parsing.get_items()]
    return {"items": items, "count": len(items)}


## CONFIG ENDPOINTS
@app.get("/config/get")
async def get_config():
    """
    Endpoint to get the current configuration.

    :return: Current configuration settings.
    """
    return config.as_dict()


@app.patch("/config/set", status_code=status.HTTP_200_OK)
async def update_partial_config(patch_data: dict):
    model_fields = AppSettings.model_fields
    result = None

    for key, value in patch_data.items():
        # 1. Verify the key exists in AppSettings
        if key not in model_fields:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Field '{key}' is not a valid setting.",
            )

        # 2. Get the field's declared type and validate the value against it
        field_info = model_fields[key]
        adapter = TypeAdapter(field_info.annotation)

        try:
            # Validates type, handles lists/dicts/optionals, and coerces if needed
            validated_value = adapter.validate_python(value)
        except ValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Invalid value for field '{key}': {exc.errors()}",
            )

        # 3. Store the validated value
        result = config.set(key, validated_value)

    return result


@app.post("/config/save")
async def save_config():
    """
    Endpoint to save the current configuration.

    :return: Result of saving the configuration.
    """
    return config.save()


@app.get("/exports/location")
async def get_export_location():
    return {"directory": default_export_directory()}


@app.post("/exports/location")
async def update_export_location(payload: dict[str, Any]):
    try:
        return {"directory": set_default_export_directory(str(payload.get("directory") or ""))}
    except OSError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/config/reset")
async def reset_config():
    """
    Endpoint to reset the configuration to default settings.

    :return: Result of resetting the configuration.
    """
    config.reset()
    return config.as_dict()


def _exportable_config() -> dict[str, Any]:
    """Settings for export files: no login data, client secrets masked."""
    return backup_transfer.exportable_settings()


@app.get("/config/export")
async def export_config():
    return JSONResponse(content=_exportable_config())


@app.post("/config/export-file")
async def export_config_file(payload: dict[str, Any]):
    raise NotImplementedError
    try:
        path = write_export_file(
            "onthespot-config",
            "json",
            json.dumps(_exportable_config(), indent=2, ensure_ascii=False),
            str(payload.get("directory") or ""),
        )
        return {"success": True, "path": path}
    except OSError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/config/import")
async def import_config(payload: dict):
    """Take over a settings file (login data in it is not touched here)."""
    return await _run_import(payload, skip_login_data=True)

def _safe_queue_snapshot() -> list[dict]:
    with download_queue_lock:
        snapshot = []
        for item in download_queue.values():
            safe = item.model_dump(mode="json")
            snapshot.append(safe)
        return snapshot


@app.get("/backup/export")
async def export_backup():
    return JSONResponse(
        content={
            "version": 1,
            "created_at": int(time.time()),
            "settings": _exportable_config(),
            "download_profiles": config.get("download_profiles", []) or [],
            "queue": _safe_queue_snapshot(),
            "queue_history": export_history(),
        }
    )


@app.post("/backup/export-file")
async def export_backup_file(payload: dict[str, Any]):
    raise NotImplementedError
    backup = payload.get("backup") if isinstance(payload.get("backup"), dict) else payload
    try:
        path = write_export_file(
            "onthespot-backup",
            "json",
            json.dumps(backup, indent=2, ensure_ascii=False),
            str(payload.get("directory") or ""),
        )
        return {"success": True, "path": path}
    except OSError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/backup/import")
async def import_backup(payload: dict):
    """Take over a backup file (login data in it is not touched here)."""
    return await _run_import(payload, skip_login_data=True)


class TransferExport(BaseModel):
    kind: str = "settings"  # "settings" or "backup"
    include_login_data: bool = False
    password: str = ""


class TransferImport(BaseModel):
    document: dict[str, Any]
    password: str = ""
    skip_login_data: bool = False


def _transfer_error(exc: "backup_transfer.TransferError") -> HTTPException:
    return HTTPException(status_code=400, detail={"message": str(exc), "code": exc.code})


@app.post("/transfer/export")
async def transfer_export(request: TransferExport):
    """File content for Diagnostics → Backup & Restore → Export settings/backup."""
    try:
        return await run_in_threadpool(
            backup_transfer.build_document,
            request.kind,
            include_login_data=request.include_login_data,
            password=request.password,
            history=export_history,
            queue=_safe_queue_snapshot,
        )
    except backup_transfer.TransferError as exc:
        raise _transfer_error(exc) from exc


async def _run_import(document: Any, *, password: str = "", skip_login_data: bool = False) -> dict[str, Any]:
    try:
        report = await run_in_threadpool(
            backup_transfer.import_document,
            document,
            password=password,
            skip_login_data=skip_login_data,
            import_history=import_history,
        )
    except backup_transfer.TransferError as exc:
        raise _transfer_error(exc) from exc
    if report.get("relogin"):
        await run_in_threadpool(relogin)
    return report


@app.post("/transfer/import")
async def transfer_import(request: TransferImport):
    """Diagnostics → Backup & Restore → Import settings/backup."""
    return await _run_import(request.document, password=request.password, skip_login_data=request.skip_login_data)

@app.get("/config/version")
async def check_version():
    # Keep this legacy boolean endpoint for the existing diagnostics view.
    status = await run_in_threadpool(check_for_updates)
    try:
        status = not bool(status.get("update_available", False))
        return status
    except Exception:
        return status


@app.get("/updates/check")
async def updates_check(force: bool = False):
    """Release information of the original project (shown for information)."""
    status = await run_in_threadpool(check_for_updates)
    if status is None:
        return {
            "repository": "ots-downloader/onthespot",
            "latest_version": "",
            "update_available": False,
            "release_url": "https://github.com/ots-downloader/onthespot/releases",
            "checked_at": time.time(),
            "error": "Could not reach GitHub. Check the internet connection and try again.",
        }
    return status


# Own update channel (OnTheSpot-B0NK3RS-Build releases on GitHub)
class OwnUpdateInstall(BaseModel):
    mode: str = "now"  # "now" or "after" (finish running downloads first)


@app.get("/updates/own/status")
async def own_update_status():
    """Last check result (cached) and the state of a running download."""
    return {
        "check": await run_in_threadpool(own_update.check, False),
        "download": own_update.state_snapshot(),
        "active_downloads": _active_download_count(),
    }


@app.post("/updates/own/check")
async def own_update_check():
    return await run_in_threadpool(own_update.check, True)


@app.post("/updates/own/install")
async def own_update_install(payload: OwnUpdateInstall):
    if payload.mode not in ("now", "after"):
        raise HTTPException(status_code=400, detail="mode must be 'now' or 'after'")
    if _shutdown_started.is_set():
        raise HTTPException(status_code=409, detail="OnTheSpot is already shutting down.")
    try:
        return await run_in_threadpool(own_update.start_install, _update_on_ready(payload.mode))
    except own_update.OwnUpdateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/updates/own/cancel")
async def own_update_cancel():
    own_update.cancel()
    return own_update.state_snapshot()


class OpenUrlRequest(BaseModel):
    url: str


@app.post("/system/open-url")
async def open_url(request: OpenUrlRequest):
    """Open a GitHub release page in the default browser (Download buttons)."""
    url = request.url.strip()
    if not re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(/releases(/[A-Za-z0-9_.\-/]*)?)?", url):
        raise HTTPException(status_code=400, detail="Only GitHub release pages can be opened.")
    import webbrowser

    opened = await run_in_threadpool(webbrowser.open, url)
    return {"success": bool(opened)}


# ACCOUNTS ENDPOINTS
@app.get("/accounts/youtube-auth/status")
async def get_youtube_auth_status():
    """Report whether the selected YouTube session source is usable."""
    return await run_in_threadpool(youtube_auth_status)


@app.post("/accounts/youtube-auth/upload")
async def upload_youtube_auth(cookies: UploadFile):
    """Store an uploaded Netscape cookies.txt file in private app data."""
    contents = await cookies.read((5 * 1024 * 1024) + 1)
    try:
        destination = await run_in_threadpool(store_youtube_cookie_file, contents)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Could not store the cookies file: {exc}") from exc

    config.set("youtube_auth_mode", "cookie_file")
    config.set("youtube_cookies_browser", "")
    config.set("youtube_cookies_file", str(destination))
    config.save()
    notification_hook(
        "YouTube cookies saved",
        "The uploaded YouTube cookies file is available to downloads.",
    )
    return await run_in_threadpool(youtube_auth_status)


@app.post("/accounts/youtube-auth")
async def configure_youtube_auth(authentication: YouTubeAuthentication):
    """Save explicit local-only yt-dlp authentication settings for YouTube."""
    allowed_browsers = {
        "chrome",
        "chromium",
        "edge",
        "firefox",
        "brave",
        "opera",
        "vivaldi",
    }
    mode = authentication.mode.strip().lower()
    if mode not in {"none", "browser", "cookie_file"}:
        raise HTTPException(status_code=400, detail="Unsupported YouTube authentication mode")

    browser = (authentication.browser or "").strip().lower()
    cookie_file = (authentication.cookie_file or "").strip()
    if mode == "browser" and browser not in allowed_browsers:
        raise HTTPException(status_code=400, detail="Choose a supported browser profile")
    if mode == "browser":
        try:
            await run_in_threadpool(validate_youtube_browser, browser)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    if mode == "cookie_file":
        path = Path(cookie_file).expanduser()
        try:
            await run_in_threadpool(validate_youtube_cookie_file, path)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        cookie_file = str(path)
    if mode == "none":
        managed_cookie_file = managed_youtube_cookie_path()
        try:
            managed_cookie_file.unlink(missing_ok=True)
        except OSError:
            logger.warning("Could not remove managed YouTube cookies file: %s", managed_cookie_file)

    config.set("youtube_auth_mode", mode)
    config.set("youtube_cookies_browser", browser if mode == "browser" else "")
    config.set("youtube_cookies_file", cookie_file if mode == "cookie_file" else "")
    config.save()
    status = "disabled" if mode == "none" else "configured"
    notification_hook("YouTube authentication updated", f"YouTube session authentication is {status}.")
    return {"success": True, **(await run_in_threadpool(youtube_auth_status))}


@app.post("/accounts/add")
async def add_account(service: str, item: AccountData | None = None):
    """
    Endpoint to add an account for a specific service.

    :param service: The name of the service (e.g., "spotify", "tidal").
    :param item: Optional data required for adding the account.
    :return: Boolean indicating success or failure of account addition.
    """
    found = False
    if item is not None:
        match service:
            case "generic":
                generic_add_account()
                found = True
            case "spotify":
                add_spotify_account()
                # found = True
            case "tidal":
                add_tidal_account()
                # found = True
            case "applemusic":
                apple_music_add_account(item.token)
                found = True
            case "youtube":
                youtube_music_add_account()
                found = True
            case "bandcamp":
                bandcamp_add_account()
                found = True
            case "qobuz":
                qobuz_add_account(item.username, item.token)
                found = True
            case "deezer":
                deezer_add_account(item.token)
                found = True
            case "soundcloud":
                soundcloud_add_account(oauth_token=item.token)
                found = True
            case "crunchyroll":
                crunchyroll_add_account(item.username, item.token)
                found = True
            case _:
                raise NotImplementedError
        if found:
            await run_in_threadpool(relogin)
        notification_hook(title="Logging in...")
        return found


@app.post("/accounts/spotify/companion/pair")
async def create_spotify_companion_pairing():
    """Create a short-lived token for a local Spotify companion."""
    now = time.time()
    token = secrets.token_urlsafe(32)
    with _spotify_companion_pairing_lock:
        _spotify_companion_pairings.clear()
        _spotify_companion_pairings[token] = now + _SPOTIFY_COMPANION_PAIRING_TTL
    return {
        "pairing_token": token,
        "expires_at": int(now + _SPOTIFY_COMPANION_PAIRING_TTL),
        "expires_in": _SPOTIFY_COMPANION_PAIRING_TTL,
        "device_name": "OnTheSpot Companion",
    }


@app.post("/accounts/spotify/companion/complete")
async def complete_spotify_companion_pairing(payload: SpotifyCompanionLogin):
    """Accept one Spotify ZeroConf login from a paired local companion."""
    token = payload.pairing_token.strip()
    with _spotify_companion_pairing_lock:
        expires_at = _spotify_companion_pairings.pop(token, None)
    if not expires_at or expires_at < time.time():
        raise HTTPException(status_code=401, detail="The companion pairing code is invalid or expired")

    if not add_spotify_zeroconf_login(payload.login):
        raise HTTPException(
            status_code=409,
            detail="This Spotify account is already configured or the login payload is invalid",
        )

    await run_in_threadpool(relogin)
    notification_hook(
        "Spotify account connected",
        "The Spotify companion delivered a new account login.",
    )
    return {"success": True}


@app.post("/accounts/remove")
async def remove_account(luuid: str):
    """
    Endpoint to remove an account by its UUID.

    :param luuid: UUID of the account to be removed.
    :return: Boolean indicating success or failure of account removal.
    """
    index = None
    for idx, item in enumerate(account_pool):
        if item["uuid"] == luuid:
            index = idx
    if index is None:
        return None
    del account_pool[index]
    accounts = config.get("accounts").copy()
    del accounts[index]
    config.set("accounts", accounts)
    config.save()
    return True


@app.get("/accounts/get")
async def get_accounts():
    """
    Endpoint to get the list of all accounts.

    :return: List of accounts.
    """
    # librespot sessions and HTTP clients are present in the in-memory account
    # objects but are not JSON serializable (and should never be exposed to the
    # browser). Return only the account identity/status fields the UI needs.
    safe_accounts = []
    for account in account_pool:
        if not isinstance(account, dict):
            continue
        safe_accounts.append(
            {
                "uuid": account.get("uuid", ""),
                "service": account.get("service", ""),
                "active": bool(account.get("active", True)),
                # Never expose token/cookie-like login fields to the browser.
                # A Spotify/Tidal account name is safe to display; service
                # tokens are intentionally omitted.
                "username": account.get("username", "")
                if account.get("service") in {"spotify", "tidal", "qobuz"}
                else "",
                # Non-secret login result so the UI can show what really
                # happened (signed in vs. public, achievable bitrate, errors).
                "status": str(account.get("status") or ""),
                "account_type": str(account.get("account_type") or ""),
                "bitrate": str(account.get("bitrate") or ""),
                "error": str(account.get("error") or ""),
            }
        )
    return safe_accounts


@app.get("/accounts/status")
async def get_account_login_status():
    """Whether saved accounts are still being signed in after start/reconnect.

    The browser opens as soon as the server answers, while the accounts are
    signed in one after another in the background. The UI polls this until
    ``logging_in`` is false so the account list fills in without F5.
    """
    worker = fillaccountpool
    configured = [
        account
        for account in (config.get("accounts", []) or [])
        if isinstance(account, dict) and account.get("active", True)
    ]
    connected = sum(
        1 for account in account_pool if isinstance(account, dict) and account.get("status") != "error"
    )
    return {
        "logging_in": bool(worker is not None and worker.is_running and not worker.first_pass_done.is_set()),
        "retrying": bool(worker is not None and worker.is_running and worker.retrying),
        "configured": len(configured),
        "connected": connected,
    }


@app.get("/accounts/health")
async def get_account_health():
    configured = [
        account
        for account in (config.get("accounts", []) or [])
        if isinstance(account, dict) and account.get("active", True)
    ]
    authenticated_services = {
        account.get("service") for account in account_pool if isinstance(account, dict) and account.get("active", True)
    }
    configured_services = {account.get("service") for account in configured}
    missing_services = sorted(service for service in configured_services if service not in authenticated_services)
    spotify_online = "spotify" in authenticated_services
    return {
        "healthy": bool(configured) and not missing_services,
        "spotify": {
            "configured": "spotify" in configured_services,
            "connected": spotify_online,
            "status": "Connected"
            if spotify_online
            else ("Not configured" if "spotify" not in configured_services else "Needs reconnect"),
            "connect_service": spotify_connect_status(),
        },
        "configured_accounts": len(configured),
        "authenticated_accounts": len(account_pool),
        "missing_services": missing_services,
        "checked_at": time.time(),
    }


@app.post("/accounts/reconnect")
async def reconnect_accounts():
    await run_in_threadpool(relogin)
    notification_hook("Reconnecting accounts", "The account pool is refreshing in the background.")
    return {"success": True}


@app.get("/system/rate-limit")
async def get_system_rate_limit():
    return get_rate_limit_state()


@app.get("/system/diagnostics")
async def get_system_diagnostics():
    with download_queue_lock:
        status_counts: dict[str, int] = {}
        for item in download_queue.values():
            status = str(item.item_status)
            status_counts[status] = status_counts.get(status, 0) + 1
    root = config.get("audio_download_path") or os.getcwd()
    try:
        usage = shutil.disk_usage(root)
        disk = {"total": usage.total, "free": usage.free, "used": usage.used}
    except OSError:
        disk = {"total": 0, "free": 0, "used": 0}
    rate_limit = get_rate_limit_state()
    spotify_rate_limited = bool(rate_limit.get("active")) and "spotify" in str(rate_limit.get("host") or "").casefold()
    spotify_api_status = "Rate limited" if spotify_rate_limited else "ND"
    return {
        "backend": {"status": "online", "version": config.get("version")},
        "workers": {
            "parsing": parsing_worker.thread.is_alive(),
            "downloads": any(worker.thread.is_alive() for worker in download_workers),
            "accounts": bool(account_pool),
            "retry": retryworker.thread.is_alive() if config.get("enable_retry_worker") else False,
        },
        "queue": {
            "pending": pending.qsize(),
            "parsing": parsing.qsize(),
            "downloads": len(download_queue),
            "total": len(download_queue),
            "statuses": status_counts,
            "paused": download_paused.is_set(),
        },
        "ffmpeg": {
            "path": config.get("_ffmpeg_bin_path", ""),
            "available": bool(config.get("_ffmpeg_bin_path")),
        },
        "disk": disk,
        "rate_limit": rate_limit,
        "spotify_api": {
            "configured": False,
            "connected": False,
            "status": spotify_api_status,
            "rate_limited": spotify_rate_limited,
            "seconds_remaining": int(rate_limit.get("seconds_remaining") or 0) if spotify_rate_limited else 0,
            "connect_service": [],
        },
    }


# LOGS ENDPOINTS
@app.get("/logs")
async def get_logs(
    limit: int = 500,
    before: int | None = None,
    after: int | None = None,
    level: str = "",
    q: str = "",
):
    """Page through the complete log file (no fixed 100-line limit any more).

    Without ``before``/``after`` the newest ``limit`` entries are returned.
    ``before`` loads older entries, ``after`` only entries newer than an id
    (live tail). ``level`` and ``q`` filter on the server.
    """
    log_path = config.get("_log_file")
    return await run_in_threadpool(log_index.page, log_path, limit, before, after, level, q)


@app.get("/preview")
async def get_preview(
    service: str,
    id: str = "",
    url: str = "",
    isrc: str = "",
    title: str = "",
    artist: str = "",
    duration: float = 0,
):
    """Find a playable preview for a search result (see preview.py)."""
    try:
        return await run_in_threadpool(preview.resolve, service, id, url, isrc, title, artist, duration)
    except preview.PreviewNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"Preview service not reachable: {exc}") from exc


@app.get("/preview/audio/{key}")
async def get_preview_audio(key: str):
    """30-second MP3 cut for services whose streams browsers cannot play directly."""
    if not preview.has_stream(key):
        raise HTTPException(status_code=404, detail="Preview expired – press play again.")
    return StreamingResponse(iterate_in_threadpool(preview.stream_audio(key)), media_type="audio/mpeg")


@app.post("/logs/clear")
async def clear_logs():
    """Empty the current log file (the UI's "Clear all logs" button)."""
    log_path = config.get("_log_file")
    try:
        await run_in_threadpool(log_index.clear, log_path)
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Could not clear the log: {exc}") from exc
    return {"success": True}


class HistoryEntry(BaseModel):
    id: str
    title: str = ""
    message: str = ""
    status: str = "info"
    thumbnail: str | None = ""
    url: str | None = ""
    timestamp: str | None = ""


@app.get("/history")
async def get_history(limit: int = 100, before: int | None = None, q: str = ""):
    """Notification history, newest first, page by page (unlimited)."""
    return await run_in_threadpool(history_store.page, limit, before, q)


@app.post("/history")
async def add_history(entries: list[HistoryEntry]):
    await run_in_threadpool(history_store.add, [entry.model_dump() for entry in entries])
    return {"success": True}


@app.delete("/history")
async def clear_history():
    await run_in_threadpool(history_store.clear)
    return {"success": True}


_shutdown_started = threading.Event()


def _active_download_count() -> int:
    idle = {
        ItemStatus.WAITING,
        ItemStatus.DOWNLOADED,
        ItemStatus.ALREADY_EXISTS,
        ItemStatus.FAILED,
        ItemStatus.CANCELLED,
        ItemStatus.UNAVAILABLE,
        ItemStatus.DELETED,
    }
    with download_queue_lock:
        return sum(1 for item in download_queue.values() if item.item_status not in idle)


_before_exit: list = []


def _shutdown_worker(mode: str, close_window: bool = True) -> None:
    """Stop downloads, save the queue and end the process. ``close_window``
    also closes the app window (not on an update: the window stays open and
    reloads itself into the new version)."""
    logger.info("Shutdown requested from the UI (mode=%s)", mode)
    download_paused.set()  # start nothing new
    if mode == "after":
        while _active_download_count() > 0:
            time.sleep(1)
    else:
        with download_queue_lock:
            for item in download_queue.values():
                if item.item_status not in (
                    ItemStatus.WAITING,
                    ItemStatus.DOWNLOADED,
                    ItemStatus.ALREADY_EXISTS,
                    ItemStatus.FAILED,
                    ItemStatus.CANCELLED,
                    ItemStatus.UNAVAILABLE,
                    ItemStatus.DELETED,
                ):
                    stop_requeue_ids.add(item.local_id)
                    item.item_status = ItemStatus.CANCELLED
        # Give the workers a moment to put interrupted tracks back as Waiting.
        for _ in range(50):
            if not stop_requeue_ids:
                break
            time.sleep(0.1)
    # The queue resumes where it was on the next start, so do not keep the
    # pause that was only set for shutting down.
    download_paused.clear()
    queue_store.save()
    logger.info("OnTheSpot is shutting down")
    for handler in logging.getLogger().handlers:
        try:
            handler.flush()
        except Exception:
            pass
    for hook in list(_before_exit):
        try:
            hook()
        except Exception as exc:
            # The update helper could not be started: stay running instead of
            # quitting without anything to bring OnTheSpot back.
            logger.exception("Shutdown hook failed – staying open")
            _before_exit.clear()
            try:
                local_update.abort_prepared(str(exc))
            except Exception:
                logger.exception("Undoing the prepared update failed")
            notification_hook("Update not started", f"OnTheSpot stays open: {exc}")
            _shutdown_started.clear()
            return
    if close_window:
        _close_app_window()
    time.sleep(0.3)
    os._exit(0)


def _close_app_window() -> None:
    try:
        from . import app_window

        app_window.close(timeout=4)
    except Exception:
        logger.exception("Closing the app window failed")


@app.post("/system/shutdown")
async def shutdown_app(mode: str = "now"):
    """Quit OnTheSpot. ``mode=now`` interrupts running downloads (they continue
    after the next start); ``mode=after`` finishes them first."""
    if mode not in ("now", "after"):
        raise HTTPException(status_code=400, detail="mode must be 'now' or 'after'")
    if not _shutdown_started.is_set():
        _shutdown_started.set()
        threading.Thread(target=_shutdown_worker, args=(mode,), daemon=True, name="ots-shutdown").start()
    return {"shutting_down": True, "mode": mode, "active_downloads": _active_download_count()}


# LOCAL UPDATE (install a new version from a zip file)
@app.get("/updates/local/status")
async def local_update_status():
    status = await run_in_threadpool(local_update.status)
    status["shutting_down"] = _shutdown_started.is_set()
    status["active_downloads"] = _active_download_count()
    return status


@app.post("/updates/local/upload")
async def local_update_upload(request: Request, filename: str = "update.zip"):
    """Receive the zip as the raw request body and check it."""
    target = local_update.update_dir() / "upload.part"
    try:
        size = 0
        with open(target, "wb") as handle:
            async for chunk in request.stream():
                if not chunk:
                    continue
                size += len(chunk)
                if size > local_update.MAX_UNPACKED_BYTES:
                    raise local_update.UpdateError("The file is too large for an OnTheSpot build.")
                handle.write(chunk)
        return await run_in_threadpool(local_update.accept_upload, target, filename)
    except local_update.UpdateError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        target.unlink(missing_ok=True)


@app.delete("/updates/local/upload")
async def local_update_discard():
    await run_in_threadpool(local_update.discard_upload)
    return {"success": True}


def _update_on_ready(mode: str):
    """Called in the preparing thread once an update is unpacked: start the
    helper on exit and close OnTheSpot (now, or after the running downloads)."""

    def on_ready(plan):
        def start_helper():
            logger.info("Starting update helper: %s -> %s", plan["from_version"], plan["to_version"])
            local_update.launch_helper()

        _before_exit.append(start_helper)
        _shutdown_started.set()
        _shutdown_worker(mode, False)

    return on_ready


class LocalUpdateApply(BaseModel):
    source: str = "upload"  # or "backup" to restore the previous version
    mode: str = "now"  # "now" or "after" (finish running downloads first)
    allow_downgrade: bool = False


@app.post("/updates/local/apply")
async def local_update_apply(payload: LocalUpdateApply):
    if payload.mode not in ("now", "after"):
        raise HTTPException(status_code=400, detail="mode must be 'now' or 'after'")
    if payload.source not in ("upload", "backup"):
        raise HTTPException(status_code=400, detail="source must be 'upload' or 'backup'")
    if _shutdown_started.is_set():
        raise HTTPException(status_code=409, detail="OnTheSpot is already shutting down.")
    status = await run_in_threadpool(local_update.status)
    if payload.source == "upload":
        pending = status.get("pending") or {}
        if not pending:
            raise HTTPException(status_code=400, detail="No update file has been uploaded.")
        if not pending.get("compatible"):
            raise HTTPException(status_code=400, detail=pending.get("problem") or "This file does not fit this installation.")
        if pending.get("needs_confirmation") and not payload.allow_downgrade:
            raise HTTPException(status_code=400, detail="This version is not newer than the running one. Tick the box to install it anyway.")
        target = pending.get("version") or ""
    else:
        if not status.get("backup"):
            raise HTTPException(status_code=400, detail="There is no previous version to restore.")
        target = status["backup"].get("version") or ""

    try:
        local_update.start_apply(payload.source, payload.allow_downgrade, _update_on_ready(payload.mode))
    except local_update.UpdateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {
        "success": True,
        "accepted": True,
        "from_version": status.get("current_version"),
        "to_version": target,
        "mode": payload.mode,
        "active_downloads": _active_download_count(),
    }


@app.get("/updates/local/log")
async def local_update_log():
    """The last lines of update.log, so the UI can show them."""
    return {
        "path": str(local_update.update_dir() / "update.log"),
        "text": await run_in_threadpool(local_update.read_log),
    }


@app.get("/system/shutdown/status")
async def shutdown_status():
    return {"shutting_down": _shutdown_started.is_set(), "active_downloads": _active_download_count()}


@app.get("/logs/download")
async def download_logs():
    """
    Returns the log file

    :return: List of log entries.
    """
    log_path = config.get("_log_file")
    _directory, file_name = os.path.split(log_path)
    return FileResponse(log_path, media_type="text/plain", filename=file_name)


# SSE Methods and endpoint
_SSE_CONNECTION_LIFETIME_SECONDS = 5400


async def event_generator(user_id: str, request: Request):
    """Listens for items in the user's queue and pushes them to the frontend."""
    subscription_id, event_queue = subscribe_websocket(user_id)
    # EventSource reconnects automatically.  Bounding a connection's lifetime
    # prevents an idle stream from holding graceful shutdown open forever.

    try:
        while True:
            if await request.is_disconnected():
                break
            try:
                data = event_queue.get_nowait()
            except (TimeoutError, IndexError):
                continue
            yield f"data: {json.dumps(data, skipkeys=True)}\n\n"
    finally:
        unsubscribe_websocket(subscription_id)


@app.get("/api/sse/{user_id}")
async def sse_endpoint(user_id: str, request: Request):
    """The Vite frontend connects here exactly ONCE."""
    return StreamingResponse(
        event_generator(user_id, request),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# The production UI is built by Vite into ui/dist and served by this same
# FastAPI process. Set ONTHESPOT_WEBUI_DIST when the files live elsewhere.
_workspace_root = Path(__file__).resolve().parents[3]
_ui_dist = Path(os.environ.get("ONTHESPOT_WEBUI_DIST") or _workspace_root / "ui" / "dist")
if _ui_dist.is_dir():
    import mimetypes

    mimetypes.add_type("application/manifest+json", ".webmanifest")
    app.mount("/", StaticFiles(directory=str(_ui_dist), html=True), name="web-ui")


if __name__ == "__main__":
    uvicorn.run(
        app,
        host=os.environ.get("ONTHESPOT_HOST", "127.0.0.1"),
        port=int(os.environ.get("ONTHESPOT_PORT", "8000")),
    )
