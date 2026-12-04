# Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
"""Export and import of settings and backups (Diagnostics → Backup & Restore).

A file is plain JSON and readable on Windows and macOS alike. Settings that
name folders or files only make sense on the computer they come from, so the
import checks each of them and keeps this computer's value when it does not
fit (reported back to the user).

Login data (accounts, client secrets, an uploaded YouTube cookies file) is
only written when the user chooses a password. It is then encrypted with
AES-256-GCM under a key derived from that password with scrypt; the password
itself is never stored. Without a password a file holds no login data.
"""

from __future__ import annotations

import base64
import copy
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Callable

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from .credentials import CREDENTIAL_KEYS
from .otsconfig import config
from .runtimedata import get_logger

logger = get_logger("backup_transfer")

SETTINGS_FORMAT = "onthespot-settings"
BACKUP_FORMAT = "onthespot-backup"
FORMAT_VERSION = 1
MIN_PASSWORD_LENGTH = 10
REDACTED = "<redacted>"
MAX_COOKIE_BYTES = 5 * 1024 * 1024

# Scrypt cost: about 32 MiB and a fraction of a second per export/import.
_SCRYPT_N, _SCRYPT_R, _SCRYPT_P = 2**15, 8, 1
_AAD = b"onthespot-login-data-v1"

# Never taken over from a file.
_NOT_IMPORTED = {"version", "accounts"} | set(CREDENTIAL_KEYS)
# Settings that hold a folder (or, for the cookies file, a file) on this computer.
_FOLDER_KEYS = ("audio_download_path", "video_download_path", "export_folder_path", "playlist_backup_folder_path")
_YOUTUBE_KEYS = ("youtube_auth_mode", "youtube_cookies_browser", "youtube_cookies_file")
_PROFILE_FORMATS = {"mp3", "flac", "m4a", "opus", "ogg", "wav"}


class TransferError(ValueError):
    """A problem the user can act on; the message is shown as is."""

    def __init__(self, message: str, code: str = "invalid") -> None:
        super().__init__(message)
        self.code = code


# ---------------------------------------------------------------------------
# Export


def exportable_settings() -> dict[str, Any]:
    """All settings without login data; set client secrets show as <redacted>."""
    snapshot = config.as_dict()
    snapshot.pop("accounts", None)
    snapshot.pop("spotify_webapi_override_client_secret_configured", None)
    for key in CREDENTIAL_KEYS:
        if key == "accounts":
            continue
        if str(snapshot.get(key) or "").strip():
            snapshot[key] = REDACTED
        else:
            snapshot.pop(key, None)
    return snapshot


def _login_data() -> dict[str, Any]:
    full = config.as_dict(include_secrets=True)
    data: dict[str, Any] = {key: copy.deepcopy(full.get(key)) for key in CREDENTIAL_KEYS if full.get(key)}
    cookies = _managed_cookie_text()
    if cookies is not None:
        data["youtube_cookies"] = cookies
    return data


def _managed_cookie_text() -> str | None:
    """The uploaded YouTube cookies file, if that is what YouTube uses."""
    if str(config.get("youtube_auth_mode") or "") != "cookie_file":
        return None
    try:
        from .youtube_auth import managed_youtube_cookie_path

        managed = managed_youtube_cookie_path()
        configured = Path(str(config.get("youtube_cookies_file") or "")).expanduser()
        if configured.resolve() != managed.resolve() or not managed.is_file():
            return None
        if managed.stat().st_size > MAX_COOKIE_BYTES:
            return None
        return managed.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _check_password(password: str) -> str:
    password = password if isinstance(password, str) else ""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise TransferError(
            f"The password must have at least {MIN_PASSWORD_LENGTH} characters.", code="password_too_short"
        )
    return password


def _key(password: str, salt: bytes) -> bytes:
    return Scrypt(salt=salt, length=32, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P).derive(password.encode("utf-8"))


