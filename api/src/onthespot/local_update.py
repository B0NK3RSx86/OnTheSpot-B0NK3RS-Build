# Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
"""Install a new OnTheSpot version from a local zip file.

The zip is the file that is handed out for each build:

* ``OnTheSpot-B0NK3RS-Build-x.y.z-Windows.zip``        – one ``OnTheSpot-B0NK3RS-Build-x.y.z.exe`` (single file)
* ``OnTheSpot-B0NK3RS-Build-x.y.z-Windows-Ordner.zip`` – an ``OnTheSpot/`` folder with ``_internal``
* ``OnTheSpot-B0NK3RS-Build-x.y.z-macOS-*.zip``        – ``OnTheSpot.app``
(Zips named ``OnTheSpot-x.y.z-…`` from before 2.5.0 work the same way.)

Flow: the UI uploads the zip, :func:`inspect_upload` checks it, :func:`prepare`
unpacks it into a staging folder and writes a plan, then OnTheSpot shuts down
the normal way and a helper swaps the program files once the old process is
gone and starts the new version. The program that is replaced is kept as the
one and only backup, so it can be restored later with the same mechanism.

The helper is the *running* version's own code (a cmd script in a visible
window on Windows – with a copy of the program as fallback –, a shell script
on macOS). That way a rollback to an older build, which
knows nothing about this module, works just as well as an update.

Settings, accounts, queue and history live in the config folder and are not
touched.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import logging
import os
import plistlib
import re
import shutil
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path
from typing import Any

logger = logging.getLogger("onthespot.local_update")

KIND_LABELS = {
    "windows-onefile": "Windows (single file)",
    "windows-onedir": "Windows (folder version)",
    "mac-app": "macOS (Intel)",
}
KIND_ZIP_HINT = {
    "windows-onefile": "OnTheSpot-B0NK3RS-Build-x.y.z-Windows.zip",
    "windows-onedir": "OnTheSpot-B0NK3RS-Build-x.y.z-Windows-Ordner.zip",
    "mac-app": "OnTheSpot-B0NK3RS-Build-x.y.z-macOS-Intel.zip",
}
MAC_ARCH_LABELS = {"arm64": "macOS (Apple Silicon)", "x86_64": "macOS (Intel)"}
MAC_ARCH_ZIPS = {
    "arm64": "OnTheSpot-B0NK3RS-Build-x.y.z-macOS-AppleSilicon.zip",
    "x86_64": "OnTheSpot-B0NK3RS-Build-x.y.z-macOS-Intel.zip",
}
MAX_UNPACKED_BYTES = 3 * 1024 * 1024 * 1024
RESTART_MARKER_MAX_AGE = 15 * 60
# Also matches the names of OnTheSpot-B0NK3RS-Build (since 2.5.0).
_VERSION_IN_NAME = re.compile(r"OnTheSpot(?:[-_ ]B0NK3RS[-_ ]Build)?[-_ ]v?(\d+(?:\.\d+){1,3})", re.IGNORECASE)
_lock = threading.Lock()


# What the update is doing right now, shown in the UI while it prepares.
_progress_lock = threading.Lock()
_progress: dict[str, Any] = {"active": False, "step": "", "done": 0, "total": 0, "started": 0.0}


def _set_progress(**values: Any) -> None:
    with _progress_lock:
        _progress.update(values)


def progress_snapshot() -> dict[str, Any]:
    with _progress_lock:
        return dict(_progress)


class UpdateError(Exception):
    """A problem the user can act on; the message is shown in the UI."""


# ---------------------------------------------------------------------------
# Paths and versions


def update_dir() -> Path:
    from .otsconfig import config_dir

    path = Path(config_dir()) / "update"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _paths() -> dict[str, Path]:
    base = update_dir()
    return {
        "base": base,
        "upload": base / "upload.zip",
        "upload_info": base / "upload.json",
        "staging": base / "staging",
        "backup": base / "backup",
        "helper": base / f"helper-{int(time.time() * 1000)}",
        "plan": base / "plan.json",
        "result": base / "result.json",
        "marker": base / "restart.json",
        "log": base / "update.log",
    }


def kind_label(kind: Any, arch: Any = "") -> str:
    if kind == "mac-app" and arch in MAC_ARCH_LABELS:
        return MAC_ARCH_LABELS[arch]
    return KIND_LABELS.get(kind, str(kind))


def zip_hint(kind: Any, arch: Any = "") -> str:
    if kind == "mac-app" and arch in MAC_ARCH_ZIPS:
        return MAC_ARCH_ZIPS[arch]
    return KIND_ZIP_HINT.get(kind, "")


def _mac_arch_of(header: bytes) -> str:
    """CPU of a Mach-O file from its first bytes ("" if unknown or universal)."""
    import struct

    if len(header) < 8:
        return ""
    magic = header[:4]
    if magic in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe"):
        cputype = struct.unpack("<I", header[4:8])[0]
        return {0x0100000C: "arm64", 0x01000007: "x86_64"}.get(cputype, "")
    return ""


def clean_version(value: Any) -> str:
    match = re.search(r"\d+(?:\.\d+){1,3}", str(value or ""))
    return match.group(0) if match else ""


def _version_key(value: str) -> tuple[int, ...]:
    from .updater import _version_key as key

    return key(value)


def compare_versions(new: str, current: str) -> str:
    if not new or not current:
        return "unknown"
    a, b = _version_key(new), _version_key(current)
    return "newer" if a > b else ("same" if a == b else "older")


def current_version() -> str:
    from .otsconfig import config

    return clean_version(config.get("version"))


# ---------------------------------------------------------------------------
# What is running?


# ---------------------------------------------------------------------------
# macOS "App Translocation"
#
# macOS starts an app that still carries the download quarantine (or that was
# not moved out of the folder it was unpacked in) from a random read-only copy
# under /private/var/folders/…/AppTranslocation/…. Nothing can be written there,
# so an update is impossible until the app is moved to Applications and the
# quarantine is removed.

TRANSLOCATION_COMMAND = "xattr -cr /Applications/OnTheSpot.app"


def is_translocated(path: str) -> bool:
    return "/AppTranslocation/" in str(path or "")


def original_app_path(path: str) -> str:
    """Where the translocated app really lies (e.g. ~/Downloads/OnTheSpot.app),
    asked from macOS; "" if unknown."""
    if sys.platform != "darwin" or not is_translocated(path):
        return ""
    try:
        cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        security = ctypes.CDLL("/System/Library/Frameworks/Security.framework/Security")
        cf.CFURLCreateFromFileSystemRepresentation.restype = ctypes.c_void_p
        cf.CFURLCreateFromFileSystemRepresentation.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_bool]
        cf.CFURLGetFileSystemRepresentation.restype = ctypes.c_bool
        cf.CFURLGetFileSystemRepresentation.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_char_p, ctypes.c_long]
        cf.CFRelease.argtypes = [ctypes.c_void_p]
        security.SecTranslocateCreateOriginalPathForURL.restype = ctypes.c_void_p
        security.SecTranslocateCreateOriginalPathForURL.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        raw = os.fsencode(path)
        url = cf.CFURLCreateFromFileSystemRepresentation(None, raw, len(raw), True)
        if not url:
            return ""
        try:
            original = security.SecTranslocateCreateOriginalPathForURL(url, None)
            if not original:
                return ""
            try:
                buffer = ctypes.create_string_buffer(4096)
                if cf.CFURLGetFileSystemRepresentation(original, True, buffer, len(buffer)):
                    return os.fsdecode(buffer.value)
            finally:
                cf.CFRelease(original)
        finally:
            cf.CFRelease(url)
    except Exception:
        logger.debug("Could not ask macOS for the original app path", exc_info=True)
    return ""


def translocation_message(runtime: dict[str, Any]) -> str:
    where = original_app_path(runtime.get("app_path", ""))
    located = f" (the app itself is in {where})" if where else ""
    return (
        "macOS is running OnTheSpot from a read-only copy (App Translocation)" + located + ", so it cannot be updated. "
        "Quit OnTheSpot, move OnTheSpot.app to your Applications folder, run "
        f"“{TRANSLOCATION_COMMAND}” once in Terminal and start OnTheSpot again from Applications."
    )


def _writable(folder: Path) -> bool:
    probe = folder / f".ots-write-test-{os.getpid()}"
    try:
        probe.write_bytes(b"")
        probe.unlink()
        return True
    except OSError:
        return False


def runtime_info() -> dict[str, Any]:
    """Describe the running installation and whether it can be replaced."""
    override = os.environ.get("ONTHESPOT_UPDATE_RUNTIME")
    if override:  # used by the tests
        info = json.loads(override)
        info.setdefault("supported", True)
        if info.get("kind") == "mac-app":
            info.setdefault("translocated", is_translocated(info.get("app_path", "")))
        return info

    if sys.platform == "win32" and getattr(sys, "frozen", False):
        exe = Path(sys.executable).resolve()
        meipass = Path(getattr(sys, "_MEIPASS", "")).resolve() if getattr(sys, "_MEIPASS", "") else None
        internal = exe.parent / "_internal"
        if meipass is not None and internal.is_dir() and meipass == internal.resolve():
            return {
                "kind": "windows-onedir",
                "supported": True,
                "install_dir": str(exe.parent),
                "exe_name": exe.name,
            }
        return {
            "kind": "windows-onefile",
            "supported": True,
            "install_dir": str(exe.parent),
            "exe_name": exe.name,
        }

    if sys.platform == "darwin":
        for parent in Path(__file__).resolve().parents:
            if parent.suffix == ".app" and (parent / "Contents" / "Info.plist").is_file():
                import platform

                machine = platform.machine().lower()
                arch = "arm64" if machine in ("arm64", "aarch64") else ("x86_64" if machine == "x86_64" else "")
                return {
                    "kind": "mac-app",
                    "supported": True,
                    "app_path": str(parent),
                    "arch": arch,
                    "translocated": is_translocated(str(parent)),
                }

    return {
        "kind": "unsupported",
        "supported": False,
        "reason": "Updating from a file works in the Windows and Mac builds. "
        "This copy runs from source or Docker; update it the way it was installed.",
    }


def install_location(runtime: dict[str, Any]) -> str:
    if runtime.get("kind") == "mac-app":
        return str(runtime.get("app_path", ""))
    if runtime.get("kind") == "windows-onefile":
        return str(Path(runtime.get("install_dir", "")) / runtime.get("exe_name", ""))
    return str(runtime.get("install_dir", ""))


# ---------------------------------------------------------------------------
# Inspecting a zip


def _safe_names(archive: zipfile.ZipFile) -> list[str]:
    names = []
    total = 0
    for info in archive.infolist():
        name = info.filename.replace("\\", "/")
        parts = [part for part in name.split("/") if part]
        if name.startswith("/") or re.match(r"^[A-Za-z]:", name) or ".." in parts:
            raise UpdateError("The zip contains unsafe paths and was rejected.")
        total += info.file_size
        names.append(name)
    if total > MAX_UNPACKED_BYTES:
        raise UpdateError("The zip is unexpectedly large for an OnTheSpot build.")
    return names


def _read_json_member(archive: zipfile.ZipFile, name: str) -> dict[str, Any]:
    try:
        return json.loads(archive.read(name).decode("utf-8"))
    except Exception:
        return {}


def classify_zip(path: Path, file_name: str = "") -> dict[str, Any]:
    """Return kind, version and the program entry of an OnTheSpot build zip."""
    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile as exc:
        raise UpdateError("This is not a valid zip file.") from exc
    with archive:
        names = _safe_names(archive)
        version = ""
        entry = ""
        arch = ""
        if any(n.startswith("OnTheSpot/_internal/") for n in names) and "OnTheSpot/OnTheSpot.exe" in names:
            kind = "windows-onedir"
            entry = "OnTheSpot"
            version = clean_version(_read_json_member(archive, "OnTheSpot/_internal/onthespot/otsconfig_default.json").get("version"))
        elif any(n.startswith("OnTheSpot.app/Contents/") for n in names):
            kind = "mac-app"
            entry = "OnTheSpot.app"
            plist_name = "OnTheSpot.app/Contents/Info.plist"
            if plist_name in names:
                try:
                    plist = plistlib.loads(archive.read(plist_name))
                    version = clean_version(plist.get("CFBundleShortVersionString") or plist.get("CFBundleVersion"))
                except Exception:
                    version = ""
            if not version:
                version = clean_version(
                    _read_json_member(archive, "OnTheSpot.app/Contents/Resources/app/onthespot/otsconfig_default.json").get("version")
                )
            python_bin = "OnTheSpot.app/Contents/Resources/python/bin/python3.12"
            if python_bin in names:
                with archive.open(python_bin) as handle:
                    arch = _mac_arch_of(handle.read(8))
            if not arch:
                lowered = (file_name or path.name).lower()
                arch = "arm64" if "applesilicon" in lowered or "arm64" in lowered else ("x86_64" if "intel" in lowered else "")
        else:
            exes = [n for n in names if "/" not in n and n.lower().endswith(".exe") and n.lower().startswith("onthespot")]
            if len(exes) != 1:
                raise UpdateError(
                    "This zip does not contain an OnTheSpot build. Use one of the zips delivered for a version, "
                    "e.g. OnTheSpot-B0NK3RS-Build-x.y.z-Windows.zip."
                )
            kind = "windows-onefile"
            entry = exes[0]
            match = _VERSION_IN_NAME.search(entry)
            version = match.group(1) if match else ""
        if not version:
            match = _VERSION_IN_NAME.search(file_name or path.name)
            version = match.group(1) if match else ""
        bad = archive.testzip()
        if bad:
            raise UpdateError(f"The zip is damaged (first bad entry: {bad}). Download it again.")
    info = {"kind": kind, "version": version, "entry": entry}
    if kind == "mac-app":
        info["arch"] = arch
    return info


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _describe(info: dict[str, Any], runtime: dict[str, Any], current: str) -> dict[str, Any]:
    comparison = compare_versions(info["version"], current)
    mismatch = ""
    if not runtime.get("supported"):
        mismatch = runtime.get("reason", "")
    else:
        file_arch, run_arch = info.get("arch", ""), runtime.get("arch", "")
        wrong_arch = info["kind"] == "mac-app" and file_arch and run_arch and file_arch != run_arch
        if info["kind"] != runtime.get("kind") or wrong_arch:
            mismatch = (
                f"This file is the {kind_label(info['kind'], file_arch)} build, but this copy of OnTheSpot is the "
                f"{kind_label(runtime.get('kind'), run_arch)} build. Choose "
                f"{zip_hint(runtime.get('kind'), run_arch) or 'the matching zip'}."
            )
        elif runtime.get("translocated"):
            mismatch = translocation_message(runtime)
        else:
            # Can the program folder be written at all? Better to say so now
            # than after the user clicked "Install & restart".
            folder = Path(runtime["app_path"]).parent if runtime.get("kind") == "mac-app" else Path(runtime.get("install_dir", ""))
            if str(folder) and not _writable(folder):
                mismatch = _not_writable_message(folder)
    return {
        **info,
        "kind_label": kind_label(info["kind"], info.get("arch", "")),
        "current_version": current,
        "comparison": comparison,
        "compatible": not mismatch,
        "problem": mismatch,
        "needs_confirmation": comparison in ("same", "older", "unknown"),
    }


def save_upload(chunks, file_name: str) -> dict[str, Any]:
    """Store the uploaded zip (an iterable of byte chunks) and inspect it."""
    paths = _paths()
    with _lock:
        discard_upload()
        size = 0
        with open(paths["upload"], "wb") as handle:
            for chunk in chunks:
                size += len(chunk)
                if size > MAX_UNPACKED_BYTES:
                    raise UpdateError("The file is too large for an OnTheSpot build.")
                handle.write(chunk)
        return inspect_upload(file_name=file_name, size=size)


def accept_upload(part: Path, file_name: str) -> dict[str, Any]:
    """Take over a fully received upload file and inspect it."""
    paths = _paths()
    with _lock:
        discard_upload()
        os.replace(part, paths["upload"])
        return inspect_upload(file_name=file_name)


def inspect_upload(file_name: str = "", size: int | None = None) -> dict[str, Any]:
    paths = _paths()
    upload = paths["upload"]
    if not upload.is_file():
        raise UpdateError("No update file has been uploaded.")
    try:
        info = classify_zip(upload, file_name)
    except UpdateError:
        upload.unlink(missing_ok=True)
        raise
    info["file_name"] = os.path.basename(file_name or "update.zip")
    info["size"] = size if size is not None else upload.stat().st_size
    info["sha256"] = _sha256(upload)
    paths["upload_info"].write_text(json.dumps(info), encoding="utf-8")
    return _describe(info, runtime_info(), current_version())


def discard_upload() -> None:
    paths = _paths()
    paths["upload"].unlink(missing_ok=True)
    paths["upload_info"].unlink(missing_ok=True)


def backup_info() -> dict[str, Any] | None:
    paths = _paths()
    meta = paths["backup"] / "backup.json"
    if not meta.is_file():
        return None
    try:
        data = json.loads(meta.read_text(encoding="utf-8"))
    except Exception:
        return None
    runtime = runtime_info()
    if data.get("kind") != runtime.get("kind"):
        return None
    entries = [p for p in paths["backup"].iterdir() if p.name != "backup.json"]
    if not entries:
        return None
    return {"version": clean_version(data.get("version")), "kind": data.get("kind"), "saved_at": data.get("saved_at")}


def status() -> dict[str, Any]:
    paths = _paths()
    runtime = runtime_info()
    pending = None
    if paths["upload"].is_file() and paths["upload_info"].is_file():
        try:
            pending = _describe(json.loads(paths["upload_info"].read_text(encoding="utf-8")), runtime, current_version())
        except Exception:
            pending = None
    last = None
    if paths["result"].is_file():
        try:
            last = json.loads(paths["result"].read_text(encoding="utf-8"))
        except Exception:
            last = None
    return {
        "current_version": current_version(),
        "runtime": {
            "kind": runtime.get("kind"),
            "label": kind_label(runtime.get("kind"), runtime.get("arch", "")) if runtime.get("supported") else "Source / Docker",
            "supported": bool(runtime.get("supported")),
            "reason": runtime.get("reason", ""),
            "location": install_location(runtime) if runtime.get("supported") else "",
            "zip_hint": zip_hint(runtime.get("kind"), runtime.get("arch", "")),
            "translocated": bool(runtime.get("translocated")),
            "original_path": original_app_path(runtime.get("app_path", "")) if runtime.get("translocated") else "",
            "fix_command": TRANSLOCATION_COMMAND if runtime.get("translocated") else "",
        },
        "pending": pending,
        "backup": backup_info(),
        "last_result": last,
        "update_error": last_error,
        "progress": progress_snapshot(),
        "log_path": str(_paths()["log"]),
    }


# ---------------------------------------------------------------------------
# Preparing the swap


def _check_writable(folder: Path, runtime: dict[str, Any] | None = None) -> None:
    if runtime and runtime.get("translocated"):
        raise UpdateError(translocation_message(runtime))
    if not _writable(folder):
        raise UpdateError(_not_writable_message(folder))


def _not_writable_message(folder: Path) -> str:
    if str(folder).rstrip("/") == "/Applications":
        return (
            "Your macOS user may not change the Applications folder (no administrator rights). "
            "Move OnTheSpot.app to a folder you own (e.g. Documents), start it from there and try again."
        )
    return (
        f"OnTheSpot cannot write to {folder}. Move the program to a folder you own "
        "(e.g. Documents) or update it by hand."
    )


def _unpack(zip_path: Path, target: Path, kind: str) -> None:
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    with zipfile.ZipFile(zip_path) as archive:
        total = len(archive.infolist())
    _set_progress(step="unpacking", done=0, total=total)
    if kind == "mac-app" and sys.platform == "darwin" and Path("/usr/bin/ditto").exists():
        # ditto keeps permissions, symlinks and the bundle structure intact.
        result = subprocess.run(["/usr/bin/ditto", "-x", "-k", str(zip_path), str(target)], capture_output=True, text=True)
        if result.returncode != 0:
            raise UpdateError(f"Unpacking failed: {result.stderr.strip()[:200]}")
        _set_progress(done=total)
        return
    with zipfile.ZipFile(zip_path) as archive:
        for index, info in enumerate(archive.infolist(), start=1):
            if index % 20 == 0 or index == total:
                _set_progress(done=index)
            destination = target / info.filename
            mode = (info.external_attr >> 16) & 0o177777
            if (mode & 0o170000) == 0o120000 and os.name != "nt":  # symlink
                destination.parent.mkdir(parents=True, exist_ok=True)
                os.symlink(archive.read(info).decode("utf-8"), destination)
                continue
            archive.extract(info, target)
            if mode & 0o777 and os.name != "nt" and not info.is_dir():
                os.chmod(destination, mode & 0o777)


def _new_exe_name(runtime: dict[str, Any], entry: str, new_version: str) -> str:
    """Single-file build: keep the user's file name unless it carries the old version."""
    current = runtime.get("exe_name") or entry
    if _VERSION_IN_NAME.search(current):
        return entry if _VERSION_IN_NAME.search(entry) else f"OnTheSpot-B0NK3RS-Build-{new_version}.exe"
    return current


