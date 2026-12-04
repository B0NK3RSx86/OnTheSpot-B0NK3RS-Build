# Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
"""Own update channel (GitHub releases of OnTheSpot-B0NK3RS-Build) and the original-release check."""
import hashlib
import json
import os
import threading
import time
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")

from _support import TEST_ROOT  # noqa: E402,F401
from fastapi.testclient import TestClient  # noqa: E402

from onthespot import local_update, own_update, updater  # noqa: E402
from onthespot.main import app  # noqa: E402

REPO = "B0NK3RSx86/OnTheSpot-B0NK3RS-Build"
PAYLOAD = b"PK-not-really-a-zip"


def manifest(version="9.9.0", payload=PAYLOAD):
    return {
        "version": version,
        "published": "2026-12-04",
        "notes": "Test release",
        "files": {
            "windows-onedir": {
                "name": f"OnTheSpot-B0NK3RS-Build-{version}-Windows-Ordner.zip",
                "size": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            },
            "evil": {"name": "x.zip", "size": 1, "sha256": "0" * 64},
        },
    }


def json_response(data, url):
    response = MagicMock()
    response.status_code = 200
    response.url = url
    response.raise_for_status.return_value = None
    body = json.dumps(data).encode()
    response.raw = MagicMock()
    response.raw.read.side_effect = lambda n=-1, decode_content=True: body[:n] if n >= 0 else body
    return response


RUNTIME = json.dumps({"kind": "windows-onedir", "install_dir": "C:\\OnTheSpot", "exe_name": "OnTheSpot.exe"})


class OwnUpdateTest(unittest.TestCase):
    def setUp(self):
        os.environ["ONTHESPOT_UPDATE_RUNTIME"] = RUNTIME
        own_update._cache_path().unlink(missing_ok=True)
        own_update._set_state(phase="idle")

    def tearDown(self):
        os.environ.pop("ONTHESPOT_UPDATE_RUNTIME", None)

    def test_manifest_is_validated(self):
        parsed = own_update.parse_manifest(manifest(), REPO)
        self.assertEqual(parsed["version"], "9.9.0")
        self.assertEqual(list(parsed["files"]), ["windows-onedir"])
        self.assertTrue(parsed["files"]["windows-onedir"]["url"].startswith(f"https://github.com/{REPO}/releases/download/v9.9.0/"))
        bad = manifest()
        bad["files"]["windows-onedir"]["url"] = "http://evil.example/x.zip"
        self.assertEqual(own_update.parse_manifest(bad, REPO)["files"], {})
        with self.assertRaises(own_update.OwnUpdateError):
            own_update.parse_manifest({"version": "abc"}, REPO)

    def test_variant_of_runtime(self):
        self.assertEqual(own_update.variant_of({"kind": "mac-app", "arch": "arm64"}), "mac-app-arm64")
        self.assertEqual(own_update.variant_of({"kind": "windows-onefile"}), "windows-onefile")
        self.assertEqual(own_update.variant_of({"kind": "unsupported"}), "")

    def test_check_finds_newer_version(self):
        with patch.object(own_update.requests, "get", return_value=json_response(manifest(), own_update.manifest_url())) as get:
            info = own_update.check(force=True)
        self.assertEqual(get.call_args[0][0], f"https://github.com/{REPO}/releases/latest/download/latest.json")
        self.assertTrue(info["update_available"])
        self.assertEqual(info["file"]["name"], "OnTheSpot-B0NK3RS-Build-9.9.0-Windows-Ordner.zip")
        self.assertEqual(info["error"], "")

    def test_check_rejects_unexpected_host_and_reports_missing_release(self):
        with patch.object(own_update.requests, "get", return_value=json_response(manifest(), "https://evil.example/latest.json")):
            self.assertIn("unexpected address", own_update.check(force=True)["error"])
        missing = MagicMock(status_code=404)
        with patch.object(own_update.requests, "get", return_value=missing):
            self.assertIn("No release", own_update.check(force=True)["error"])

    def _download_response(self, payload):
        response = MagicMock()
        response.__enter__.return_value = response
        response.__exit__.return_value = False
        response.url = f"https://objects.githubusercontent.com/x/{len(payload)}"
        response.raise_for_status.return_value = None
        response.iter_content.return_value = [payload[:5], payload[5:]]
        return response

    def _install(self, payload):
        responses = [json_response(manifest(), own_update.manifest_url()), self._download_response(payload)]
        started = threading.Event()
        with patch.object(own_update.requests, "get", side_effect=responses), patch.object(
            local_update, "accept_upload", return_value={"compatible": True}
        ) as accept, patch.object(local_update, "start_apply", side_effect=lambda *a: started.set()) as apply:
            own_update.start_install(lambda plan: None)
            for _ in range(100):
                if own_update.state_snapshot()["phase"] in ("installing", "error") and (started.is_set() or own_update.state_snapshot()["phase"] == "error"):
                    break
                time.sleep(0.05)
            return accept, apply

    def test_install_downloads_verifies_and_hands_over(self):
        accept, apply = self._install(PAYLOAD)
        self.assertEqual(own_update.state_snapshot()["phase"], "installing")
        accept.assert_called_once()
        self.assertEqual(apply.call_args[0][:2], ("upload", False))

    def test_install_refuses_a_file_with_wrong_checksum(self):
        accept, apply = self._install(b"PK-not-really-a-zap")  # same size, other bytes
        state = own_update.state_snapshot()
        self.assertEqual(state["phase"], "error")
        self.assertIn("checksum", state["error"])
        accept.assert_not_called()
        apply.assert_not_called()


class OriginalReleaseTest(unittest.TestCase):
    def test_highest_release_includes_prereleases(self):
        releases = [
            {"tag_name": "v1.8.1", "prerelease": False},
            {"tag_name": "v2.0.0alpha1", "prerelease": True},
            {"tag_name": "v2.1.0", "draft": True},
        ]
        self.assertEqual(updater._highest_release(releases)["tag_name"], "v2.0.0alpha1")

    def test_open_url_only_allows_github_release_pages(self):
        client = TestClient(app, base_url="http://127.0.0.1:6767")
        with patch("webbrowser.open", return_value=True) as opened:
            ok = client.post("/system/open-url", json={"url": "https://github.com/ots-downloader/onthespot/releases/tag/v2.0.0alpha1"})
            bad = client.post("/system/open-url", json={"url": "https://evil.example/releases"})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(bad.status_code, 400)
        opened.assert_called_once()


if __name__ == "__main__":
    unittest.main()