def encrypt_login_data(values: dict[str, Any], password: str) -> dict[str, Any]:
    password = _check_password(password)
    salt, nonce = os.urandom(16), os.urandom(12)
    plain = json.dumps(values, ensure_ascii=False).encode("utf-8")
    sealed = AESGCM(_key(password, salt)).encrypt(nonce, plain, _AAD)
    b64 = lambda raw: base64.b64encode(raw).decode("ascii")  # noqa: E731
    return {
        "cipher": "AES-256-GCM",
        "kdf": "scrypt",
        "n": _SCRYPT_N,
        "r": _SCRYPT_R,
        "p": _SCRYPT_P,
        "salt": b64(salt),
        "nonce": b64(nonce),
        "data": b64(sealed),
    }


def decrypt_login_data(block: Any, password: str) -> dict[str, Any]:
    if not isinstance(block, dict) or block.get("cipher") != "AES-256-GCM" or block.get("kdf") != "scrypt":
        raise TransferError("The login data in this file has an unknown format.")
    if not isinstance(password, str) or not password:
        raise TransferError("This file contains login data. Enter its password.", code="password_required")
    try:
        n, r, p = int(block["n"]), int(block["r"]), int(block["p"])
        if not (2**14 <= n <= 2**17 and 1 <= r <= 8 and 1 <= p <= 4):  # bounded memory
            raise ValueError("cost out of range")
        salt = base64.b64decode(block["salt"], validate=True)
        nonce = base64.b64decode(block["nonce"], validate=True)
        sealed = base64.b64decode(block["data"], validate=True)
    except (KeyError, TypeError, ValueError) as exc:
        raise TransferError("The login data in this file is damaged.") from exc
    key = Scrypt(salt=salt, length=32, n=n, r=r, p=p).derive(password.encode("utf-8"))
    try:
        plain = AESGCM(key).decrypt(nonce, sealed, _AAD)
    except InvalidTag as exc:
        raise TransferError("Wrong password for the login data.", code="wrong_password") from exc
    try:
        values = json.loads(plain.decode("utf-8"))
    except ValueError as exc:
        raise TransferError("The login data in this file is damaged.") from exc
    if not isinstance(values, dict):
        raise TransferError("The login data in this file is damaged.")
    return values


def build_document(
    kind: str,
    *,
    include_login_data: bool = False,
    password: str = "",
    history: Callable[[], Any] | None = None,
    queue: Callable[[], Any] | None = None,
) -> dict[str, Any]:
    """The file content for "Export settings" (kind "settings") or "Export backup"."""
    if kind not in ("settings", "backup"):
        raise TransferError("Unknown export type.")
    document: dict[str, Any] = {
        "format": SETTINGS_FORMAT if kind == "settings" else BACKUP_FORMAT,
        "format_version": FORMAT_VERSION,
        "app_version": str(config.get("version") or ""),
        "created_at": int(time.time()),
        "platform": sys.platform,
        "settings": exportable_settings(),
    }
    if kind == "backup":
        document["queue"] = queue() if queue else []
        document["queue_history"] = history() if history else {}
    if include_login_data:
        document["login_data"] = encrypt_login_data(_login_data(), password)
    return document


# ---------------------------------------------------------------------------
# Import


def _platform_path_problem(value: str) -> str:
    """Why a stored path cannot be used on this computer ("" when it can)."""
    windows_style = bool(re.match(r"^[A-Za-z]:[\\/]", value)) or value.startswith("\\\\")
    if sys.platform == "win32":
        if not windows_style:
            return "is not a Windows path"
    elif windows_style or not (value.startswith("/") or value.startswith("~")):
        return "is not a macOS/Linux path"
    return ""


def _folder_problem(value: Any) -> str:
    if not isinstance(value, str):
        return "is not a path"
    value = value.strip()
    if not value:
        return ""
    problem = _platform_path_problem(value)
    if problem:
        return problem
    path = Path(value).expanduser()
    # A folder that does not exist yet is fine when it can be created there.
    if path.is_dir() or path.parent.is_dir():
        return ""
    return "does not exist on this computer"


def _file_problem(value: Any) -> str:
    if not isinstance(value, str):
        return "is not a path"
    value = value.strip()
    if not value:
        return ""
    problem = _platform_path_problem(value)
    if problem:
        return problem
    return "" if Path(value).expanduser().is_file() else "does not exist on this computer"


