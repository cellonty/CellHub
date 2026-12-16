from __future__ import annotations

import time
from typing import Any


class DownloadManager:
    def __init__(self):
        self.downloads: dict[str, dict[str, Any]] = {}
        self.active_downloads: set[str] = set()
        self._cancelled: set[str] = set()

    def add_download(self, item_id: str, name: str) -> bool:
        existing = self.downloads.get(item_id)
        if existing is not None and existing.get("status") not in (
            "completed",
            "error",
            "cancelled",
        ):
            return False
        self._cancelled.discard(item_id)
        self.downloads[item_id] = {
            "id": item_id,
            "name": name,
            "progress": 0.0,
            "status": "queued",
            "error": None,
            "downloaded": 0,
            "total": 0,
            "speed": 0.0,
            "updated": time.monotonic(),
        }
        return True

    def remove_download(self, item_id: str) -> bool:
        existed = item_id in self.downloads
        self.downloads.pop(item_id, None)
        self.active_downloads.discard(item_id)
        self._cancelled.discard(item_id)
        return existed

    def clear_finished(self) -> None:
        for item_id in [
            key
            for key, item in self.downloads.items()
            if item["status"] in ("completed", "error", "cancelled")
        ]:
            self.downloads.pop(item_id, None)
            self.active_downloads.discard(item_id)

    def update_progress(
        self, item_id: str, progress: float, status: str, error: str | None = None
    ) -> bool:
        if item_id not in self.downloads:
            return False
        item = self.downloads[item_id]
        item["progress"] = max(0.0, min(100.0, float(progress)))
        item["status"] = status
        if error is not None:
            item["error"] = error
        return True

    def update_transfer(
        self, item_id: str, downloaded: int, total: int, progress: float | None = None
    ) -> None:
        if item_id not in self.downloads:
            return
        item = self.downloads[item_id]
        now = time.monotonic()
        elapsed = max(1e-3, now - item["updated"])
        delta = max(0, int(downloaded) - int(item.get("downloaded") or 0))
        if delta > 0:
            instant = delta / elapsed
            previous = float(item.get("speed") or 0.0)
            item["speed"] = instant if previous <= 0 else previous * 0.7 + instant * 0.3
        item["downloaded"] = int(downloaded)
        item["total"] = int(total)
        item["updated"] = now
        if progress is not None:
            item["progress"] = max(0.0, min(100.0, float(progress)))

    def get_download(self, item_id: str) -> dict | None:
        item = self.downloads.get(item_id)
        return dict(item) if item else None

    def get_all_downloads(self) -> list[dict]:
        order = {"downloading": 0, "queued": 1, "extracting": 2, "completed": 3, "cancelled": 4, "error": 5}
        items = [dict(item) for item in self.downloads.values()]
        return sorted(items, key=lambda item: (order.get(item["status"], 9), item["name"]))

    def is_downloading(self, item_id: str) -> bool:
        return item_id in self.active_downloads

    def set_active(self, item_id: str) -> None:
        self.active_downloads.add(item_id)
        if item_id in self.downloads:
            self.downloads[item_id]["updated"] = time.monotonic()
            self.downloads[item_id]["downloaded"] = 0
        self.update_progress(item_id, 0.0, "downloading")

    def set_inactive(self, item_id: str) -> None:
        self.active_downloads.discard(item_id)

    def cancel(self, item_id: str) -> None:
        self._cancelled.add(item_id)
        if item_id in self.downloads:
            self.downloads[item_id]["status"] = "cancelled"

    def is_cancelled(self, item_id: str) -> bool:
        return item_id in self._cancelled

    def get_active_downloads_count(self) -> int:
        return len(self.active_downloads)
