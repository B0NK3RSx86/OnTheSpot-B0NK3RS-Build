# Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
"""Diagnostics → Backup & Restore: export/import of settings and backups."""
import json
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")

from _support import TEST_ROOT  # noqa: E402,F401
from fastapi.testclient import TestClient  # noqa: E402

from onthespot import backup_transfer  # noqa: E402
from onthespot.main import app, config  # noqa: E402

PASSWORD = "correct horse battery"
SECRET = "SPOTIFY-SECRET-123"
ACCOUNT = {"uuid": "acc-1", "service": "deezer", "active": True, "login": {"arl": "ARL-TOKEN-XYZ"}}


class BackupTransferTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, base_url="http://127.0.0.1:6767")
        self.saved = {
            key: config.get(key)
            for key in ("file_hertz", "spotify_webapi_override_client_secret", "accounts", "audio_download_path",
                        "download_profiles", "active_download_profile", "version")
        }
        config.set("spotify_webapi_override_client_secret", SECRET)
        accounts = [a for a in (config.as_dict(include_secrets=True).get("accounts") or []) if a.get("uuid") != "acc-1"]
        config.set("accounts", accounts + [ACCOUNT])

    def tearDown(self):
        for key, value in self.saved.items():
            config.set(key, value)

    def export(self, **body):
        response = self.client.post("/transfer/export", json=body)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def import_(self, document, **body):
        return self.client.post("/transfer/import", json={"document": document, **body})

    def test_export_without_password_holds_no_login_data(self):
        for kind in ("settings", "backup"):
            document = self.export(kind=kind)
            text = json.dumps(document)
            self.assertNotIn(SECRET, text)
            self.assertNotIn("ARL-TOKEN-XYZ", text)
            self.assertNotIn("login_data", document)
            self.assertNotIn("accounts", document["settings"])
            self.assertEqual(document["settings"]["spotify_webapi_override_client_secret"], "<redacted>")

    def test_export_with_password_is_encrypted(self):
        document = self.export(kind="backup", include_login_data=True, password=PASSWORD)
        text = json.dumps(document)
        self.assertIn("login_data", document)
        self.assertNotIn(SECRET, text)
        self.assertNotIn("ARL-TOKEN-XYZ", text)
        self.assertEqual(document["login_data"]["cipher"], "AES-256-GCM")

    def test_short_password_is_refused(self):
        response = self.client.post("/transfer/export", json={"kind": "settings", "include_login_data": True, "password": "short"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"]["code"], "password_too_short")

    def test_round_trip_restores_settings_but_not_the_version(self):
        config.set("file_hertz", 48000)
        document = self.export(kind="settings")
        document["settings"]["version"] = "v1.0.0"
        config.set("file_hertz", 44100)
        response = self.import_(document)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(config.get("file_hertz"), 48000)
        self.assertEqual(config.get("version"), self.saved["version"])

    def test_login_data_comes_back_with_the_right_password_only(self):
        document = self.export(kind="settings", include_login_data=True, password=PASSWORD)
        config.set("spotify_webapi_override_client_secret", "")
        config.set("accounts", [a for a in config.as_dict(include_secrets=True)["accounts"] if a["uuid"] != "acc-1"])

        wrong = self.import_(document, password="wrong password!")
        self.assertEqual(wrong.status_code, 400)
        self.assertEqual(wrong.json()["detail"]["code"], "wrong_password")
        self.assertEqual(config.get("spotify_webapi_override_client_secret"), "")

        missing = self.import_(document)
        self.assertEqual(missing.json()["detail"]["code"], "password_required")

        with patch("onthespot.main.relogin") as relogin:
            ok = self.import_(document, password=PASSWORD)
        self.assertEqual(ok.status_code, 200, ok.text)
        relogin.assert_called_once()
        report = ok.json()
        self.assertEqual(report["login_data"], "restored")
        self.assertEqual(report["accounts_added"], 1)
        self.assertEqual(config.get("spotify_webapi_override_client_secret"), SECRET)
        restored = [a for a in config.as_dict(include_secrets=True)["accounts"] if a["uuid"] == "acc-1"]
        self.assertEqual(restored[0]["login"]["arl"], "ARL-TOKEN-XYZ")

    def test_settings_can_be_imported_without_the_login_data(self):
        document = self.export(kind="settings", include_login_data=True, password=PASSWORD)
        response = self.import_(document, skip_login_data=True)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["login_data"], "skipped")

    def test_paths_from_another_system_are_kept_and_reported(self):
        before = config.get("audio_download_path")
        document = self.export(kind="settings")
        document["settings"]["audio_download_path"] = "C:\\Users\\Müller\\Music\\OnTheSpot"
        profiles = document["settings"]["download_profiles"]
        profiles[0]["download_path"] = "D:\\DJ\\Tracks"
        report = self.import_(document).json()
        self.assertEqual(config.get("audio_download_path"), before)
        skipped = {entry["key"]: entry["reason"] for entry in report["skipped"]}
        self.assertEqual(skipped["audio_download_path"], "is not a macOS/Linux path")
        self.assertTrue(any("download folder" in key for key in skipped))

    def test_wrong_types_and_unknown_keys_are_not_taken_over(self):
        document = self.export(kind="settings")
        document["settings"]["file_hertz"] = "loud"
        document["settings"]["no_such_setting"] = 1
        report = self.import_(document).json()
        self.assertNotEqual(config.get("file_hertz"), "loud")
        self.assertEqual(report["ignored"], 1)

    def test_other_files_are_rejected(self):
        response = self.import_({"hello": "world"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("not an OnTheSpot", response.json()["detail"]["message"])

    def test_backup_export_with_items_in_the_queue(self):
        from onthespot.basemodels import DownloadProfile, QueueItem
        from onthespot.constants import ItemStatus
        from onthespot.runtimedata import download_queue, download_queue_lock

        item = QueueItem(
            local_id=987654, item_service="deezer", item_type="track", item_id="1", item_url="u",
            parent_category="track", item_status=ItemStatus.WAITING,
            download_profile=DownloadProfile(id="mp3-320", name="MP3", format="mp3", bitrate=320),
        )
        with download_queue_lock:
            download_queue[987654] = item
        try:
            self.assertEqual(self.client.get("/backup/export").status_code, 200)
            document = self.export(kind="backup")
            self.assertTrue(any(entry["local_id"] == 987654 for entry in document["queue"]))
        finally:
            with download_queue_lock:
                download_queue.pop(987654, None)

    def test_old_endpoints_import_again(self):
        flat = self.client.get("/config/export").json()
        self.assertEqual(self.client.post("/config/import", json=flat).status_code, 200)
        backup = self.client.get("/backup/export").json()
        response = self.client.post("/backup/import", json=backup)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["kind"], "backup")

    def test_crypto_helpers(self):
        block = backup_transfer.encrypt_login_data({"a": 1}, PASSWORD)
        self.assertEqual(backup_transfer.decrypt_login_data(block, PASSWORD), {"a": 1})
        block["data"] = block["data"][:-4] + "AAAA"
        with self.assertRaises(backup_transfer.TransferError):
            backup_transfer.decrypt_login_data(block, PASSWORD)


class CrunchyrollAddTest(unittest.TestCase):
    def test_adding_an_account_starts_the_login(self):
        client = TestClient(app, base_url="http://127.0.0.1:6767")
        with patch("onthespot.main.crunchyroll_add_account") as add, patch("onthespot.main.relogin") as relogin:
            response = client.post("/accounts/add?service=crunchyroll", json={"username": "a@b.c", "token": "pw"})
        self.assertEqual(response.status_code, 200, response.text)
        add.assert_called_once_with("a@b.c", "pw")
        relogin.assert_called_once()


if __name__ == "__main__":
    unittest.main()