def _same_type(default: Any, value: Any) -> bool:
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, int):
        return isinstance(value, int) and not isinstance(value, bool)
    if isinstance(default, float):
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if isinstance(default, str):
        return isinstance(value, str)
    if isinstance(default, list):
        return isinstance(value, list)
    if isinstance(default, dict):
        return isinstance(value, dict)
    return isinstance(value, (str, int, float, bool)) or value is None


def _clean_profiles(value: Any, report: dict[str, Any]) -> list[dict[str, Any]] | None:
    if not isinstance(value, list):
        return None
    current = {p.get("id"): p for p in (config.get("download_profiles") or []) if isinstance(p, dict)}
    profiles = []
    for entry in value:
        if not isinstance(entry, dict):
            continue
        profile_id = re.sub(r"[^a-z0-9_-]+", "-", str(entry.get("id") or "").lower()).strip("-")
        fmt = str(entry.get("format") or "").lstrip(".").lower()
        if not profile_id or fmt not in _PROFILE_FORMATS:
            continue
        try:
            bitrate = int(entry.get("bitrate") or 320)
        except (TypeError, ValueError):
            bitrate = 320
        profile = dict(entry)
        profile.update({"id": profile_id, "name": str(entry.get("name") or profile_id), "format": fmt, "bitrate": bitrate})
        path = profile.get("download_path", "")
        problem = _folder_problem(path)
        if problem:
            local = current.get(profile_id, {}).get("download_path", "")
            profile["download_path"] = local
            report["skipped"].append(
                {"key": f"download_profiles › {profile['name']} › download folder", "value": str(path), "reason": problem}
            )
        else:
            profile["download_path"] = str(path or "").strip()
        profiles.append(profile)
    return profiles


def _apply_youtube(settings: dict[str, Any], login: dict[str, Any], report: dict[str, Any]) -> None:
    """YouTube's three settings belong together: take them over as a group."""
    from .youtube_auth import store_youtube_cookie_file, validate_youtube_browser

    if not any(key in settings for key in _YOUTUBE_KEYS) and "youtube_cookies" not in login:
        return
    mode = str(settings.get("youtube_auth_mode") or "none").strip().lower()
    browser = str(settings.get("youtube_cookies_browser") or "").strip().lower()
    cookie_file = str(settings.get("youtube_cookies_file") or "").strip()

    if isinstance(login.get("youtube_cookies"), str):
        try:
            destination = store_youtube_cookie_file(login["youtube_cookies"].encode("utf-8"))
        except (ValueError, OSError) as exc:
            report["skipped"].append({"key": "youtube cookies file", "value": "", "reason": f"could not be stored ({exc})"})
        else:
            config.set("youtube_auth_mode", "cookie_file")
            config.set("youtube_cookies_browser", "")
            config.set("youtube_cookies_file", str(destination))
            report["applied"] += 3
            return

    if mode == "browser":
        try:
            validate_youtube_browser(browser)
        except Exception as exc:  # yt-dlp raises various errors for missing profiles
            report["skipped"].append(
                {"key": "youtube_cookies_browser", "value": browser, "reason": f"cannot be used on this computer ({exc})"}
            )
            return
        config.set("youtube_auth_mode", "browser")
        config.set("youtube_cookies_browser", browser)
        config.set("youtube_cookies_file", "")
    elif mode == "cookie_file":
        problem = _file_problem(cookie_file)
        if problem:
            report["skipped"].append({"key": "youtube_cookies_file", "value": cookie_file, "reason": problem})
            return
        config.set("youtube_auth_mode", "cookie_file")
        config.set("youtube_cookies_browser", "")
        config.set("youtube_cookies_file", cookie_file)
    else:
        config.set("youtube_auth_mode", "none")
        config.set("youtube_cookies_browser", "")
        config.set("youtube_cookies_file", "")
    report["applied"] += 3