def prepare(source: str, allow_downgrade: bool = False) -> dict[str, Any]:
    """Unpack the update (``source="upload"``) or the backup (``source="backup"``)
    into the staging folder and write the plan for the helper."""
    global last_error
    last_error = ""
    paths = _paths()
    runtime = runtime_info()
    if not runtime.get("supported"):
        raise UpdateError(runtime.get("reason") or "Updating is not supported here.")
    current = current_version()
    kind = runtime["kind"]
    # Fail fast, before minutes of unpacking: can the program folder be written?
    _check_writable(Path(runtime["app_path"]).parent if kind == "mac-app" else Path(runtime["install_dir"]), runtime)

    with _lock:
        shutil.rmtree(paths["staging"], ignore_errors=True)
        try:
            return _prepare_locked(paths, runtime, current, kind, source, allow_downgrade)
        except Exception:
            # Never lose the backup because preparing a restore went wrong.
            if source == "backup" and paths["staging"].is_dir() and not paths["backup"].exists():
                os.replace(paths["staging"], paths["backup"])
            raise


def _prepare_locked(paths, runtime, current, kind, source, allow_downgrade) -> dict[str, Any]:
    if source == "upload":
        if not paths["upload"].is_file() or not paths["upload_info"].is_file():
            raise UpdateError("No update file has been uploaded.")
        info = _describe(json.loads(paths["upload_info"].read_text(encoding="utf-8")), runtime, current)
        if not info["compatible"]:
            raise UpdateError(info["problem"])
        if info["needs_confirmation"] and not allow_downgrade:
            raise UpdateError("This version is not newer than the running one. Confirm to install it anyway.")
        target_version = info["version"]
        started = time.time()
        _log(paths["log"], f"Unpacking {info.get('file_name', 'update.zip')} ({kind}, {current} -> {target_version})")
        _unpack(paths["upload"], paths["staging"], kind)
        _log(paths["log"], f"Unpacked {progress_snapshot().get('total', 0)} files in {time.time() - started:.1f}s")
        entry = info["entry"]
    elif source == "backup":
        backup = backup_info()
        if not backup:
            raise UpdateError("There is no previous version to restore.")
        target_version = backup["version"]
        os.replace(paths["backup"], paths["staging"])  # the backup becomes the program to install
        entries = [p.name for p in paths["staging"].iterdir() if p.name != "backup.json"]
        entry = entries[0] if len(entries) == 1 else "OnTheSpot"
    else:
        raise UpdateError("Unknown update source.")

    if kind == "windows-onefile":
        install_dir = Path(runtime["install_dir"])
        _check_writable(install_dir)
        staged = paths["staging"] / entry
        if not staged.is_file():
            candidates = [p for p in paths["staging"].iterdir() if p.suffix.lower() == ".exe"]
            if len(candidates) != 1:
                raise UpdateError("The update does not contain the program file.")
            staged, entry = candidates[0], candidates[0].name
        new_name = _new_exe_name(runtime, entry, target_version)
        moves_out = [runtime["exe_name"]]
        moves_in = [[entry, new_name]]
        start = str(install_dir / new_name)
        restore_start = str(install_dir / runtime["exe_name"])
    elif kind == "windows-onedir":
        install_dir = Path(runtime["install_dir"])
        _check_writable(install_dir)
        new_root = paths["staging"] / "OnTheSpot" if (paths["staging"] / "OnTheSpot").is_dir() else paths["staging"]
        if not (new_root / "OnTheSpot.exe").is_file() and not any(new_root.glob("*.exe")):
            raise UpdateError("The update does not contain OnTheSpot.exe.")
        exe_name = runtime["exe_name"]
        moves_out = [
            n
            for n in (exe_name, "_internal", "Windows-Hinweise.txt", "LICENSE.txt", "DISCLAIMER.md", "THIRD-PARTY-NOTICES.txt")
            if (install_dir / n).exists()
        ]
        moves_in = []
        for item in sorted(new_root.iterdir()):
            if item.name == "backup.json":
                continue
            rel = str(item.relative_to(paths["staging"]))
            target = exe_name if item.suffix.lower() == ".exe" and item.name.lower() == "onthespot.exe" else item.name
            moves_in.append([rel, target])
        start = str(install_dir / exe_name)
        restore_start = start
    else:  # mac-app
        app = Path(runtime["app_path"])
        install_dir = app.parent
        _check_writable(install_dir)
        apps = [p.name for p in paths["staging"].iterdir() if p.suffix == ".app" and (p / "Contents").is_dir()]
        if len(apps) != 1:
            raise UpdateError("The update does not contain OnTheSpot.app.")
        moves_out = [app.name]
        moves_in = [[apps[0], app.name]]
        start = str(app)
        restore_start = start

    plan = {
        "kind": kind,
        "source": source,
        "from_version": current,
        "to_version": target_version,
        "install_dir": str(install_dir),
        "staging": str(paths["staging"]),
        "backup": str(paths["backup"]),
        "moves_out": moves_out,
        "moves_in": moves_in,
        "start": start,
        "restore_start": restore_start,
        "result": str(paths["result"]),
        "log": str(paths["log"]),
        "pids": _pids_to_wait_for(kind),
        "port": int(os.environ.get("ONTHESPOT_PORT") or 6767),
        "created": time.time(),
    }
    paths["plan"].write_text(json.dumps(plan, indent=2), encoding="utf-8")
    if source == "upload":
        discard_upload()
    paths["result"].unlink(missing_ok=True)
    _log(paths["log"], f"Prepared {source} {current} -> {target_version} ({kind})")
    return plan


