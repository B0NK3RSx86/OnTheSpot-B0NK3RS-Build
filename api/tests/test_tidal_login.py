# Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
"""Tidal sign-in: wait as long as the device code is valid (not just 90 s)."""
import os
import time
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")

from _support import TEST_ROOT  # noqa: E402,F401

from onthespot.api import tidal  # noqa: E402


def _response(status, payload):
    response = MagicMock()
    response.status_code = status
    response.json.return_value = payload
    return response


class TidalDeviceLoginTest(unittest.TestCase):
    def test_keeps_waiting_while_the_code_is_valid(self):
        with patch.object(tidal.requests, "post", return_value=_response(200, {"deviceCode": "dev-1", "verificationUriComplete": "link.tidal.com/X", "expiresIn": 300})):
            code, url = tidal.tidal_add_account_pt1()
        self.assertEqual(code, "dev-1")
        pending = [_response(400, {"error": "authorization_pending"})] * 45
        ok = _response(200, {"access_token": "a", "refresh_token": "r", "expires_in": 3600,
                             "user": {"username": "dj", "countryCode": "DE"}})
        saved = tidal.config.get("accounts")
        try:
            with patch.object(tidal.requests, "post", side_effect=pending + [ok]), patch.object(tidal.time, "sleep"):
                self.assertTrue(tidal.tidal_add_account_pt2("dev-1"))
            self.assertTrue(any(a.get("service") == "tidal" and a["login"]["username"] == "dj" for a in tidal.config.get("accounts")))
        finally:
            tidal.config.set("accounts", saved)

    def test_gives_up_when_the_code_has_expired(self):
        tidal._DEVICE_EXPIRY["dev-2"] = time.time() - 1
        pending = _response(400, {"error": "authorization_pending"})
        with patch.object(tidal.requests, "post", return_value=pending), patch.object(tidal.time, "sleep"):
            self.assertFalse(tidal.tidal_add_account_pt2("dev-2"))


if __name__ == "__main__":
    unittest.main()