def _apply_settings(settings: dict[str, Any], login: dict[str, Any], report: dict[str, Any]) -> None:
    defaults = config.defaults()
    for key, value in settings.items():
        key = str(key)
        if key in _NOT_IMPORTED or key.startswith("_") or key in _YOUTUBE_KEYS:
            continue
        if key not in defaults:
            report["ignored"] += 1
            continue
        if not _same_type(defaults[key], value):
            report["skipped"].append({"key": key, "value": str(value)[:80], "reason": "has the wrong type"})
            continue
        if key == "download_profiles":
            profiles = _clean_profiles(value, report)
            if profiles:
                config.set(key, profiles)
                report["applied"] += 1
            continue
        if key in _FOLDER_KEYS:
            problem = _folder_problem(value)
            if problem:
                report["skipped"].append({"key": key, "value": str(value), "reason": problem})
                continue
        if key == "active_download_profile":
            continue  # set below, once the profiles are known
        config.set(key, value)
        report["applied"] += 1

    active = settings.get("active_download_profile")
    if isinstance(active, str) and active:
        known = {p.get("id") for p in (config.get("download_profiles") or []) if isinstance(p, dict)}
        if active in known:
            config.set("active_download_profile", active)
            report["applied"] += 1
        else:
            report["skipped"].append({"key": "active_download_profile", "value": active, "reason": "names a profile that does not exist"})
    _apply_youtube(settings, login, report)


def _apply_login_data(login: dict[str, Any], report: dict[str, Any]) -> bool:
    """Merge accounts (same id is replaced, nothing removed) and secrets."""
    changed_accounts = False
    accounts = login.get("accounts")
    if isinstance(accounts, list):
        current = list(config.as_dict(include_secrets=True).get("accounts") or [])
        by_id = {str(a.get("uuid")): index for index, a in enumerate(current) if isinstance(a, dict)}
        for account in accounts:
            if not isinstance(account, dict) or not account.get("uuid") or not account.get("service"):
                continue
            uuid = str(account["uuid"])
            if uuid in by_id:
                current[by_id[uuid]] = account
                report["accounts_replaced"] += 1
            else:
                by_id[uuid] = len(current)
                current.append(account)
                report["accounts_added"] += 1
            changed_accounts = True
        if changed_accounts:
            config.set("accounts", current)
    for key in CREDENTIAL_KEYS:
        if key != "accounts" and isinstance(login.get(key), str) and login[key].strip():
            config.set(key, login[key])
    return changed_accounts


def read_document(document: Any) -> tuple[str, dict[str, Any]]:
    """Kind ("settings"/"backup") and settings of a file, also of older exports."""
    if not isinstance(document, dict):
        raise TransferError("This is not an OnTheSpot settings or backup file.")
    fmt = document.get("format")
    if fmt in (SETTINGS_FORMAT, BACKUP_FORMAT):
        settings = document.get("settings")
        if not isinstance(settings, dict):
            raise TransferError("The file contains no settings.")
        return ("settings" if fmt == SETTINGS_FORMAT else "backup"), settings
    if isinstance(document.get("settings"), dict):  # backup export before 2.4.0
        return "backup", document["settings"]
    if "audio_download_path" in document or "download_profiles" in document:  # flat settings export
        return "settings", document
    raise TransferError("This is not an OnTheSpot settings or backup file.")


def import_document(
    document: Any,
    *,
    password: str = "",
    skip_login_data: bool = False,
    import_history: Callable[[Any], bool] | None = None,
) -> dict[str, Any]:
    """Take over a settings or backup file. Returns what was applied/skipped."""
    kind, settings = read_document(document)
    report: dict[str, Any] = {
        "success": True,
        "kind": kind,
        "applied": 0,
        "ignored": 0,
        "skipped": [],
        "history_restored": False,
        "login_data": "not_included",
        "accounts_added": 0,
        "accounts_replaced": 0,
        "relogin": False,
    }
    login: dict[str, Any] = {}
    if document.get("login_data") is not None:
        if skip_login_data:
            report["login_data"] = "skipped"
        else:
            login = decrypt_login_data(document["login_data"], password)  # raises before anything changes
            report["login_data"] = "restored"

    _apply_settings(settings, login, report)
    if login:
        report["relogin"] = _apply_login_data(login, report)
    if kind == "backup" and import_history is not None and document.get("queue_history") is not None:
        report["history_restored"] = bool(import_history(document.get("queue_history")))
    config.save()
    logger.info(
        "Imported %s file: %s setting(s) applied, %s skipped, %s unknown, login data %s",
        kind,
        report["applied"],
        len(report["skipped"]),
        report["ignored"],
        report["login_data"],
    )
    return report