def start_apply(source: str, allow_downgrade: bool, on_ready) -> None:
    """Prepare in the background (the UI shows the progress); then hand the
    plan to ``on_ready``, which shuts OnTheSpot down and starts the helper."""
    global last_error
    with _progress_lock:
        if _progress.get("active"):
            raise UpdateError("An update is already being prepared.")
        _progress.update({"active": True, "step": "checking", "done": 0, "total": 0, "started": time.time(), "source": source})
    last_error = ""

    def run() -> None:
        global last_error
        try:
            plan = prepare(source, allow_downgrade)
            _set_progress(step="closing")
            on_ready(plan)
        except Exception as exc:
            message = str(exc) if isinstance(exc, UpdateError) else f"Preparing the update failed: {exc}"
            last_error = message
            _log(_paths()["log"], f"Update not started: {message}")
            if isinstance(exc, UpdateError):
                logger.warning(message)
            else:
                logger.exception("Preparing the update failed")
            _set_progress(active=False, step="failed")

    threading.Thread(target=run, daemon=True, name="ots-update-prepare").start()


def read_log(max_lines: int = 300) -> str:
    try:
        lines = _paths()["log"].read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join(lines[-max_lines:])


def _pids_to_wait_for(kind: str) -> list[int]:
    pids = [os.getpid()]
    if kind == "windows-onefile":
        # The single-file exe runs as a small launcher process (which holds the
        # .exe open) plus the Python process; wait for both.
        parent = _parent_pid()
        if parent and parent != os.getpid():
            pids.append(parent)
    return pids


