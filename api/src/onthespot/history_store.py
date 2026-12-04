# Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
"""Unlimited notification history, stored in SQLite.

The web UI used to keep the last 100 notifications in the browser's
localStorage (a few MB at most). The history now lives in
``<cache dir>/history.db`` and is loaded page by page, so it can grow without
a fixed limit. Entries are keyed by the notification id: a later update for
the same id (e.g. a track going from Downloading to Downloaded) replaces the
earlier one and moves it to the top.
"""

from __future__ import annotations

import os
import sqlite3
import threading
from typing import Any

from .otsconfig import cache_dir

_lock = threading.Lock()
_conn: sqlite3.Connection | None = None


def db_path() -> str:
    return os.path.join(cache_dir(), "history.db")


def _connection() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        os.makedirs(os.path.dirname(db_path()), exist_ok=True)
        conn = sqlite3.connect(db_path(), check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS history (
                id TEXT PRIMARY KEY,
                seq INTEGER NOT NULL,
                timestamp TEXT,
                title TEXT,
                message TEXT,
                status TEXT,
                thumbnail TEXT,
                url TEXT
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS history_seq ON history(seq)")
        conn.commit()
        _conn = conn
    return _conn


def _row(row: tuple) -> dict[str, Any]:
    keys = ("id", "seq", "timestamp", "title", "message", "status", "thumbnail", "url")
    return dict(zip(keys, row))


def add(items: list[dict[str, Any]]) -> int:
    """Insert or update entries (in the given order, last one ends up newest)."""
    with _lock:
        conn = _connection()
        seq = conn.execute("SELECT COALESCE(MAX(seq), 0) FROM history").fetchone()[0]
        for item in items:
            item_id = str(item.get("id") or "").strip()
            if not item_id:
                continue
            seq += 1
            conn.execute(
                """
                INSERT INTO history (id, seq, timestamp, title, message, status, thumbnail, url)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    seq = excluded.seq, timestamp = excluded.timestamp, title = excluded.title,
                    message = excluded.message, status = excluded.status,
                    thumbnail = excluded.thumbnail, url = excluded.url
                """,
                (
                    item_id,
                    seq,
                    str(item.get("timestamp") or ""),
                    str(item.get("title") or ""),
                    str(item.get("message") or ""),
                    str(item.get("status") or "info"),
                    str(item.get("thumbnail") or ""),
                    str(item.get("url") or ""),
                ),
            )
        conn.commit()
        return seq


def page(limit: int = 100, before: int | None = None, query: str = "") -> dict[str, Any]:
    """Newest-first page. ``before`` is the ``seq`` of the oldest entry already loaded."""
    limit = max(1, min(int(limit), 1000))
    where, params = [], []
    if before:
        where.append("seq < ?")
        params.append(int(before))
    if query.strip():
        where.append("(title LIKE ? OR message LIKE ? OR status LIKE ?)")
        like = f"%{query.strip()}%"
        params += [like, like, like]
    clause = f"WHERE {' AND '.join(where)}" if where else ""
    with _lock:
        conn = _connection()
        rows = conn.execute(
            f"SELECT id, seq, timestamp, title, message, status, thumbnail, url FROM history {clause} "
            "ORDER BY seq DESC LIMIT ?",
            (*params, limit + 1),
        ).fetchall()
        total_clause = "WHERE (title LIKE ? OR message LIKE ? OR status LIKE ?)" if query.strip() else ""
        total_params = params[-3:] if query.strip() else []
        total = conn.execute(f"SELECT COUNT(*) FROM history {total_clause}", total_params).fetchone()[0]
    items = [_row(row) for row in rows[:limit]]
    return {"items": items, "total": total, "has_more": len(rows) > limit}


def clear() -> None:
    with _lock:
        conn = _connection()
        conn.execute("DELETE FROM history")
        conn.commit()
        conn.execute("VACUUM")
