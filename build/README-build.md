# Building OnTheSpot-B0NK3RS-Build

- `windows/` – Windows launcher (`launcher.py`), PyInstaller build under Wine (`winbuild.sh`; Windows Python 3.12 from conda-forge with the packages of `api/pyproject.toml`), license notices (`make_notices.py`), `latest.json` for the online update (`make_latest.py`), Mach-O check for the macOS bundles (`machocheck.py`), and the Windows readme.
- `macos/` – files of the macOS app bundle: `MacOS/OnTheSpot` (start script), `launcher_mac.py`, `OnTheSpot.command`, `Info.plist` (one per architecture) and the readmes. The bundles contain a Python 3.12 runtime and the packages of `api/pyproject.toml`; app code goes to `Contents/Resources/app/onthespot`, the built UI (`ui/dist`) to `Contents/Resources/ui`.
- `mkzips.sh` – assembles the release zips.
- `logo-onthespot-b0nk3rs-build.svg` / `logo_make.py` – the logo and the script that drew it.

UI: `cd ui && npm ci && npm run build`. Tests: `cd api && python -m pytest tests`.

Note: `librespot` must be the ots-downloader fork pinned in `api/pyproject.toml` (commit a4229a5), not the PyPI package of the same name and version. `windows/winbuild.sh` refuses to build otherwise and also checks that certifi's CA bundle is unmodified.
