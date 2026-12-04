# Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
"""Update from a local zip: inspection, swapping the program files, restore."""

import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
import zipfile
from pathlib import Path

ROOT = Path(tempfile.mkdtemp(prefix="ots-local-update-"))
os.environ["ONTHESPOTDIR"] = str(ROOT / "config")

from onthespot import local_update as lu  # noqa: E402
from onthespot.otsconfig import config  # noqa: E402


def make_zip(path: Path, files: dict[str, bytes], links: dict[str, str] | None = None) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            info = zipfile.ZipInfo(name)
            info.external_attr = (0o100755 if name.endswith(("python3", ".command")) else 0o100644) << 16
            archive.writestr(info, data)
        for name, target in (links or {}).items():
            info = zipfile.ZipInfo(name)
            info.external_attr = 0o120777 << 16
            archive.writestr(info, target)
    return path


def onedir_zip(path: Path, version: str) -> Path:
    return make_zip(
        path,
        {
            "OnTheSpot/OnTheSpot.exe": f"exe {version}".encode(),
            "OnTheSpot/_internal/python312.dll": b"dll",
            "OnTheSpot/_internal/onthespot/otsconfig_default.json": json.dumps({"version": f"v{version}"}).encode(),
            "OnTheSpot/Windows-Hinweise.txt": b"hints",
        },
    )


def mac_zip(path: Path, version: str) -> Path:
    plist = plistlib.dumps({"CFBundleShortVersionString": version, "CFBundleName": "OnTheSpot"})
    return make_zip(
        path,
        {
            "OnTheSpot.app/Contents/Info.plist": plist,
            "OnTheSpot.app/Contents/Resources/OnTheSpot.command": b"#!/bin/bash\n",
            f"OnTheSpot.app/Contents/Resources/version-{version}.txt": version.encode(),
            "OnTheSpot.app/Contents/Resources/python/bin/python3.12": b"py",
            "Anleitung - zuerst lesen.txt": b"readme",
        },
        links={"OnTheSpot.app/Contents/Resources/python/bin/python3": "python3.12"},
    )


class LocalUpdateTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(dir=ROOT))
        shutil.rmtree(lu.update_dir(), ignore_errors=True)
        config.set("version", "v2.2.0")

    def tearDown(self):
        os.environ.pop("ONTHESPOT_UPDATE_RUNTIME", None)

    def runtime(self, **info):
        os.environ["ONTHESPOT_UPDATE_RUNTIME"] = json.dumps(info)

    @staticmethod
    def apply():
        # The plan waits for this very process to exit; nothing to wait for here.
        plan_path = lu.update_dir() / "plan.json"
        plan = json.loads(plan_path.read_text())
        plan["pids"] = []
        plan_path.write_text(json.dumps(plan))
        return lu.apply_plan(str(plan_path), start_program=False)

    def upload(self, zip_path: Path):
        part = lu.update_dir() / "upload.part"
        shutil.copy(zip_path, part)
        return lu.accept_upload(part, zip_path.name)

    # -- inspection ---------------------------------------------------------

    def test_classify_all_three_builds(self):
        onefile = make_zip(self.base / "OnTheSpot-2.2.1-Windows.zip", {"OnTheSpot-2.2.1.exe": b"x"})
        self.assertEqual(lu.classify_zip(onefile)["kind"], "windows-onefile")
        self.assertEqual(lu.classify_zip(onefile)["version"], "2.2.1")
        onedir = onedir_zip(self.base / "x.zip", "2.3.0")
        self.assertEqual(lu.classify_zip(onedir), {"kind": "windows-onedir", "version": "2.3.0", "entry": "OnTheSpot"})
        mac = mac_zip(self.base / "m.zip", "2.2.5")
        self.assertEqual(lu.classify_zip(mac)["kind"], "mac-app")
        self.assertEqual(lu.classify_zip(mac)["version"], "2.2.5")

    def test_rejects_foreign_and_unsafe_zips(self):
        other = make_zip(self.base / "other.zip", {"readme.txt": b"hi"})
        with self.assertRaises(lu.UpdateError):
            lu.classify_zip(other)
        evil = make_zip(self.base / "evil.zip", {"../../evil.exe": b"x"})
        with self.assertRaises(lu.UpdateError):
            lu.classify_zip(evil)
        not_zip = self.base / "OnTheSpot-2.3.0-Windows.zip"
        not_zip.write_bytes(b"not a zip")
        with self.assertRaises(lu.UpdateError):
            lu.classify_zip(not_zip)

    def test_wrong_build_type_and_downgrade_need_attention(self):
        self.runtime(kind="windows-onefile", install_dir=str(self.base), exe_name="OnTheSpot-2.2.0.exe")
        info = self.upload(onedir_zip(self.base / "OnTheSpot-2.3.0-Windows-Ordner.zip", "2.3.0"))
        self.assertFalse(info["compatible"])
        self.assertIn("OnTheSpot-B0NK3RS-Build-x.y.z-Windows.zip", info["problem"])
        with self.assertRaises(lu.UpdateError):
            lu.prepare("upload")

        info = self.upload(make_zip(self.base / "OnTheSpot-2.1.2-Windows.zip", {"OnTheSpot-2.1.2.exe": b"old"}))
        self.assertTrue(info["compatible"])
        self.assertEqual(info["comparison"], "older")
        self.assertTrue(info["needs_confirmation"])
        self.assertEqual(len(info["sha256"]), 64)
        with self.assertRaises(lu.UpdateError):
            lu.prepare("upload")  # not confirmed
        plan = lu.prepare("upload", allow_downgrade=True)
        self.assertEqual(plan["to_version"], "2.1.2")

    # -- Windows single file ------------------------------------------------

    def test_onefile_update_then_restore(self):
        install = self.base / "Desktop"
        install.mkdir()
        (install / "OnTheSpot-2.2.0.exe").write_bytes(b"exe 2.2.0")
        (install / "ffmpeg.exe").write_bytes(b"user ffmpeg")
        self.runtime(kind="windows-onefile", install_dir=str(install), exe_name="OnTheSpot-2.2.0.exe")

        info = self.upload(make_zip(self.base / "OnTheSpot-2.3.0-Windows.zip", {"OnTheSpot-2.3.0.exe": b"exe 2.3.0"}))
        self.assertEqual((info["comparison"], info["needs_confirmation"]), ("newer", False))
        plan = lu.prepare("upload")
        self.assertEqual(plan["start"], str(install / "OnTheSpot-2.3.0.exe"))
        result = self.apply()
        self.assertTrue(result["ok"])
        self.assertEqual(sorted(p.name for p in install.iterdir()), ["OnTheSpot-2.3.0.exe", "ffmpeg.exe"])
        self.assertEqual((install / "OnTheSpot-2.3.0.exe").read_bytes(), b"exe 2.3.0")
        self.assertEqual(lu.backup_info()["version"], "2.2.0")
        self.assertFalse((lu.update_dir() / "staging").exists())

        # Restore: 2.2.0 comes back, 2.3.0 becomes the (only) backup.
        config.set("version", "v2.3.0")
        self.runtime(kind="windows-onefile", install_dir=str(install), exe_name="OnTheSpot-2.3.0.exe")
        plan = lu.prepare("backup")
        self.assertEqual(plan["to_version"], "2.2.0")
        self.assertTrue(self.apply()["ok"])
        self.assertEqual((install / "OnTheSpot-2.2.0.exe").read_bytes(), b"exe 2.2.0")
        self.assertFalse((install / "OnTheSpot-2.3.0.exe").exists())
        self.assertEqual(lu.backup_info()["version"], "2.3.0")
        backup_files = sorted(p.name for p in (lu.update_dir() / "backup").iterdir())
        self.assertEqual(backup_files, ["OnTheSpot-2.3.0.exe", "backup.json"])

    def test_renamed_onefile_keeps_its_name(self):
        install = self.base / "Apps"
        install.mkdir()
        (install / "OnTheSpot.exe").write_bytes(b"old")
        self.runtime(kind="windows-onefile", install_dir=str(install), exe_name="OnTheSpot.exe")
        self.upload(make_zip(self.base / "OnTheSpot-2.3.0-Windows.zip", {"OnTheSpot-2.3.0.exe": b"new"}))
        plan = lu.prepare("upload")
        self.apply()
        self.assertEqual(plan["start"], str(install / "OnTheSpot.exe"))
        self.assertEqual((install / "OnTheSpot.exe").read_bytes(), b"new")

    # -- Windows folder version ---------------------------------------------

    def test_onedir_update_keeps_user_files(self):
        install = self.base / "OnTheSpot"
        (install / "_internal").mkdir(parents=True)
        (install / "OnTheSpot.exe").write_bytes(b"exe 2.2.0")
        (install / "_internal" / "old.dll").write_bytes(b"old")
        (install / "Windows-Hinweise.txt").write_bytes(b"old hints")
        (install / "ffmpeg.exe").write_bytes(b"user ffmpeg")
        self.runtime(kind="windows-onedir", install_dir=str(install), exe_name="OnTheSpot.exe")
        self.upload(onedir_zip(self.base / "OnTheSpot-2.3.0-Windows-Ordner.zip", "2.3.0"))
        lu.prepare("upload")
        self.assertTrue(self.apply()["ok"])
        self.assertEqual((install / "OnTheSpot.exe").read_bytes(), b"exe 2.3.0")
        self.assertFalse((install / "_internal" / "old.dll").exists())
        self.assertTrue((install / "_internal" / "python312.dll").exists())
        self.assertEqual((install / "ffmpeg.exe").read_bytes(), b"user ffmpeg")
        backup = lu.update_dir() / "backup"
        self.assertTrue((backup / "_internal" / "old.dll").exists())
        self.assertEqual(lu.backup_info()["version"], "2.2.0")

    def test_failed_swap_restores_everything(self):
        install = self.base / "OnTheSpot"
        (install / "_internal").mkdir(parents=True)
        (install / "OnTheSpot.exe").write_bytes(b"exe 2.2.0")
        self.runtime(kind="windows-onedir", install_dir=str(install), exe_name="OnTheSpot.exe")
        self.upload(onedir_zip(self.base / "OnTheSpot-2.3.0-Windows-Ordner.zip", "2.3.0"))
        plan = lu.prepare("upload")
        plan["moves_in"].append(["does/not/exist", "missing"])  # force a failure half-way
        plan["pids"] = []
        (lu.update_dir() / "plan.json").write_text(json.dumps(plan))
        original_retry = lu._retry
        lu._retry = lambda action, what, log, attempts=20: original_retry(action, what, log, attempts=1)
        try:
            result = lu.apply_plan(str(lu.update_dir() / "plan.json"), start_program=False)
        finally:
            lu._retry = original_retry
        self.assertFalse(result["ok"])
        self.assertEqual((install / "OnTheSpot.exe").read_bytes(), b"exe 2.2.0")
        self.assertTrue((install / "_internal").is_dir())
        self.assertFalse((install / "Windows-Hinweise.txt").exists())
        self.assertIsNone(lu.backup_info())

    # -- macOS ---------------------------------------------------------------

    def test_mac_script_swaps_the_app(self):
        apps = self.base / "Applications"
        app = apps / "OnTheSpot.app" / "Contents"
        app.mkdir(parents=True)
        (app / "Info.plist").write_bytes(plistlib.dumps({"CFBundleShortVersionString": "2.2.0"}))
        (app / "old.txt").write_text("old")
        self.runtime(kind="mac-app", app_path=str(apps / "OnTheSpot.app"))
        info = self.upload(mac_zip(self.base / "OnTheSpot-2.3.0-macOS-Intel.zip", "2.3.0"))
        self.assertTrue(info["compatible"], info)
        plan = lu.prepare("upload")
        plan["pids"] = []
        staged_link = lu.update_dir() / "staging" / "OnTheSpot.app/Contents/Resources/python/bin/python3"
        self.assertTrue(staged_link.is_symlink())
        script = self.base / "apply.sh"
        script.write_text(lu._mac_script(plan).replace("sleep 2\n", "").replace('open "$APP"', 'echo started > "$APP.started"'))
        subprocess.run(["bash", str(script)], check=True, timeout=60)
        self.assertTrue((apps / "OnTheSpot.app/Contents/Resources/version-2.3.0.txt").exists())
        self.assertTrue((apps / "OnTheSpot.app/Contents/Resources/python/bin/python3").is_symlink())
        self.assertTrue(os.access(apps / "OnTheSpot.app/Contents/Resources/OnTheSpot.command", os.X_OK))
        self.assertTrue((lu.update_dir() / "backup/OnTheSpot.app/Contents/old.txt").exists())
        self.assertEqual(json.loads((lu.update_dir() / "result.json").read_text())["ok"], True)
        self.assertEqual(lu.backup_info()["version"], "2.2.0")
        self.assertTrue(Path(str(apps / "OnTheSpot.app") + ".started").exists())

    def test_abort_keeps_the_backup(self):
        install = self.base / "Desktop"
        install.mkdir()
        (install / "OnTheSpot-2.2.0.exe").write_bytes(b"2.2.0")
        self.runtime(kind="windows-onefile", install_dir=str(install), exe_name="OnTheSpot-2.2.0.exe")
        self.upload(make_zip(self.base / "OnTheSpot-2.3.0-Windows.zip", {"OnTheSpot-2.3.0.exe": b"2.3.0"}))
        lu.prepare("upload")
        self.apply()
        config.set("version", "v2.3.0")
        self.runtime(kind="windows-onefile", install_dir=str(install), exe_name="OnTheSpot-2.3.0.exe")
        lu.prepare("backup")
        self.assertIsNone(lu.backup_info())  # moved to staging for the restore
        lu.abort_prepared("helper could not start")
        self.assertEqual(lu.backup_info()["version"], "2.2.0")
        self.assertEqual(lu.status()["update_error"], "helper could not start")
        self.assertEqual(sorted(p.name for p in install.iterdir()), ["OnTheSpot-2.3.0.exe"])

    def test_mac_architecture_must_match(self):
        apps = self.base / "Applications"
        (apps / "OnTheSpot.app" / "Contents").mkdir(parents=True)
        self.runtime(kind="mac-app", app_path=str(apps / "OnTheSpot.app"), arch="arm64")
        arm_header = b"\xcf\xfa\xed\xfe" + (0x0100000C).to_bytes(4, "little") + b"\0" * 24
        intel_header = b"\xcf\xfa\xed\xfe" + (0x01000007).to_bytes(4, "little") + b"\0" * 24
        plist = plistlib.dumps({"CFBundleShortVersionString": "2.3.0"})

        def mac(name, header):
            return make_zip(self.base / name, {
                "OnTheSpot.app/Contents/Info.plist": plist,
                "OnTheSpot.app/Contents/Resources/python/bin/python3.12": header,
            })

        # The file name says nothing; the python binary decides.
        info = self.upload(mac("OnTheSpot-2.3.0-mac.zip", intel_header))
        self.assertEqual(info["arch"], "x86_64")
        self.assertFalse(info["compatible"])
        self.assertIn("OnTheSpot-B0NK3RS-Build-x.y.z-macOS-AppleSilicon.zip", info["problem"])
        info = self.upload(mac("OnTheSpot-2.3.0-mac.zip", arm_header))
        self.assertEqual((info["arch"], info["compatible"], info["kind_label"]), ("arm64", True, "macOS (Apple Silicon)"))
        self.assertEqual(lu.status()["runtime"]["zip_hint"], "OnTheSpot-B0NK3RS-Build-x.y.z-macOS-AppleSilicon.zip")

    def wait_progress(self):
        import time as _t
        for _ in range(100):
            if not lu.progress_snapshot()["active"] or lu.progress_snapshot()["step"] == "closing":
                return lu.progress_snapshot()
            _t.sleep(0.05)
        return lu.progress_snapshot()

    def test_background_apply_reports_progress(self):
        install = self.base / "OnTheSpot"
        (install / "_internal").mkdir(parents=True)
        (install / "OnTheSpot.exe").write_bytes(b"old")
        self.runtime(kind="windows-onedir", install_dir=str(install), exe_name="OnTheSpot.exe")
        self.upload(onedir_zip(self.base / "OnTheSpot-2.3.0-Windows-Ordner.zip", "2.3.0"))
        ready = []
        lu.start_apply("upload", False, lambda plan: ready.append(plan))
        progress = self.wait_progress()
        self.assertEqual(len(ready), 1)
        self.assertEqual(progress["step"], "closing")
        self.assertEqual((progress["done"], progress["total"]), (4, 4))
        log = lu.read_log()
        self.assertIn("Unpacked 4 files", log)
        lu._set_progress(active=False, step="")

    def test_background_apply_reports_errors(self):
        self.runtime(kind="windows-onefile", install_dir=str(self.base / "missing-folder"), exe_name="OnTheSpot-2.2.0.exe")
        self.upload(make_zip(self.base / "OnTheSpot-2.3.0-Windows.zip", {"OnTheSpot-2.3.0.exe": b"new"}))
        lu.start_apply("upload", False, lambda plan: self.fail("must not start"))
        progress = self.wait_progress()
        self.assertFalse(progress["active"])
        self.assertEqual(progress["step"], "failed")
        self.assertIn("cannot write", lu.status()["update_error"])
        self.assertIn("Update not started", lu.read_log())

    def test_translocated_mac_app_is_explained_before_installing(self):
        app = "/private/var/folders/cc/xyz/T/AppTranslocation/2BD6AD7C-0C9A/d/OnTheSpot.app"
        self.runtime(kind="mac-app", app_path=app, arch="arm64")
        status = lu.status()
        self.assertTrue(status["runtime"]["translocated"])
        self.assertEqual(status["runtime"]["fix_command"], "xattr -cr /Applications/OnTheSpot.app")
        plist = plistlib.dumps({"CFBundleShortVersionString": "2.3.1"})
        header = b"\xcf\xfa\xed\xfe" + (0x0100000C).to_bytes(4, "little") + b"\0" * 24
        info = self.upload(make_zip(self.base / "OnTheSpot-2.3.1-macOS-AppleSilicon.zip", {
            "OnTheSpot.app/Contents/Info.plist": plist,
            "OnTheSpot.app/Contents/Resources/python/bin/python3.12": header,
        }))
        self.assertFalse(info["compatible"])
        self.assertIn("read-only copy (App Translocation)", info["problem"])
        self.assertIn("xattr -cr /Applications/OnTheSpot.app", info["problem"])
        with self.assertRaises(lu.UpdateError) as caught:
            lu.prepare("upload")
        self.assertIn("App Translocation", str(caught.exception))

    def test_normal_mac_location_is_not_translocated(self):
        apps = self.base / "Applications"
        (apps / "OnTheSpot.app" / "Contents").mkdir(parents=True)
        self.runtime(kind="mac-app", app_path=str(apps / "OnTheSpot.app"), arch="arm64")
        self.assertFalse(lu.status()["runtime"]["translocated"])
        self.assertEqual(lu.status()["runtime"]["fix_command"], "")

    def test_unwritable_folder_is_reported_at_selection(self):
        self.runtime(kind="windows-onefile", install_dir=str(self.base / "no-such-folder"), exe_name="OnTheSpot-2.2.0.exe")
        info = self.upload(make_zip(self.base / "OnTheSpot-2.3.0-Windows.zip", {"OnTheSpot-2.3.0.exe": b"new"}))
        self.assertFalse(info["compatible"])
        self.assertIn("cannot write to", info["problem"])

    # -- restart marker --------------------------------------------------------

    def test_restart_marker_is_reported_once(self):
        lu._paths()["marker"].write_text(json.dumps({"from": "2.2.0", "to": "2.3.0", "time": __import__("time").time()}))
        self.assertTrue(lu.restart_marker_present())
        self.assertEqual(lu.consume_restart_marker()["to"], "2.3.0")
        self.assertIsNone(lu.consume_restart_marker())


