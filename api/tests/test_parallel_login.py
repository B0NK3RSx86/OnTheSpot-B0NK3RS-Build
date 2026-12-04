# Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
"""Saved accounts log in at the same time; saving config stays consistent."""

import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("ONTHESPOTDIR", tempfile.mkdtemp(prefix="ots-parallel-"))
os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")  # librespot protobufs

from onthespot import accounts  # noqa: E402
from onthespot.otsconfig import config  # noqa: E402
from onthespot.runtimedata import account_pool  # noqa: E402


class ParallelLoginTests(unittest.TestCase):
    def test_logins_run_in_parallel_and_keep_order(self):
        saved = [{"uuid": f"u{i}", "service": f"svc{i}", "active": True, "login": {}} for i in range(4)]
        delays = {"svc0": 1.0, "svc1": 0.2, "svc2": 0.6, "svc3": 0.1}

        def login(account):
            time.sleep(delays[account["service"]])
            account_pool.append({"uuid": account["uuid"], "service": account["service"], "status": "active"})
            return True

        functions = {name: login for name in delays}
        account_pool.clear()
        with mock.patch.object(accounts, "SERVICE_LOGIN_FUNCTIONS", functions), mock.patch.object(
            accounts.config, "get", side_effect=lambda key, default=None: saved if key == "accounts" else default
        ):
            loader = accounts.AccountPoolLoader()
            loader.is_running = True
            started = time.monotonic()
            loader.run()
            elapsed = time.monotonic() - started
        self.assertLess(elapsed, 1.6)  # one after the other would take 1.9 s
        self.assertEqual([entry["uuid"] for entry in account_pool], ["u0", "u1", "u2", "u3"])
        self.assertTrue(loader.first_pass_done.is_set())
        account_pool.clear()

    def test_concurrent_saves_leave_valid_config(self):
        errors = []

        def worker(n):
            try:
                for i in range(20):
                    config.set("download_delay", (n + i) % 10)
                    config.save()
            except Exception as exc:  # pragma: no cover
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(n,)) for n in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertFalse(errors)
        path = Path(config._Config__cfg_path)  # wherever this test run keeps it
        json.loads(path.read_text(encoding="utf-8"))  # parses
        self.assertFalse(list(path.parent.glob(".otsconfig-*")))  # no temp files left


if __name__ == "__main__":
    unittest.main()
