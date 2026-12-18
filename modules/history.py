from __future__ import annotations

from pathlib import Path

from modules import storage

MAX_ENTRIES = 100


class DownloadHistory:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._entries: list[dict] = self._load()

    def _load(self) -> list[dict]:
        data = storage.read_json(self.path, [])
        if not isinstance(data, list):
            return []
        return [entry for entry in data if isinstance(entry, dict)]

    def _save(self) -> None:
        if not storage.write_json(self.path, self._entries):
            storage.logger.warning("Could not save download history to %s", self.path)

    def entries(self) -> list[dict]:
        return [dict(entry) for entry in self._entries]

    def add(self, entry: dict) -> None:
        self._entries.insert(0, dict(entry))
        del self._entries[MAX_ENTRIES:]
        self._save()

    def clear(self) -> None:
        self._entries.clear()
        self._save()
