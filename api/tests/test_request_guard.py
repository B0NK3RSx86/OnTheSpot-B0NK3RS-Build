# Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
"""Only OnTheSpot's own page may control the local server (CSRF / DNS rebinding)."""
import os
import unittest

os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")

from _support import TEST_ROOT  # noqa: E402,F401
from fastapi.testclient import TestClient  # noqa: E402

from onthespot.main import app  # noqa: E402

LOCAL = "http://127.0.0.1:6767"
EVIL = {"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site", "Content-Type": "text/plain"}


class RequestGuardTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, base_url=LOCAL, raise_server_exceptions=False)

    def test_own_page_is_allowed(self):
        headers = {"Origin": LOCAL, "Sec-Fetch-Site": "same-origin"}
        self.assertNotEqual(self.client.post("/queue/downloads/pause?paused=false", headers=headers).status_code, 403)
        self.assertEqual(self.client.get("/config/get", headers={"Sec-Fetch-Site": "same-origin"}).status_code, 200)

    def test_local_tools_without_browser_headers_are_allowed(self):
        self.assertEqual(self.client.get("/updates/local/status").status_code, 200)

    def test_other_websites_cannot_send_commands(self):
        for path in ("/system/shutdown", "/config/reset", "/logs/clear", "/updates/local/upload?filename=a.zip"):
            response = self.client.post(path, content=b"PK", headers=EVIL)
            self.assertEqual(response.status_code, 403, path)

    def test_other_websites_cannot_trigger_get_actions(self):
        headers = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "no-cors", "Sec-Fetch-Dest": "image"}
        self.assertEqual(self.client.get("/queue/downloads/clear?status=all", headers=headers).status_code, 403)

    def test_link_from_another_website_may_open_the_start_page(self):
        headers = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"}
        self.assertNotEqual(self.client.get("/", headers=headers).status_code, 403)
        self.assertEqual(self.client.get("/config/get", headers=headers).status_code, 403)

    def test_foreign_host_name_on_loopback_is_refused(self):
        response = self.client.get("/config/get", headers={"Host": "rebind.evil.example:6767"})
        self.assertEqual(response.status_code, 403)
        for host in ("localhost:6767", "127.0.0.1:6767", "[::1]:6767"):
            self.assertEqual(self.client.get("/config/get", headers={"Host": host}).status_code, 200, host)

    def test_vite_dev_origin_is_allowed(self):
        headers = {"Origin": "http://localhost:3000", "Sec-Fetch-Site": "cross-site"}
        self.assertNotEqual(self.client.post("/queue/downloads/pause?paused=false", headers=headers).status_code, 403)

    def test_server_reached_over_the_network_keeps_working(self):
        client = TestClient(app, base_url="http://nas.local:6767", raise_server_exceptions=False)
        self.assertEqual(client.get("/config/get").status_code, 200)

    def test_exports_no_longer_fail_and_hold_no_secrets(self):
        from onthespot.main import config

        config.set("spotify_webapi_override_client_secret", "SECRET-XYZ")
        config.set("spotify_webapi_override_client_id", "client")
        try:
            for path in ("/config/export", "/backup/export"):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200, path)
                self.assertNotIn("SECRET-XYZ", response.text, path)
                self.assertIn("<redacted>", response.text, path)
        finally:
            config.set("spotify_webapi_override_client_secret", "")
            config.set("spotify_webapi_override_client_id", "")


if __name__ == "__main__":
    unittest.main()
