# Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
"""Read the whole application log page by page.

``GET /logs`` used to return only the last 100 lines. This index parses the
log file incrementally (only newly appended bytes on each call) so the UI can
page back through the complete file and filter it on the server.

Continuation lines (tracebacks, multi-line messages) are attached to the
entry they belong to instead of showing up as separate error lines.
"""

from __future__ import annotations

import os
import re
import threading
from typing import Any

_LINE = re.compile(r"(\[*.+\])( -> *.+)")
_INFO = re.compile(r"\[(.+?) :: (\w+?) :: (.+) :: (\w.+)]")
# Full record layout written by runtimedata's formatter. Logger names may
# contain ":" or "." (``Librespot:Session``, ``onthespot.api.deezer``), which
# the older pattern above did not accept, so those lines lost their time.
_RECORD = re.compile(
    r"^\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})(?:,\d+)? :: (.+?) :: (.+?) :: ([A-Z]+)\] -> (.*)$"
)


class LogIndex:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = ""
        self._offset = 0
        self._entries: list[dict[str, Any]] = []
        self._tail = b""

    def _reset(self, path: str) -> None:
        self._path = path
        self._offset = 0
        self._entries = []
        self._tail = b""

    @staticmethod
    def _parse(line: str) -> dict[str, Any] | None:
        record = _RECORD.match(line)
        if record:
            date, _name, source, level, message = record.groups()
            return {"timestamp": date, "level": level, "message": f"{source} -> {message}"}
        main = _LINE.findall(line)
        if not main:
            return None
        message = main[0][1]
        info = _INFO.findall(main[0][0])
        if info:
            date = info[0][0][:-4]
            source = info[0][2]
            level = info[0][3]
            return {"timestamp": date, "level": level, "message": source + message}
        return {"timestamp": "", "level": "INFO", "message": message}

    def refresh(self, path: str) -> None:
        with self._lock:
            if path != self._path:
                self._reset(path)
            try:
                size = os.path.getsize(path)
            except OSError:
                self._reset(path)
                return
            if size < self._offset:  # file was cleared or rotated
                self._reset(path)
            if size == self._offset:
                return
            with open(path, "rb") as handle:
                handle.seek(self._offset)
                chunk = self._tail + handle.read()
                self._offset = handle.tell()
            # Keep an unfinished last line for the next call.
            lines = chunk.split(b"\n")
            self._tail = lines.pop()
            for raw in lines:
                line = raw.decode("utf-8", errors="replace").rstrip("\r")
                if not line.strip():
                    continue
                entry = self._parse(line)
                if entry is None:
                    if self._entries:
                        self._entries[-1]["message"] += "\n" + line
                        if "Traceback" in line or "Error" in line:
                            if self._entries[-1]["level"] not in ("ERROR", "CRITICAL"):
                                self._entries[-1]["level"] = "ERROR"
                        continue
                    entry = {"timestamp": "", "level": "ERROR", "message": line}
                entry["id"] = len(self._entries) + 1
                self._entries.append(entry)

    def page(
        self,
        path: str,
        limit: int = 500,
        before: int | None = None,
        after: int | None = None,
        level: str = "",
        query: str = "",
    ) -> dict[str, Any]:
        self.refresh(path)
        limit = max(1, min(int(limit), 5000))
        level = (level or "").upper()
        query = (query or "").lower().strip()
        with self._lock:
            def keep(entry: dict[str, Any]) -> bool:
                if level and level != "ALL":
                    entry_level = entry["level"].upper()
                    if level == "WARNING" and entry_level not in ("WARNING", "WARN"):
                        return False
                    if level == "ERROR" and entry_level not in ("ERROR", "CRITICAL"):
                        return False
                    if level == "INFO" and entry_level not in ("INFO", "DEBUG", "GUI"):
                        return False
                if query and query not in entry["message"].lower():
                    return False
                return True

            matching = [e for e in self._entries if keep(e)]
            total = len(matching)
            if after:
                selected = [e for e in matching if e["id"] > int(after)][-limit:]
                has_more = False
            else:
                if before:
                    matching = [e for e in matching if e["id"] < int(before)]
                selected = matching[-limit:]
                has_more = len(matching) > limit
            return {
                "entries": [dict(e) for e in selected],
                "total": total,
                "has_more": has_more,
                "last_id": self._entries[-1]["id"] if self._entries else 0,
            }

    def clear(self, path: str) -> None:
        with self._lock:
            try:
                with open(path, "r+b") as handle:
                    handle.truncate(0)
            finally:
                self._reset(path)


log_index = LogIndex()