def _parent_pid() -> int:
    """Parent process id. On Windows read via the Toolhelp snapshot: Python's
    os.getppid() uses an API that some environments (e.g. Wine) lack and that
    aborts the whole process there."""
    if sys.platform != "win32":
        return os.getppid()
    try:
        from ctypes import wintypes

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", ctypes.c_wchar * 260),
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        snapshot = kernel32.CreateToolhelp32Snapshot(0x00000002, 0)  # TH32CS_SNAPPROCESS
        if not snapshot or snapshot == wintypes.HANDLE(-1).value:
            return 0
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            me = os.getpid()
            ok = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
            while ok:
                if entry.th32ProcessID == me:
                    return int(entry.th32ParentProcessID)
                ok = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
        finally:
            kernel32.CloseHandle(snapshot)
    except Exception:
        logger.debug("Could not read the parent process id", exc_info=True)
    return 0


def _log(path: Path | str, message: str) -> None:
    try:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(time.strftime("[%Y-%m-%d %H:%M:%S] ") + message + "\n")
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Starting the helper (called right before the process exits)


def _clean_env() -> dict[str, str]:
    env = dict(os.environ)
    meipass = getattr(sys, "_MEIPASS", "")
    for key in list(env):
        if key.startswith("_PYI_") or key.startswith("_MEIPASS") or key in ("FFMPEG_PATH", "ONTHESPOT_WEBUI_DIST", "ONTHESPOT_UPDATE_HELPER"):
            env.pop(key, None)
    if meipass and env.get("PATH"):
        env["PATH"] = os.pathsep.join(p for p in env["PATH"].split(os.pathsep) if meipass.lower() not in p.lower())
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


