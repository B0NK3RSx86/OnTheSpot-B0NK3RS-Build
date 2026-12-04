# Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
"""Keep the download queue across restarts.

The queue lives in memory. This module writes a snapshot to
``<cache dir>/queue_state.json`` every few seconds while it changes (closing
the console window on Windows kills the process without a clean shutdown, so
a save only at exit would not be enough) and restores it on the next start:

* finished, failed and cancelled entries come back as they were, so the
  queue history is not lost;
* waiting entries keep their order, and entries that were downloading when
  the app was closed go to the front and restart from the beginning;
* links that were still being expanded (albums/playlists) are parsed again.

Whether downloads continue automatically is controlled by the
``resume_queue_on_start`` setting. If the queue was paused when the app was
closed, it stays paused.
"""

from __future__ import annotations

import itertools
import json
import os
import threading
import time

from . import utils
from .basemodels import QueueItem
from .constants import ItemStatus
from .otsconfig import cache_dir, config
from .runtimedata import (
    download_paused,
    download_queue,
    download_queue_lock,
    get_logger,
    parsing,
    pending,
)

logger = get_logger("queue_store")

STATE_VERSION = 1
SAVE_INTERVAL_SECONDS = 3

# Statuses that are final; everything else means "not finished yet".
_FINAL_STATUSES = {
    ItemStatus.DOWNLOADED,
    ItemStatus.ALREADY_EXISTS,
    ItemStatus.FAILED,
    ItemStatus.CANCELLED,
    ItemStatus.UNAVAILABLE,
}


def state_path() -> str:
    return os.path.join(cache_dir(), "queue_state.json")


def _snapshot() -> dict:
    with download_queue_lock:
        items = list(download_queue.values())
    pending_order = [entry.local_id for entry in pending.get_items() if isinstance(entry, QueueItem)]
    parsing_items = [entry for entry in parsing.get_items() if isinstance(entry, dict)]
    return {
        "version": STATE_VERSION,
        "paused": download_paused.is_set(),
        "items": [
            item.model_dump(mode="json")
            for item in items
            if item.item_status != ItemStatus.DELETED
        ],
        "pending_order": pending_order,
        "parsing": parsing_items,
    }


def save() -> bool:
    """Write the current queue to disk (atomically). Returns True on success."""
    try:
        payload = json.dumps(_snapshot(), ensure_ascii=False)
    except Exception:
        logger.exception("Could not serialise the download queue")
        return False
    path = state_path()
    tmp = f"{path}.tmp"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp, path)
        return True
    except OSError:
        logger.exception("Could not save the download queue to %s", path)
        return False


def restore() -> dict:
    """Load the saved queue into the in-memory queues. Call before workers start."""
    summary = {"restored": 0, "waiting": 0, "parsing": 0, "paused": False}
    path = state_path()
    if not os.path.isfile(path):
        return summary
    try:
        with open(path, encoding="utf-8") as handle:
            state = json.load(handle)
    except (OSError, ValueError):
        logger.exception("Saved download queue is unreadable; starting with an empty queue")
        return summary
    if not isinstance(state, dict) or state.get("version") != STATE_VERSION:
        return summary

    items: dict[int, QueueItem] = {}
    for raw in state.get("items", []):
        try:
            item = QueueItem.model_validate(raw)
        except Exception:
            logger.warning("Skipping unreadable saved queue entry: %s", str(raw)[:120])
            continue
        items[item.local_id] = item

    interrupted: list[QueueItem] = []  # were downloading when the app closed
    waiting: list[QueueItem] = []
    for item in items.values():
        if item.item_status in _FINAL_STATUSES:
            with download_queue_lock:
                download_queue[item.local_id] = item
        elif item.item_status == ItemStatus.WAITING:
            waiting.append(item)
        else:
            interrupted.append(item)

    # Keep the saved waiting order; unknown ones go last.
    order = {local_id: index for index, local_id in enumerate(state.get("pending_order", []))}
    waiting.sort(key=lambda entry: (order.get(entry.local_id, len(order)), entry.local_id))
    interrupted.sort(key=lambda entry: entry.local_id)
    for item in interrupted + waiting:
        item.item_status = ItemStatus.WAITING
        item.progress = 0
        item.error = ""
        pending.put_nowait(item)

    for entry in state.get("parsing", []):
        if isinstance(entry, dict) and entry.get("item_url"):
            parsing.put_nowait(entry)

    # New queue entries must not reuse restored ids.
    if items:
        utils.local_id_counter = itertools.count(max(items) + 1)

    unfinished = len(interrupted) + len(waiting) + len(state.get("parsing", []))
    if unfinished and (state.get("paused") or not config.get("resume_queue_on_start", True)):
        download_paused.set()

    summary.update(
        restored=len(items),
        waiting=len(interrupted) + len(waiting),
        parsing=len(state.get("parsing", [])),
        paused=download_paused.is_set(),
    )
    logger.info(
        "Restored download queue: %(restored)s entries, %(waiting)s still to download, "
        "%(parsing)s links to parse, paused=%(paused)s",
        summary,
    )
    return summary


class QueueSaver:
    """Background thread that saves the queue whenever it changed."""

    def __init__(self) -> None:
        self.is_running = False
        self._last = None
        self.thread = threading.Thread(target=self.run, daemon=True, name="ots-queue-saver")

    def start(self) -> None:
        self.is_running = True
        self.thread.start()

    def stop(self) -> None:
        self.is_running = False
        self.thread.join(timeout=5)
        save()

    def run(self) -> None:
        while self.is_running:
            try:
                fingerprint = json.dumps(_snapshot(), sort_keys=True, ensure_ascii=False)
                if fingerprint != self._last and save():
                    self._last = fingerprint
            except Exception:
                logger.exception("Queue autosave failed")
            for _ in range(SAVE_INTERVAL_SECONDS * 2):
                if not self.is_running:
                    break
                time.sleep(0.5)
