<div align="center">

# OnTheSpot-B0NK3RS-Build

**A modified build of [OnTheSpot](https://github.com/ots-downloader/onthespot) with ready-to-run packages for Windows and macOS.**

</div>

> [!IMPORTANT]
> This is an **unofficial, independently maintained fork**. It is **not affiliated with, endorsed by or supported by** the developers of the original OnTheSpot project.
> Please report problems with this build **here**, not in the original repository.

## About

OnTheSpot-B0NK3RS-Build is based on [ots-downloader/onthespot](https://github.com/ots-downloader/onthespot) (version 2.0.3, FastAPI backend with web interface). All credit for the original program goes to the OnTheSpot developers and contributors.

Main differences to the original:

- Ready-to-run packages: Windows (single file and folder version), macOS Intel and macOS Apple Silicon – no separate Python installation needed
- Own app window, update from file with status display, Backup & Restore (settings, statistics and optional password-protected login data)
- Online update from the releases of this repository (download with progress and SHA-256 check)
- Own logo and colour scheme
- Security hardening of the local server and many smaller fixes

The full list of changes, with dates, is in [CHANGELOG.md](CHANGELOG.md).

## Download

Ready-to-run packages are available on the [Releases](../../releases) page. Each package contains a short guide (`Windows-Hinweise.txt` or `Anleitung - zuerst lesen.txt`).

## Source code

Every release includes the complete source code of that build as `OnTheSpot-B0NK3RS-Build-<version>-source.zip` (including the build scripts), so each program version can be traced back to its exact source.

The files in this branch are the state of the original repository at the time of the fork; the changes of this build are in the source code archives of the releases.

## License

This project is licensed under the **GNU General Public License, version 2 (GPL-2.0)**, the same license as the original OnTheSpot. The full license text is in [LICENSE](LICENSE).

You may use, study, share and modify this software under the terms of the GPL-2.0. If you distribute it, in original or modified form, you must keep this license, the copyright notices and the source code available to the recipients.

This program is distributed in the hope that it will be useful, but **WITHOUT ANY WARRANTY**; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for more details.

## Copyright

- Original OnTheSpot: Copyright © the OnTheSpot developers and contributors – <https://github.com/ots-downloader/onthespot>
- Modifications in this build: Copyright © 2026 B0NK3RS

Copyright notices in the original files are kept unchanged. Files changed for this build are listed in [CHANGELOG.md](CHANGELOG.md).

## Third-party components

The ready-to-run packages bundle third-party software, each under its own license, including:

- **FFmpeg** (<https://ffmpeg.org>), licensed under the GPL – source code at <https://ffmpeg.org/download.html>
- **Python** (<https://www.python.org>), licensed under the PSF License Agreement
- Python libraries listed in `api/pyproject.toml`, each under its own license

From version 2.5.0 on, each package contains a file `THIRD-PARTY-NOTICES.txt` with the license texts of the bundled components.

All trademarks, service names and logos belong to their respective owners.

## Disclaimer

Please read [DISCLAIMER.md](DISCLAIMER.md) (from the original project). In short: OnTheSpot is intended for educational and personal use only. You are solely responsible for making sure your use complies with the laws of your country and the terms of the services you use. The software must not be used to download, copy or distribute copyrighted material without permission, or to bypass digital rights management (DRM).

## Contact

Questions or problems with this build: please open an [issue](../../issues) in this repository.