def launch_helper() -> None:
    """Start the helper for the prepared plan. It waits for this process to end."""
    paths = _paths()
    plan = json.loads(paths["plan"].read_text(encoding="utf-8"))
    marker = {"from": plan["from_version"], "to": plan["to_version"], "time": time.time(), "source": plan["source"]}
    paths["marker"].write_text(json.dumps(marker), encoding="utf-8")
    kind = plan["kind"]
    if kind == "mac-app":
        script = paths["base"] / "apply-update.sh"
        script.write_text(_mac_script(plan), encoding="utf-8")
        os.chmod(script, 0o755)
        subprocess.Popen(
            ["/bin/bash", str(script)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
        _log(plan["log"], "Started macOS helper")
        return

    # Windows: a visible update window (cmd script) shows every step, like
    # the script on macOS. Should Windows refuse to open it, fall back to a
    # copy of the current program as the (invisible) helper.
    _remove_old_helpers()
    if sys.platform == "win32" and os.environ.get("ONTHESPOT_UPDATE_EXE_HELPER") != "1":
        _set_progress(step="helper")
        try:
            _launch_windows_script(plan, paths)
            return
        except Exception as exc:
            _log(plan["log"], f"The update window could not be opened ({exc}); using a copy of the program instead")

    # The fallback: run a copy of the current program as the helper, so the
    # files that are about to be replaced are not in use. Each run gets its
    # own folder: the copy from the last update may still be closing.
    helper_dir = paths["helper"]
    helper_dir.mkdir(parents=True, exist_ok=True)
    exe = Path(sys.executable)
    _set_progress(step="helper")
    started = time.time()
    if kind == "windows-onedir":
        # The helper only needs Python itself: the program file plus the files
        # directly in _internal (DLLs, .pyd, base_library.zip, ~30 MB) – not the
        # ~200 MB of packages and data below it.
        _copy_file(exe, helper_dir / exe.name)
        internal = helper_dir / "_internal"
        internal.mkdir(exist_ok=True)
        for item in (exe.parent / "_internal").iterdir():
            if item.is_file():
                _copy_file(item, internal / item.name)
        helper_exe = helper_dir / exe.name
    else:
        helper_exe = helper_dir / "OnTheSpot-updater.exe"
        _copy_file(exe, helper_exe)
    env = _clean_env()
    env["ONTHESPOT_UPDATE_HELPER"] = str(paths["plan"])
    flags = 0
    if sys.platform == "win32":
        # Own console without a window: the helper survives when the console
        # window of the old OnTheSpot closes, and stays invisible.
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    subprocess.Popen(
        [str(helper_exe), "--ots-apply-update", str(paths["plan"])],
        cwd=str(helper_dir),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=flags,
        close_fds=True,
    )
    _log(plan["log"], f"Started Windows helper {helper_exe} (prepared in {time.time() - started:.1f}s)")


def _copy_file(source, destination, *, follow_symlinks: bool = True) -> str:
    """Plain byte copy. shutil.copy2 uses the Windows CopyFile2 API, which is
    missing in some environments (Wine) and then aborts the whole process."""
    with open(source, "rb") as src, open(destination, "wb") as dst:
        shutil.copyfileobj(src, dst, 1024 * 1024)
    try:
        shutil.copystat(source, destination)
    except OSError:
        pass
    return str(destination)


def _move(source: Path, destination: Path) -> None:
    """Rename when possible (same drive), otherwise copy and delete."""
    try:
        os.replace(source, destination)
        return
    except OSError:
        if not Path(source).exists():
            raise
    if Path(source).is_dir():
        shutil.copytree(source, destination, copy_function=_copy_file, symlinks=True)
        shutil.rmtree(source)
    else:
        _copy_file(source, destination)
        os.remove(source)


def _remove_old_helpers() -> None:
    for folder in update_dir().glob("helper*"):
        shutil.rmtree(folder, ignore_errors=True)


last_error = ""


def abort_prepared(reason: str) -> None:
    """Undo :func:`prepare` when the helper could not be started."""
    global last_error
    last_error = reason
    paths = _paths()
    try:
        plan = json.loads(paths["plan"].read_text(encoding="utf-8"))
    except Exception:
        plan = {}
    if plan.get("source") == "backup" and paths["staging"].is_dir() and not paths["backup"].exists():
        os.replace(paths["staging"], paths["backup"])
    else:
        shutil.rmtree(paths["staging"], ignore_errors=True)
    paths["marker"].unlink(missing_ok=True)
    paths["plan"].unlink(missing_ok=True)
    _log(paths["log"], f"Update not started: {reason}")
    _set_progress(active=False, step="failed")


def _sh(value: str) -> str:
    return "'" + str(value).replace("'", "'\"'\"'") + "'"


def _mac_script(plan: dict[str, Any]) -> str:
    install = Path(plan["install_dir"])
    app_name = plan["moves_out"][0]
    app = install / app_name
    staged = Path(plan["staging"]) / plan["moves_in"][0][0]
    backup = Path(plan["backup"])
    pids = " ".join(str(p) for p in plan["pids"])
    meta = json.dumps({"version": plan["from_version"], "kind": plan["kind"], "saved_at": time.time()})
    ok = json.dumps({"ok": True, "from": plan["from_version"], "to": plan["to_version"], "source": plan["source"]})
    failed = json.dumps({"ok": False, "from": plan["from_version"], "to": plan["to_version"], "source": plan["source"]})
    if plan["source"] == "backup":
        keep_backup = f'rm -rf "$BACKUP"; mv {_sh(plan["staging"])} "$BACKUP"'
    else:
        keep_backup = 'rm -rf "$BACKUP"; [ -d "$OLD_BACKUP" ] && mv "$OLD_BACKUP" "$BACKUP"'
    return f"""#!/bin/bash
# OnTheSpot update helper (written by OnTheSpot {plan['from_version']}).
LOG={_sh(plan['log'])}
log() {{ echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" >> "$LOG"; }}
APP={_sh(app)}
NAME={_sh(app_name)}
STAGED={_sh(staged)}
BACKUP={_sh(backup)}
RESULT={_sh(plan['result'])}
log "Helper waiting for OnTheSpot to close"
for pid in {pids}; do
  n=0
  while kill -0 "$pid" 2>/dev/null && [ $n -lt 240 ]; do sleep 0.5; n=$((n+1)); done
done
sleep 2
OLD_BACKUP="$BACKUP.old"
rm -rf "$OLD_BACKUP"
[ -d "$BACKUP" ] && mv "$BACKUP" "$OLD_BACKUP"
mkdir -p "$BACKUP"
if mv "$APP" "$BACKUP/$NAME"; then
  if mv "$STAGED" "$APP"; then
    echo {_sh(meta)} > "$BACKUP/backup.json"
    rm -rf "$OLD_BACKUP"
    xattr -dr com.apple.quarantine "$APP" 2>/dev/null
    echo {_sh(ok)} > "$RESULT"
    log "Installed {plan['to_version']}; kept {plan['from_version']} as backup"
  else
    log "Could not move the new version into place; restoring"
    mv "$BACKUP/$NAME" "$APP"
    {keep_backup}
    echo {_sh(failed)} > "$RESULT"
  fi
else
  log "Could not move the running version aside; nothing changed"
  {keep_backup}
  echo {_sh(failed)} > "$RESULT"
fi
rm -rf {_sh(plan['staging'])}
open "$APP" || log "Could not start $APP"
"""


# ---------------------------------------------------------------------------
# The Windows update window (a cmd script, like the shell script on macOS)
#
# It runs in its own visible console window, so the user sees every step even
# after OnTheSpot and its console are gone. Only Windows' own tools are used
# (cmd, move, robocopy, tasklist, netstat) – no copy of the program is needed.
# The script itself is plain ASCII; every path and value comes in through
# environment variables, so names with umlauts, spaces or brackets are safe.

WINDOWS_UPDATE_SCRIPT = r'''@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul 2>&1
title OnTheSpot update
echo.
echo  OnTheSpot update: %OTS_FROM% to %OTS_TO%
echo  ==================================================
echo  Please keep this window open. It closes by itself
echo  as soon as OnTheSpot is running again.
echo.
call :log "Update window started: %OTS_FROM% to %OTS_TO% (%OTS_KIND%)"
if not defined OTS_START_WAIT set "OTS_START_WAIT=90"

<nul set /p "= [1/4] Waiting for OnTheSpot to close ... "
for %%P in (%OTS_PIDS%) do call :wait_pid %%P
call :wait_port_free
ping -n 3 127.0.0.1 >nul
echo done
call :log "OnTheSpot has closed"

<nul set /p "= [2/4] Keeping %OTS_FROM% as backup ... "
if exist "%OTS_BACKUP%.old\" rmdir /s /q "%OTS_BACKUP%.old"
if exist "%OTS_BACKUP%\" move "%OTS_BACKUP%" "%OTS_BACKUP%.old" >nul 2>&1
if exist "%OTS_BACKUP%\" rmdir /s /q "%OTS_BACKUP%"
mkdir "%OTS_BACKUP%" >nul 2>&1
set "FAILED="
for /L %%i in (1,1,%OTS_OUT_COUNT%) do call :move_out %%i
if defined FAILED goto failed
echo done

<nul set /p "= [3/4] Installing %OTS_TO% ... "
for /L %%i in (1,1,%OTS_IN_COUNT%) do call :move_in %%i
if defined FAILED goto failed
>"%OTS_BACKUP%\backup.json" echo %OTS_BACKUP_META%
if exist "%OTS_BACKUP%.old\" rmdir /s /q "%OTS_BACKUP%.old"
if exist "%OTS_STAGING%\" rmdir /s /q "%OTS_STAGING%"
>"%OTS_RESULT%" echo %OTS_RESULT_OK%
echo done
call :log "Installed %OTS_TO%; kept %OTS_FROM% as backup"
set "TARGET=%OTS_START%"
set "OUTCOME=ok"
goto start_program

:failed
echo FAILED
echo.
call :say " %FAILED%"
call :log "Update failed: %FAILED% Restoring the previous files."
<nul set /p "= Putting %OTS_FROM% back ... "
for /L %%i in (%OTS_IN_COUNT%,-1,1) do call :undo_in %%i
for /L %%i in (%OTS_OUT_COUNT%,-1,1) do call :undo_out %%i
if exist "%OTS_BACKUP%\" rmdir /s /q "%OTS_BACKUP%"
if /I "%OTS_SOURCE%"=="backup" goto failed_keep_staging
if exist "%OTS_BACKUP%.old\" move "%OTS_BACKUP%.old" "%OTS_BACKUP%" >nul 2>&1
goto failed_cleanup
:failed_keep_staging
if exist "%OTS_STAGING%\" move "%OTS_STAGING%" "%OTS_BACKUP%" >nul 2>&1
:failed_cleanup
if exist "%OTS_STAGING%\" rmdir /s /q "%OTS_STAGING%"
>"%OTS_RESULT%" echo %OTS_RESULT_FAIL%
echo done
set "TARGET=%OTS_RESTORE_START%"
set "OUTCOME=failed"

:start_program
<nul set /p "= [4/4] Starting OnTheSpot ... "
if not exist "%TARGET%" goto start_failed
start "" /D "%OTS_INSTALL%" "%TARGET%"
if errorlevel 1 goto start_failed
call :wait_port_open
if errorlevel 1 goto start_slow
echo running
call :log "Started the program: %TARGET%"
if "%OUTCOME%"=="failed" goto end_failed
echo.
echo  Update finished - OnTheSpot %OTS_TO% is running.
echo  This window closes in a few seconds.
ping -n 6 127.0.0.1 >nul
exit /b 0

:start_slow
echo still starting
call :log "Started the program: %TARGET% (not answering yet)"
if "%OUTCOME%"=="failed" goto end_failed
echo.
echo  The new files are in place. OnTheSpot is still starting - the first
echo  start can take a while when Windows Defender checks the new program.
echo  This window closes in 20 seconds.
ping -n 21 127.0.0.1 >nul
exit /b 0

:start_failed
echo FAILED
call :log "Could not start the program: %TARGET% - start it by hand"
echo.
echo  OnTheSpot could not be started. Please start it by hand:
call :say " %TARGET%"
goto end_pause

:end_failed
echo.
echo  The update could not be installed; OnTheSpot %OTS_FROM% was put back.
echo  Details are in the update log:
call :say " %OTS_LOG%"

:end_pause
echo.
echo  Press any key to close this window.
pause >nul
exit /b 1

rem ---------------------------------------------------------------- helpers

:wait_pid
set /a WAITED=0
:wait_pid_loop
tasklist /FO CSV /NH 2>nul | find """%~1""" >nul
if errorlevel 1 exit /b 0
set /a WAITED+=1
if %WAITED% GEQ 120 exit /b 0
ping -n 2 127.0.0.1 >nul
goto wait_pid_loop

:port_listening
netstat -an -p TCP 2>nul | find ":%OTS_PORT% " | find "0.0.0.0:0" >nul
if errorlevel 1 exit /b 1
exit /b 0

:wait_port_free
set /a WAITED=0
:wait_port_free_loop
call :port_listening
if errorlevel 1 exit /b 0
set /a WAITED+=1
if %WAITED% GEQ 60 exit /b 0
ping -n 2 127.0.0.1 >nul
goto wait_port_free_loop

:wait_port_open
set /a WAITED=0
:wait_port_open_loop
call :port_listening
if not errorlevel 1 exit /b 0
set /a WAITED+=1
if %WAITED% GEQ %OTS_START_WAIT% exit /b 1
ping -n 3 127.0.0.1 >nul
goto wait_port_open_loop

:move_out
if defined FAILED exit /b 0
call set "ITEM=%%OTS_OUT_%1%%"
if not exist "%OTS_INSTALL%\%ITEM%" exit /b 0
call :move_item "%OTS_INSTALL%\%ITEM%" "%OTS_BACKUP%\%ITEM%"
if errorlevel 1 goto move_out_failed
set "MOVED_OUT_%1=1"
exit /b 0
:move_out_failed
set "FAILED=Could not move the running version aside - a file is still in use."
call :log "Could not move aside: %ITEM%"
exit /b 0

:move_in
if defined FAILED exit /b 0
call set "SRC=%%OTS_IN_%1_SRC%%"
call set "DST=%%OTS_IN_%1_DST%%"
if exist "%OTS_INSTALL%\%DST%\" goto move_in_failed
call :move_item "%OTS_STAGING%\%SRC%" "%OTS_INSTALL%\%DST%"
if errorlevel 1 goto move_in_failed
set "MOVED_IN_%1=1"
exit /b 0
:move_in_failed
set "FAILED=Could not move the new version into place."
call :log "Could not install: %DST%"
exit /b 0

:undo_in
if not defined MOVED_IN_%1 exit /b 0
call set "SRC=%%OTS_IN_%1_SRC%%"
call set "DST=%%OTS_IN_%1_DST%%"
for %%D in ("%OTS_STAGING%\%SRC%") do if not exist "%%~dpD" mkdir "%%~dpD" >nul 2>&1
call :move_item "%OTS_INSTALL%\%DST%" "%OTS_STAGING%\%SRC%"
if errorlevel 1 call :log "Could not remove: %DST%"
exit /b 0

:undo_out
if not defined MOVED_OUT_%1 exit /b 0
call set "ITEM=%%OTS_OUT_%1%%"
call :move_item "%OTS_BACKUP%\%ITEM%" "%OTS_INSTALL%\%ITEM%"
if errorlevel 1 call :log "Could not restore: %ITEM%"
exit /b 0

:move_item
rem Rename (same drive) or copy+delete (other drive); retry while Windows
rem Defender, OneDrive or the old program still hold a file.
set /a TRIES=0
:move_item_again
if exist "%~1\" if exist "%~2" goto move_item_copy
move /Y "%~1" "%~2" >nul 2>&1
if not exist "%~1" exit /b 0
if not exist "%~1\" goto move_item_retry
:move_item_copy
robocopy "%~1" "%~2" /E /MOVE /R:1 /W:1 /NFL /NDL /NJH /NJS /NP >nul 2>&1
if exist "%~1\" rmdir "%~1" >nul 2>&1
if not exist "%~1" exit /b 0
:move_item_retry
set /a TRIES+=1
if %TRIES% GEQ 20 exit /b 1
if %TRIES%==1 call :log "A file is still in use - retrying for up to 40 seconds"
ping -n 2 127.0.0.1 >nul
goto move_item_again

:say
set "OTS_TEXT=%~1"
setlocal EnableDelayedExpansion
echo !OTS_TEXT!
endlocal
exit /b 0

:log
set "OTS_TEXT=%~1"
setlocal EnableDelayedExpansion
>>"!OTS_LOG!" echo [%date% %time:~0,8%] !OTS_TEXT!
endlocal
exit /b 0
'''


def _win_path(value: Any) -> str:
    return str(value).replace("/", "\\")


def windows_script_env(plan: dict[str, Any]) -> dict[str, str]:
    """Everything the Windows update window needs, as environment variables."""
    env = {
        "OTS_KIND": str(plan["kind"]),
        "OTS_FROM": str(plan["from_version"]),
        "OTS_TO": str(plan["to_version"]),
        "OTS_SOURCE": str(plan["source"]),
        "OTS_LOG": _win_path(plan["log"]),
        "OTS_INSTALL": _win_path(plan["install_dir"]).rstrip("\\"),
        "OTS_STAGING": _win_path(plan["staging"]),
        "OTS_BACKUP": _win_path(plan["backup"]),
        "OTS_RESULT": _win_path(plan["result"]),
        "OTS_START": _win_path(plan["start"]),
        "OTS_RESTORE_START": _win_path(plan["restore_start"]),
        "OTS_PIDS": " ".join(str(int(pid)) for pid in plan.get("pids", [])),
        "OTS_PORT": str(int(plan.get("port") or 6767)),
        "OTS_OUT_COUNT": str(len(plan["moves_out"])),
        "OTS_IN_COUNT": str(len(plan["moves_in"])),
        "OTS_BACKUP_META": json.dumps({"version": plan["from_version"], "kind": plan["kind"], "saved_at": time.time()}),
        "OTS_RESULT_OK": json.dumps({"ok": True, "from": plan["from_version"], "to": plan["to_version"], "source": plan["source"]}),
        "OTS_RESULT_FAIL": json.dumps({"ok": False, "from": plan["from_version"], "to": plan["to_version"], "source": plan["source"]}),
    }
    for index, name in enumerate(plan["moves_out"], start=1):
        env[f"OTS_OUT_{index}"] = _win_path(name)
    for index, (rel, target) in enumerate(plan["moves_in"], start=1):
        env[f"OTS_IN_{index}_SRC"] = _win_path(rel)
        env[f"OTS_IN_{index}_DST"] = _win_path(target)
    return env


def write_windows_script(path: Path) -> Path:
    with open(path, "w", encoding="ascii", newline="\r\n") as handle:
        handle.write(WINDOWS_UPDATE_SCRIPT)
    return path


def _launch_windows_script(plan: dict[str, Any], paths: dict[str, Path]) -> None:
    """Open the update window. Raises when Windows refuses to start it."""
    script = write_windows_script(paths["base"] / "apply-update.cmd")
    env = _clean_env()
    env.update(windows_script_env(plan))
    comspec = os.environ.get("ComSpec") or os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "cmd.exe")
    # cmd strips the outer pair of quotes: ""C:\path with spaces\apply-update.cmd""
    command = f'"{comspec}" /d /c ""{script}""'
    new_console = getattr(subprocess, "CREATE_NEW_CONSOLE", 0x00000010)
    # Leave any job object of the old process (some terminals close all of
    # their processes together); not every job allows that, so retry without.
    breakaway = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0x01000000)
    error: Exception | None = None
    for flags in (new_console | breakaway, new_console):
        try:
            subprocess.Popen(command, cwd=str(paths["base"]), env=env, creationflags=flags, close_fds=True)
            _log(plan["log"], "Opened the update window")
            return
        except OSError as exc:
            error = exc
    raise error or OSError("cmd.exe could not be started")


