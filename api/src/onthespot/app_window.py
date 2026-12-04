# Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
"""Show the OnTheSpot interface in its own window and close it again on quit.

The interface is a web page. Instead of a tab in the user's normal browser it
opens in an "app window" of a Chromium browser (Microsoft Edge, Google Chrome,
Brave, Chromium): ``--app=<url>`` gives a window without address bar and tabs.
It runs with its own browser profile in the OnTheSpot config folder, so it is a
separate browser process that does not touch the user's normal browser and that
OnTheSpot can close when it quits.

Without a Chromium browser (e.g. only Safari on a Mac), or with the setting
"Open in app window" switched off, the normal default browser is used; the page
then closes its own tab where the browser allows it.

The id of the window's browser process is kept in ``appwindow.json`` so that a
new OnTheSpot (after an update) can still close the window it inherited.
"""

from __future__ import annotations

import json
import logging
import os
import signal
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

logger = logging.getLogger("onthespot.app_window")

_STATE_FILE = "appwindow.json"
_process: subprocess.Popen | None = None  # the window, if this process opened it
_PROFILE_DIR = "appwindow-profile"
_BROWSER_NAMES = ("msedge", "chrome", "brave", "chromium", "google chrome", "microsoft edge", "brave browser")


def _config_dir() -> Path:
    from .otsconfig import config_dir

    return Path(config_dir())


def _setting_enabled() -> bool:
    try:
        from .otsconfig import config

        return bool(config.get("open_in_app_window", True))
    except Exception:
        return True


def find_browser() -> str | None:
    """Path of an installed Chromium browser that supports ``--app``."""
    override = os.environ.get("ONTHESPOT_APP_BROWSER")
    if override:
        return override if Path(override).exists() else None
    candidates: list[Path] = []
    if sys.platform == "win32":
        roots = [os.environ.get(k) for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA", "ProgramW6432")]
        relative = [
            r"Microsoft\Edge\Application\msedge.exe",
            r"Google\Chrome\Application\chrome.exe",
            r"BraveSoftware\Brave-Browser\Application\brave.exe",
            r"Chromium\Application\chrome.exe",
        ]
        for rel in relative:  # Edge first: it is part of every Windows 10/11
            for root in roots:
                if root:
                    candidates.append(Path(root) / rel)
    elif sys.platform == "darwin":
        apps = [
            ("Google Chrome.app", "Google Chrome"),
            ("Microsoft Edge.app", "Microsoft Edge"),
            ("Brave Browser.app", "Brave Browser"),
            ("Chromium.app", "Chromium"),
        ]
        for folder in (Path("/Applications"), Path.home() / "Applications"):
            for app, binary in apps:
                candidates.append(folder / app / "Contents" / "MacOS" / binary)
    else:
        for name in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge", "brave-browser"):
            from shutil import which

            found = which(name)
            if found:
                candidates.append(Path(found))
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


# ---------------------------------------------------------------------------
# Remembering the window's process


def _state_path() -> Path:
    return _config_dir() / _STATE_FILE


def _read_state() -> dict:
    try:
        return json.loads(_state_path().read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_state(data: dict) -> None:
    try:
        _state_path().write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        logger.debug("Could not save the app window state", exc_info=True)


def _clear_state() -> None:
    try:
        _state_path().unlink(missing_ok=True)
    except OSError:
        pass


def _process_name(pid: int) -> str:
    """Name of a running process, or "" if it is not running."""
    try:
        if sys.platform == "win32":
            result = subprocess.run(
                ["tasklist", "/FI", f"PID eq {int(pid)}", "/FO", "CSV", "/NH"],
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            for line in result.stdout.splitlines():
                fields = [field.strip('"') for field in line.strip().split('","')]
                if len(fields) > 1 and fields[1] == str(int(pid)):
                    return fields[0]
            return ""
        result = subprocess.run(["ps", "-p", str(int(pid)), "-o", "comm="], capture_output=True, text=True, timeout=10)
        return result.stdout.strip()
    except Exception:
        return ""


def _start_mark(pid: int) -> str:
    """When the process started – tells our window apart from an unrelated
    process that later got the same id (e.g. the user's own browser)."""
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.OpenProcess.restype = wintypes.HANDLE
            kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
            kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
            handle = kernel32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
            if not handle:
                return ""
            try:
                created, ended, kernel, user = (wintypes.FILETIME() for _ in range(4))
                if not kernel32.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(ended), ctypes.byref(kernel), ctypes.byref(user)):
                    return ""
                return str((created.dwHighDateTime << 32) | created.dwLowDateTime)
            finally:
                kernel32.CloseHandle(handle)
        result = subprocess.run(["ps", "-p", str(int(pid)), "-o", "lstart="], capture_output=True, text=True, timeout=10)
        return result.stdout.strip()
    except Exception:
        return ""


def _is_window_process(pid: int, mark: str) -> bool:
    if not pid or not mark:
        return False
    if _start_mark(pid) != mark:
        return False
    name = _process_name(pid).lower()
    return bool(name) and any(part in name for part in _BROWSER_NAMES)


def window_pid() -> int:
    """Process id of the app window if it is still open, else 0."""
    state = _read_state()
    pid = int(state.get("pid") or 0)
    if pid and _is_window_process(pid, str(state.get("mark") or "")):
        return pid
    return 0


# ---------------------------------------------------------------------------
# Opening


def open_ui(url: str) -> str:
    """Open the interface. Returns "app" (own window) or "tab" (default browser)."""
    if os.environ.get("ONTHESPOT_NO_BROWSER") == "1":
        return "none"
    browser = find_browser() if _setting_enabled() else None
    if not browser:
        webbrowser.open(url)
        return "tab"
    profile = _config_dir() / _PROFILE_DIR
    profile.mkdir(parents=True, exist_ok=True)
    args = [
        browser,
        f"--app={url}",
        f"--user-data-dir={profile}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-sync",
        # Keep the window's browser light so it does not compete with the
        # account logins at start: no extensions, no background downloads.
        "--disable-extensions",
        "--disable-component-update",
        "--disable-background-networking",
        "--disable-default-apps",
        "--no-pings",
        "--disable-features=Translate",
        "--window-size=1440,920",
    ]
    kwargs: dict = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "close_fds": True}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True  # survives closing the Terminal window
    global _process
    existing = window_pid()
    try:
        process = subprocess.Popen(args, **kwargs)
    except Exception:
        logger.warning("Could not open the app window with %s; using the default browser", browser, exc_info=True)
        webbrowser.open(url)
        return "tab"
    if not existing:
        _process = process
        # With the profile already open, the new process only hands the request
        # to the running one and ends; keep the id of the one that stays.
        _write_state({"pid": process.pid, "mark": _start_mark(process.pid), "browser": browser, "started": time.time()})
    logger.info("Opened the interface in an app window (%s)", Path(browser).name)
    return "app"


# ---------------------------------------------------------------------------
# Closing


def close(timeout: float = 4.0) -> bool:
    """Close the app window if one is open. Returns True if one was closed."""
    pid = window_pid()
    if not pid:
        _clear_state()
        return False
    logger.info("Closing the app window (pid %s)", pid)
    try:
        if sys.platform == "win32":
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            # Without /F Windows asks the window to close, like clicking its X.
            subprocess.run(["taskkill", "/PID", str(pid), "/T"], capture_output=True, timeout=10, creationflags=flags)
            if not _wait_gone(pid, timeout):
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=10, creationflags=flags)
        else:
            # Chromium shuts down cleanly on SIGTERM (on a Mac it would otherwise
            # keep running without a window after window.close()).
            os.kill(pid, signal.SIGTERM)
            if not _wait_gone(pid, timeout):
                os.kill(pid, signal.SIGKILL)
    except Exception:
        logger.debug("Closing the app window failed", exc_info=True)
    _clear_state()
    return True


