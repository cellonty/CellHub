from __future__ import annotations

from pathlib import Path

from modules import storage


class FavoritesStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._items: list[str] = self._load()

    def _load(self) -> list[str]:
        data = storage.read_json(self.path, [])
        if not isinstance(data, list):
            return []
        return [str(item) for item in data if item]

    def _save(self) -> None:
        if not storage.write_json(self.path, self._items):
            storage.logger.warning("Could not save favorites to %s", self.path)

    def all(self) -> set[str]:
        return set(self._items)

    def is_favorite(self, uid: str) -> bool:
        return str(uid) in self._items

    def toggle(self, uid: str) -> bool:
        uid = str(uid)
        if uid in self._items:
            self._items.remove(uid)
            result = False
        else:
            self._items.append(uid)
            result = True
        self._save()
        return result

    def clear(self) -> None:
        self._items.clear()
        self._save()