# ---------------------------------------------------------------------------
# The older Windows helper (a copy of the program; used if the update window
# cannot be opened)


def _wait_for_pid(pid: int, timeout: float) -> None:
    if sys.platform != "win32":
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                os.kill(pid, 0)
            except OSError:
                return
            time.sleep(0.3)
        return
    from ctypes import wintypes

    synchronize = 0x00100000
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel32.OpenProcess(synchronize, False, int(pid))
    if not handle:
        return  # already gone
    try:
        kernel32.WaitForSingleObject(handle, int(timeout * 1000))
    finally:
        kernel32.CloseHandle(handle)


def _retry(action, what: str, log_path: str, attempts: int = 20) -> None:
    for attempt in range(attempts):
        try:
            action()
            return
        except OSError as exc:
            if attempt == attempts - 1:
                raise
            if attempt in (0, 5, 10):
                _log(log_path, f"{what} failed ({exc}); retrying")
            time.sleep(0.5)


def apply_plan(plan_path: str, start_program: bool = True) -> dict[str, Any]:
    """Swap the program files according to the plan. Used by the Windows helper
    (and by the tests on any platform)."""
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    log = plan["log"]
    install = Path(plan["install_dir"])
    staging = Path(plan["staging"])
    backup = Path(plan["backup"])
    _log(log, f"Helper started: {plan['from_version']} -> {plan['to_version']} ({plan['kind']})")
    for pid in plan.get("pids", []):
        _wait_for_pid(int(pid), 120)
    time.sleep(1.0)

    old_backup = backup.with_name(backup.name + ".old")
    shutil.rmtree(old_backup, ignore_errors=True)
    if backup.exists():
        os.replace(backup, old_backup)
    backup.mkdir(parents=True)

    moved_out: list[str] = []
    moved_in: list[list[str]] = []
    ok = False
    try:
        for name in plan["moves_out"]:
            source = install / name
            if source.exists():
                _retry(lambda s=source, n=name: _move(s, backup / n), f"Moving {name} aside", log)
                moved_out.append(name)
        for rel, target in plan["moves_in"]:
            destination = install / target
            _retry(lambda r=rel, d=destination: _move(staging / r, d), f"Installing {target}", log)
            moved_in.append([rel, target])
        (backup / "backup.json").write_text(
            json.dumps({"version": plan["from_version"], "kind": plan["kind"], "saved_at": time.time()}),
            encoding="utf-8",
        )
        shutil.rmtree(old_backup, ignore_errors=True)
        ok = True
        _log(log, f"Installed {plan['to_version']}; kept {plan['from_version']} as backup")
    except Exception as exc:  # put everything back the way it was
        _log(log, f"Update failed: {exc}; restoring the previous files")
        for rel, target in reversed(moved_in):
            try:
                (staging / rel).parent.mkdir(parents=True, exist_ok=True)
                _move(install / target, staging / rel)
            except Exception as undo_exc:
                _log(log, f"Could not remove {target}: {undo_exc}")
        for name in reversed(moved_out):
            try:
                _move(backup / name, install / name)
            except Exception as undo_exc:
                _log(log, f"Could not restore {name}: {undo_exc}")
        shutil.rmtree(backup, ignore_errors=True)
        if plan["source"] == "backup" and staging.exists():
            os.replace(staging, backup)  # keep the version that could not be restored
        elif old_backup.exists():
            os.replace(old_backup, backup)

    shutil.rmtree(staging, ignore_errors=True)
    result = {"ok": ok, "from": plan["from_version"], "to": plan["to_version"], "source": plan["source"]}
    Path(plan["result"]).write_text(json.dumps(result), encoding="utf-8")
    if start_program:
        target = plan["start"] if ok else plan["restore_start"]
        _start_program(target, install, log, int(plan.get("port") or 6767))
    return result


