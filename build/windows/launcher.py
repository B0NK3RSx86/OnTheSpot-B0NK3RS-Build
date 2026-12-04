"""Windows launcher for the OnTheSpot web app (FastAPI + bundled React UI)."""
import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")

HOST = os.environ.get("ONTHESPOT_HOST", "127.0.0.1")
PORT = int(os.environ.get("ONTHESPOT_PORT", "6767"))
URL = f"http://{'127.0.0.1' if HOST in ('0.0.0.0', '::') else HOST}:{PORT}"


def base_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def port_in_use() -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", PORT)) == 0


def open_browser_when_ready(after_update: bool = False) -> None:
    for _ in range(240):
        if port_in_use():
            if after_update:
                # The tab that started the update reloads itself; only open a
                # new one if no browser has come back after a while.
                try:
                    from onthespot.main import client_seen

                    if client_seen.wait(20):
                        return
                except Exception:
                    pass
            open_ui()
            return
        time.sleep(0.5)


def open_ui() -> None:
    """Own app window (Edge/Chrome) if possible, else the default browser."""
    try:
        from onthespot.app_window import open_ui as open_window

        open_window(URL)
    except Exception:
        webbrowser.open(URL)


def restarted_by_update() -> bool:
    try:
        from onthespot.local_update import restart_marker_present

        return restart_marker_present()
    except Exception:
        return False


def main() -> None:
    # Helper mode of "Update from file" (fallback when the update window cannot open).
    if len(sys.argv) >= 3 and sys.argv[1] == "--ots-apply-update":
        from onthespot.local_update import apply_plan

        apply_plan(sys.argv[2])
        return

    root = base_dir()
    exe_dir = Path(sys.executable).resolve().parent
    for candidate in (exe_dir / "ffmpeg.exe", root / "ffmpeg" / "ffmpeg.exe"):
        if candidate.is_file() and not os.environ.get("FFMPEG_PATH"):
            os.environ["FFMPEG_PATH"] = str(candidate)
            os.environ["PATH"] = str(candidate.parent) + os.pathsep + os.environ.get("PATH", "")
            break
    os.environ.setdefault("ONTHESPOT_WEBUI_DIST", str(root / "ui" / "dist"))

    if port_in_use():
        print(f"OnTheSpot is already running on {URL} - opening browser.")
        open_ui()
        return

    print(f"Starting OnTheSpot on {URL} ...")
    print("Close this window to stop OnTheSpot.")
    if os.environ.get("ONTHESPOT_NO_BROWSER") != "1":
        threading.Thread(target=open_browser_when_ready, args=(restarted_by_update(),), daemon=True).start()

    try:
        from onthespot.app_window import install_close_handlers

        install_close_handlers()  # closing this window also closes the app window
    except Exception:
        pass

    import uvicorn
    from onthespot.main import app

    uvicorn.run(app, host=HOST, port=PORT, log_level="info")


if __name__ == "__main__":
    main()
