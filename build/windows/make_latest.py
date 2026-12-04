"""Write latest.json for a GitHub release of OnTheSpot-B0NK3RS-Build.
Usage: make_latest.py <version> <zip-dir> <notes> --out latest.json"""
import argparse, datetime, hashlib, json
from pathlib import Path
p = argparse.ArgumentParser(); p.add_argument("version"); p.add_argument("zipdir"); p.add_argument("notes"); p.add_argument("--out", required=True)
a = p.parse_args()
N = "OnTheSpot-B0NK3RS-Build"
variants = {
    "windows-onefile": f"{N}-{a.version}-Windows.zip",
    "windows-onedir": f"{N}-{a.version}-Windows-Ordner.zip",
    "mac-app-x86_64": f"{N}-{a.version}-macOS-Intel.zip",
    "mac-app-arm64": f"{N}-{a.version}-macOS-AppleSilicon.zip",
}
files = {}
for key, name in variants.items():
    path = Path(a.zipdir) / name
    files[key] = {"name": name, "size": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
doc = {"product": N, "version": a.version, "published": datetime.date.today().isoformat(), "notes": a.notes, "files": files}
Path(a.out).write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
print(json.dumps(doc, indent=2))