def _port_open(port: int) -> bool:
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def _start_program(target: str, cwd: Path, log: str, port: int = 6767) -> None:
    """Start OnTheSpot in its own console window, like a double-click."""
    env = _clean_env()
    env.pop("ONTHESPOT_UPDATE_HELPER", None)
    attempts = [subprocess.CREATE_NEW_CONSOLE, 0] if sys.platform == "win32" else [0]
    for flags in attempts:
        try:
            process = subprocess.Popen([target], cwd=str(cwd), env=env, creationflags=flags, close_fds=True)
        except Exception as exc:
            _log(log, f"Could not start {target}: {exc}")
            continue
        # Wait until it answers. A program that cannot get a console window
        # (seen under Wine) ends instead; then start it without a window.
        deadline = time.time() + 180
        while time.time() < deadline:
            if _port_open(port):
                _log(log, f"Started {target}")
                return
            if process.poll() is not None:
                break
            time.sleep(1)
        if process.poll() is None:
            _log(log, f"Started {target} (not answering yet)")
            return
        _log(log, f"{target} ended right away (code {process.returncode}); trying again")
    _log(log, f"Could not start {target}; start it by hand")


# ---------------------------------------------------------------------------
# After the restart


def consume_restart_marker() -> dict[str, Any] | None:
    """Return the update that just happened (once), or None."""
    try:
        paths = _paths()
    except Exception:
        return None
    marker = paths["marker"]
    if not marker.is_file():
        return None
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
    except Exception:
        data = None
    marker.unlink(missing_ok=True)
    if not data or time.time() - float(data.get("time", 0)) > RESTART_MARKER_MAX_AGE:
        return None
    return data


def restart_marker_present() -> bool:
    try:
        marker = _paths()["marker"]
        if not marker.is_file():
            return False
        data = json.loads(marker.read_text(encoding="utf-8"))
        return time.time() - float(data.get("time", 0)) <= RESTART_MARKER_MAX_AGE
    except Exception:
        return False


def cleanup_after_start(delay: float = 15.0) -> None:
    """Remove the helper copy once it has finished (it may still be closing)."""

    def run() -> None:
        time.sleep(delay)
        try:
            _remove_old_helpers()
            script = _paths()["base"] / "apply-update.sh"
            script.unlink(missing_ok=True)
        except Exception:
            pass

    threading.Thread(target=run, daemon=True, name="ots-update-cleanup").start()
