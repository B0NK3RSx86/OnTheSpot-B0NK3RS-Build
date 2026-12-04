#!/bin/bash
# Runs the OnTheSpot server in this Terminal window. Close the window (or use
# "Quit" in OnTheSpot) to stop it.
R="$(cd "$(dirname "$0")" && pwd)"
MY_TTY="$(tty 2>/dev/null)"
printf '\033]0;OnTheSpot\007'
clear
"$R/python/bin/python3.12" -I "$R/launcher_mac.py"
status=$?
# After "Quit" in OnTheSpot, close this Terminal window as well – exactly this
# one (found by its terminal device), other windows stay. If macOS refuses
# (automation permission), the window just stays open.
if [ "$status" -eq 0 ]; then
  (
    sleep 0.7
    /usr/bin/osascript >/dev/null 2>&1 <<OSA
tell application "Terminal"
  set closed to false
  try
    repeat with w in windows
      repeat with t in tabs of w
        if tty of t is "$MY_TTY" then
          close w
          set closed to true
          exit repeat
        end if
      end repeat
      if closed then exit repeat
    end repeat
  end try
  if not closed then
    try
      close (every window whose name contains "OnTheSpot")
    end try
  end if
end tell
OSA
  ) &
  disown
fi
exit "$status"