class WindowsUpdateWindowTest(unittest.TestCase):
    """The visible cmd script that swaps the files on Windows."""

    plan = {
        "kind": "windows-onedir",
        "source": "upload",
        "from_version": "v2.3.1",
        "to_version": "v2.3.2",
        "install_dir": "C:\\Users\\Müller\\Programme (x86) & Co\\OnTheSpot\\",
        "staging": "C:\\cfg\\update\\staging",
        "backup": "C:\\cfg\\update\\backup",
        "moves_out": ["OnTheSpot.exe", "_internal"],
        "moves_in": [["OnTheSpot/OnTheSpot.exe", "OnTheSpot.exe"], ["OnTheSpot/_internal", "_internal"]],
        "start": "C:\\Users\\Müller\\Programme (x86) & Co\\OnTheSpot\\OnTheSpot.exe",
        "restore_start": "C:\\Users\\Müller\\Programme (x86) & Co\\OnTheSpot\\OnTheSpot.exe",
        "result": "C:\\cfg\\update\\result.json",
        "log": "C:\\cfg\\update\\update.log",
        "pids": [1234, 5678],
        "port": 6767,
    }

    def test_script_is_plain_ascii_with_windows_line_ends(self):
        path = lu.write_windows_script(ROOT / "apply-update.cmd")
        data = path.read_bytes()
        data.decode("ascii")  # every path comes in through the environment
        self.assertIn(b"\r\n", data)
        self.assertNotIn(b"\r\r\n", data)
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))
        for label in (b":wait_pid", b":move_item", b":failed", b":start_program", b":undo_out", b":log"):
            self.assertIn(label + b"\r\n", data)
        # Wine's cmd gets "call ... &&" wrong; the script only uses errorlevel checks.
        self.assertNotIn(b"call :port_listening &&", data)

    def test_environment_carries_every_value(self):
        env = lu.windows_script_env(self.plan)
        self.assertTrue(all(isinstance(v, str) for v in env.values()))
        self.assertEqual(env["OTS_INSTALL"], "C:\\Users\\Müller\\Programme (x86) & Co\\OnTheSpot")
        self.assertEqual(env["OTS_PIDS"], "1234 5678")
        self.assertEqual(env["OTS_OUT_COUNT"], "2")
        self.assertEqual(env["OTS_OUT_2"], "_internal")
        self.assertEqual(env["OTS_IN_COUNT"], "2")
        self.assertEqual(env["OTS_IN_1_SRC"], "OnTheSpot\\OnTheSpot.exe")
        self.assertEqual(env["OTS_IN_2_DST"], "_internal")
        self.assertEqual(json.loads(env["OTS_RESULT_OK"]), {"ok": True, "from": "v2.3.1", "to": "v2.3.2", "source": "upload"})
        self.assertFalse(json.loads(env["OTS_RESULT_FAIL"])["ok"])
        self.assertEqual(json.loads(env["OTS_BACKUP_META"])["version"], "v2.3.1")
        for key in ("OTS_RESULT_OK", "OTS_RESULT_FAIL", "OTS_BACKUP_META"):
            self.assertFalse(set(env[key]) & set("&|<>^%!"), key)  # echoed as-is by cmd

    def test_falls_back_to_program_copy_when_the_window_cannot_open(self):
        paths = lu._paths()
        plan = dict(self.plan, kind="windows-onefile", log=str(paths["log"]), result=str(paths["result"]))
        paths["plan"].write_text(json.dumps(plan), encoding="utf-8")
        calls = []

        class FakePopen:
            def __init__(self, args, **kwargs):
                calls.append(args)

        def refuse(plan, paths):
            raise OSError("refused")

        with unittest.mock.patch.object(lu.sys, "platform", "win32"), unittest.mock.patch.object(
            lu, "_launch_windows_script", refuse
        ), unittest.mock.patch.object(lu.subprocess, "Popen", FakePopen), unittest.mock.patch.object(
            lu.subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200, create=True
        ), unittest.mock.patch.object(lu.subprocess, "CREATE_NO_WINDOW", 0x08000000, create=True):
            lu.launch_helper()
        self.assertEqual(len(calls), 1)
        self.assertIn("--ots-apply-update", calls[0])
        self.assertIn("could not be opened", lu.read_log())


if __name__ == "__main__":
    unittest.main()
