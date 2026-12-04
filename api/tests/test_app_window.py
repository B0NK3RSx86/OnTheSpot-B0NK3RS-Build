# Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
"""The app window: opening with a Chromium browser, remembering and closing it."""

import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(tempfile.mkdtemp(prefix="ots-app-window-"))
os.environ.setdefault("ONTHESPOTDIR", str(ROOT / "config"))

from onthespot import app_window as aw  # noqa: E402


@unittest.skipIf(sys.platform == "win32", "uses POSIX tools")
class AppWindowTests(unittest.TestCase):
    def setUp(self):
        aw._clear_state()
        aw._process = None
        os.environ.pop("ONTHESPOT_APP_BROWSER", None)
        os.environ.pop("ONTHESPOT_NO_BROWSER", None)

    def test_falls_back_to_default_browser_without_chromium(self):
        with mock.patch.object(aw, "find_browser", return_value=None), mock.patch.object(aw.webbrowser, "open") as opened:
            self.assertEqual(aw.open_ui("http://127.0.0.1:6767"), "tab")
        opened.assert_called_once()

    def test_setting_off_uses_default_browser(self):
        with mock.patch.object(aw, "_setting_enabled", return_value=False), mock.patch.object(
            aw, "find_browser", return_value="/bin/true"
        ), mock.patch.object(aw.webbrowser, "open") as opened:
            self.assertEqual(aw.open_ui("http://x"), "tab")
        opened.assert_called_once()

    def test_opens_app_window_with_own_profile_and_closes_it(self):
        fake = ROOT / "chrome"
        fake.write_text("#!/bin/sh\necho \"$@\" > \"$(dirname \"$0\")/args.txt\"\nexec sleep 30\n")
        fake.chmod(0o755)
        os.environ["ONTHESPOT_APP_BROWSER"] = str(fake)
        with mock.patch.object(aw, "_BROWSER_NAMES", aw._BROWSER_NAMES + ("sleep", "chrome", "sh")):
            self.assertEqual(aw.open_ui("http://127.0.0.1:6767"), "app")
            time.sleep(0.5)
            args = (ROOT / "args.txt").read_text()
            self.assertIn("--app=http://127.0.0.1:6767", args)
            self.assertIn("--user-data-dir=", args)
            pid = aw.window_pid()
            self.assertTrue(pid)
            self.assertTrue(aw.close(timeout=3))
            self.assertFalse(aw.window_pid())
        self.assertFalse(aw._state_path().exists())

    def test_reused_process_id_is_not_closed(self):
        other = subprocess.Popen(["sleep", "30"])
        try:
            aw._write_state({"pid": other.pid, "mark": "not-the-same-start-time"})
            with mock.patch.object(aw, "_BROWSER_NAMES", aw._BROWSER_NAMES + ("sleep",)):
                self.assertFalse(aw.close(timeout=1))
            self.assertIsNone(other.poll())  # still running
        finally:
            other.kill()
            other.wait()


if __name__ == "__main__":
    unittest.main()