def _wait_gone(pid: int, timeout: float) -> bool:
    deadline = time.time() + timeout
    own = _process if _process is not None and _process.pid == pid else None
    while time.time() < deadline:
        if own is not None:
            # Our own child: reap it, or it would linger as a zombie.
            if own.poll() is not None:
                return True
        elif not _process_name(pid) or _is_zombie(pid):
            return True
        time.sleep(0.3)
    return False


def _is_zombie(pid: int) -> bool:
    if sys.platform == "win32":
        return False
    try:
        result = subprocess.run(["ps", "-p", str(int(pid)), "-o", "stat="], capture_output=True, text=True, timeout=10)
        return result.stdout.strip().startswith("Z")
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Closing the console / Terminal window


_handler_refs: list = []


def _on_console_closed() -> None:
    """The console or Terminal window running OnTheSpot is being closed."""
    try:
        from . import queue_store

        queue_store.save()
    except Exception:
        pass
    close(timeout=2)


def install_close_handlers() -> None:
    """Close the app window too when the console/Terminal window is closed."""
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            handler_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)

            def handler(event: int) -> bool:
                # 2 = window closed, 5 = log off, 6 = shut down. Ctrl+C (0) is
                # left to the server, which closes the window when it stops.
                if event in (2, 5, 6):
                    _on_console_closed()
                return False

            callback = handler_type(handler)
            _handler_refs.append(callback)  # keep it alive
            ctypes.windll.kernel32.SetConsoleCtrlHandler(callback, True)
        elif hasattr(signal, "SIGHUP"):

            def on_hangup(signum, frame):  # Terminal window closed
                _on_console_closed()
                os._exit(0)

            signal.signal(signal.SIGHUP, on_hangup)
    except Exception:
        logger.debug("Could not install the console close handler", exc_info=True)
