#!/bin/bash
# Windows builds (single file + folder) with PyInstaller under Wine.
cd /root/build
export WINEPREFIX=/root/wp WINEDEBUG=-all
export WINEPATH='Z:\home\claude\winpy\Library\bin;Z:\home\claude\winpy;Z:\home\claude\winpy\Scripts'
export PYTHONPATH='Z:\root\build\src'
export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python
mkdir -p /run/user/0 && chmod 700 /run/user/0
COMMON=(--noconfirm --clean --console --name OnTheSpot --icon icon.ico --paths src --add-data 'ui/dist;ui/dist' --add-binary 'ffmpeg/ffmpeg.exe;ffmpeg' --collect-all onthespot --collect-all yt_dlp --collect-all yt_dlp_ejs --collect-all yt_dlp_plugins --collect-all librespot --collect-all pywidevine --collect-all music_tag --collect-all zeroconf --collect-all uvicorn --collect-submodules fastapi --collect-data certifi)
rm -rf out dist build
wine /home/claude/winpy/python.exe -m PyInstaller "${COMMON[@]}" --onefile --distpath out launcher.py </dev/null 2>&1 | cat > build.log
wine /home/claude/winpy/python.exe -m PyInstaller "${COMMON[@]}" --onedir --distpath dist launcher.py </dev/null 2>&1 | cat > build_dir.log
echo BUILD-DONE >> build_dir.log
