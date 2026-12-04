"""Write THIRD-PARTY-NOTICES.txt for an OnTheSpot-B0NK3RS-Build package.

Usage:
  make_notices.py windows <site-packages> <python-licenses-dir...> --out FILE
  make_notices.py mac <app-bundle> --out FILE

Collects the license information of every bundled Python package (from its
*.dist-info), of the Python runtime and its libraries, and of FFmpeg.
"""

from __future__ import annotations

import argparse
import email
import re
from pathlib import Path

GPL2 = Path("/usr/share/common-licenses/GPL-2")
GPL3 = Path("/usr/share/common-licenses/GPL-3")
LINE = "=" * 78


def _read(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace").strip()
        return re.sub(r"[^\S\n\t ]|[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    except OSError:
        return ""


def _dist_license(meta) -> str:
    expression = meta.get("License-Expression")
    if expression:
        return expression
    classifiers = [c.split("::")[-1].strip() for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    if classifiers:
        return ", ".join(classifiers)
    text = (meta.get("License") or "").strip()
    return text.splitlines()[0][:120] if text else "see license text"


def python_packages(site: Path) -> list[str]:
    blocks = []
    for dist in sorted(site.glob("*.dist-info"), key=lambda p: p.name.lower()):
        meta_file = dist / "METADATA"
        if not meta_file.is_file():
            continue
        meta = email.message_from_string(_read(meta_file))
        name, version = meta.get("Name") or dist.name, meta.get("Version") or ""
        home = meta.get("Home-page") or ""
        for value in meta.get_all("Project-URL") or []:
            if not home and "," in value:
                home = value.split(",", 1)[1].strip()
        texts = []
        candidates = list((dist / "licenses").rglob("*")) if (dist / "licenses").is_dir() else []
        candidates += [p for p in dist.iterdir() if re.match(r"(LICEN[CS]E|COPYING|NOTICE|AUTHORS)", p.name, re.I)]
        seen = set()
        for path in candidates:
            if path.is_file() and path.name not in seen:
                seen.add(path.name)
                texts.append(f"--- {path.name} ---\n{_read(path)}")
        block = f"{name} {version}\nLicense: {_dist_license(meta)}"
        if home:
            block += f"\nProject: {home}"
        if texts:
            block += "\n\n" + "\n\n".join(texts)
        blocks.append(block)
    return blocks


def license_dirs(dirs: list[Path]) -> list[str]:
    blocks = []
    for folder in dirs:
        files = sorted(p for p in folder.rglob("*") if p.is_file())
        if not files:
            continue
        title = folder.parent.parent.name if folder.name == "licenses" else folder.name
        texts = "\n\n".join(f"--- {p.name} ---\n{_read(p)}" for p in files)
        blocks.append(f"{title}\n\n{texts}")
    return blocks


def ffmpeg_block(platform: str) -> str:
    if platform == "windows":
        intro = (
            "FFmpeg 9.0.2 (Windows build \"essentials\" by gyan.dev, https://www.gyan.dev/ffmpeg/builds/)\n"
            "Configured with --enable-gpl --enable-version3: the binary is licensed under the\n"
            "GNU General Public License, version 3 (full text below).\n"
            "Source code of FFmpeg: https://ffmpeg.org/download.html (git: https://git.ffmpeg.org/ffmpeg.git);\n"
            "build scripts and sources of the libraries used by this build: https://www.gyan.dev/ffmpeg/builds/\n"
            "FFmpeg is a trademark of Fabrice Bellard. This package is not affiliated with the FFmpeg project."
        )
        text = _read(GPL3)
    else:
        intro = (
            "FFmpeg (static build for macOS)\n"
            "Configured with --enable-gpl (with libx264, libx265 and other libraries): the binary is\n"
            "licensed under the GNU General Public License, version 2 or later (full text below).\n"
            "Source code of FFmpeg: https://ffmpeg.org/download.html (git: https://git.ffmpeg.org/ffmpeg.git)\n"
            "FFmpeg is a trademark of Fabrice Bellard. This package is not affiliated with the FFmpeg project."
        )
        text = _read(GPL2)
    return f"{intro}\n\n{text}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("platform", choices=["windows", "mac"])
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    if args.platform == "windows":
        site = Path(args.paths[0])
        extra = [Path(p) for p in args.paths[1:]]
        python_note = "Python 3.12 (conda-forge build) and the runtime libraries it uses:"
    else:
        app = Path(args.paths[0])
        site = app / "Contents/Resources/site-packages"
        extra = [app / "Contents/Resources/python/info/licenses"]
        python_note = "Python 3.12 runtime included in OnTheSpot.app:"

    sections = [
        "THIRD-PARTY NOTICES – OnTheSpot-B0NK3RS-Build\n\n"
        "OnTheSpot-B0NK3RS-Build is a modified version of OnTheSpot\n"
        "(https://github.com/ots-downloader/onthespot), licensed under the GNU General\n"
        "Public License, version 2 – see LICENSE.txt. Source code of this build:\n"
        "https://github.com/B0NK3RSx86/OnTheSpot-B0NK3RS-Build\n\n"
        "This package also contains the following third-party software, each under its own\n"
        "license. The license texts follow.",
        "1. FFmpeg\n\n" + ffmpeg_block(args.platform),
        "2. " + python_note + "\n\n" + "\n\n".join(license_dirs(extra)),
        "3. Python packages\n\n" + f"\n\n{'-' * 78}\n\n".join(python_packages(site)),
    ]
    Path(args.out).write_text(f"\n\n{LINE}\n\n".join(sections) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
