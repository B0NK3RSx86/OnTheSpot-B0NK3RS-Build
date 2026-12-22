#!/bin/bash
# Windows builds (single file + folder) with PyInstaller under Wine.
cd /root/build
export WINEPREFIX=/root/wp WINEDEBUG=-all
export WINEPATH='Z:\home\claude\winpy\Library\bin;Z:\home\claude\winpy;Z:\home\claude\winpy\Scripts'
export PYTHONPATH='Z:\root\build\src'
export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python
mkdir -p /run/user/0 && chmod 700 /run/user/0
COMMON=(--noconfirm --clean --console --name OnTheSpot --icon icon.ico --paths src --add-data 'ui/dist;ui/dist' --add-binary 'ffmpeg/ffmpeg.exe;ffmpeg' --collect-all onthespot --collect-all yt_dlp --collect-all yt_dlp_ejs --collect-all yt_dlp_plugins --collect-all librespot --collect-all pywidevine --collect-all music_tag --collect-all zeroconf --collect-all uvicorn --collect-submodules fastapi --collect-data certifi)
# librespot must be the ots-downloader fork (as in pyproject.toml), not the PyPI
# package of the same name: 2.5.0/2.5.1 were built with PyPI librespot by mistake
# and Spotify downloads failed on Windows.
LR_WANT=a4229a5c9dcaa0e13baa7484d34be83e5046cfa7
grep -q "\"commit_id\":\"$LR_WANT\"" /home/claude/winpy/Lib/site-packages/librespot-*.dist-info/direct_url.json || { echo "Wrong librespot in Windows Python (need fork commit $LR_WANT)"; exit 1; }
# The CA bundle must be certifi's own file (2.5.2: the build environment had
# rewritten it). Compare it with the hash in certifi's RECORD.
python3 - <<'PYEOF' || exit 1
import base64, csv, glob, hashlib, os, sys
sp = "/home/claude/winpy/Lib/site-packages"
rec = glob.glob(sp + "/certifi-*.dist-info/RECORD")[0]
want = next(r[1] for r in csv.reader(open(rec)) if r[0] == "certifi/cacert.pem")
got = "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(open(sp + "/certifi/cacert.pem", "rb").read()).digest()).rstrip(b"=").decode()
if got != want:
    sys.exit("certifi/cacert.pem differs from certifi's RECORD - reinstall certifi")
PYEOF
rm -rf out dist build
wine /home/claude/winpy/python.exe -m PyInstaller "${COMMON[@]}" --onefile --distpath out launcher.py </dev/null 2>&1 | cat > build.log
wine /home/claude/winpy/python.exe -m PyInstaller "${COMMON[@]}" --onedir --distpath dist launcher.py </dev/null 2>&1 | cat > build_dir.log
echo BUILD-DONE >> build_dir.log
