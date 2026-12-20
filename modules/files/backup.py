from __future__ import annotations

from datetime import datetime
import json
import logging
import re
import shutil
from pathlib import Path

DEFAULT_SLOT = "Labs_Underpass_P.upk"
SLOT_RE = re.compile(r"^Labs_.+_P\.upk$", re.IGNORECASE)
EXCLUDED = ("oob", "mapimage", "sfx")

logger = logging.getLogger(__name__)

SUGGESTIONS = (
    ("doublegoal", "Labs_DoubleGoal_P.upk"),
    ("double_goal", "Labs_DoubleGoal_P.upk"),
    ("cosmic", "Labs_Cosmic_P.upk"),
    ("utopia", "Labs_Utopia_P.upk"),
    ("basin", "Labs_Basin_P.upk"),
    ("corridor", "Labs_Corridor_P.upk"),
    ("octagon", "Labs_Octagon_P.upk"),
    ("pillarwings", "Labs_PillarWings_P.upk"),
    ("wings", "Labs_PillarWings_P.upk"),
    ("pillarheat", "Labs_PillarHeat_P.upk"),
    ("pillarglass", "Labs_PillarGlass_P.upk"),
    ("galleon", "Labs_Galleon_P.upk"),
    ("circlepillars", "Labs_CirclePillars_P.upk"),
    ("holyfield", "Labs_Holyfield_P.upk"),
)


def slot_display_name(slot: str) -> str:
    name = slot[:-4] if slot.lower().endswith(".upk") else slot
    if name.lower().startswith("labs_"):
        name = name[5:]
    if name.lower().endswith("_p"):
        name = name[:-2]
    return name.replace("_", " ")


def suggest_slot(map_name: str, available: list[str]) -> str:
    normalized = re.sub(r"[^a-z0-9]", "", (map_name or "").lower())
    for key, slot in SUGGESTIONS:
        if key in normalized and slot in available:
            return slot
    if DEFAULT_SLOT in available:
        return DEFAULT_SLOT
    return available[0] if available else DEFAULT_SLOT


BACKUP_MANIFEST = "backups.json"


class SlotManager:
    def __init__(self, game_root: Path | None, backup_dir: Path):
        self.game_root = Path(game_root) if game_root else None
        self.backup_dir = Path(backup_dir)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self._hash_cache: dict[tuple[str, int, float], str] = {}
        self._manifest: dict[str, dict] = self._load_manifest()

    @property
    def manifest_path(self) -> Path:
        return self.backup_dir / BACKUP_MANIFEST

    def _load_manifest(self) -> dict[str, dict]:
        from modules.storage import read_json

        data = read_json(self.manifest_path, {})
        if not isinstance(data, dict):
            return {}
        return {str(key): value for key, value in data.items() if isinstance(value, dict)}

    def _save_manifest(self) -> None:
        from modules.storage import write_json

        write_json(self.manifest_path, self._manifest)

    def backup_record(self, slot: str) -> dict:
        return dict(self._manifest.get(str(slot)) or {})

    def backup_state(self, slot: str) -> str:
        backup = self.backup_path(slot)
        if not backup.exists():
            return "missing" if str(slot) in self._manifest else "none"
        record = self.backup_record(slot)
        expected = str(record.get("sha1") or "")
        if not expected:
            return "unverified"
        try:
            actual = self.cached_hash(backup)
        except OSError:
            return "corrupt"
        return "ok" if actual == expected else "corrupt"

    def backup_is_stale(self, slot: str) -> bool:
        backup = self.backup_path(slot)
        current = self.slot_path(slot)
        if not backup.exists() or current is None or not current.exists():
            return False
        try:
            return self.cached_hash(backup) != self.cached_hash(current)
        except OSError:
            return False

    def refresh_backup(self, slot: str) -> bool:
        source = self.slot_path(slot)
        if source is None or not source.exists():
            return False
        try:
            shutil.copy2(source, self.backup_path(slot))
        except OSError as exc:
            logger.error("Could not refresh backup %s: %s", slot, exc)
            return False
        self._hash_cache.clear()
        self._record_backup(slot, "refreshed")
        return True

    def _record_backup(self, slot: str, reason: str = "created") -> None:
        backup = self.backup_path(slot)
        try:
            stat = backup.stat()
            digest = self.file_hash(backup)
        except OSError:
            return
        self._manifest[str(slot)] = {
            "sha1": digest,
            "size": stat.st_size,
            "reason": reason,
            "created_at": datetime.now().isoformat(),
        }
        self._save_manifest()

    @staticmethod
    def file_hash(path: Path) -> str:
        import hashlib

        digest = hashlib.sha1()
        with Path(path).open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def cached_hash(self, path: Path) -> str:
        path = Path(path)
        try:
            stat = path.stat()
        except OSError:
            return ""
        key = (str(path), stat.st_size, stat.st_mtime)
        cached = self._hash_cache.get(key)
        if cached is None:
            cached = self.file_hash(path)
            self._hash_cache[key] = cached
        return cached

    def file_matches(self, slot: str, source_file: Path) -> bool:
        slot_path = self.slot_path(slot)
        source = Path(source_file)
        if slot_path is None or not slot_path.exists() or not source.exists():
            return False
        try:
            if slot_path.stat().st_size != source.stat().st_size:
                return False
        except OSError:
            return False
        return self.cached_hash(slot_path) == self.cached_hash(source)

    @property
    def cooked_dir(self) -> Path | None:
        if self.game_root is None:
            return None
        return self.game_root / "TAGame" / "CookedPCConsole"

    def available_slots(self) -> list[str]:
        cooked = self.cooked_dir
        if cooked is None or not cooked.exists():
            return []
        slots = []
        for entry in cooked.iterdir():
            if not entry.is_file() or not SLOT_RE.match(entry.name):
                continue
            lower = entry.name.lower()
            if any(marker in lower for marker in EXCLUDED):
                continue
            slots.append(entry.name)
        return sorted(slots)

    def slot_path(self, slot: str) -> Path | None:
        cooked = self.cooked_dir
        if cooked is None:
            return None
        return cooked / slot

    def backup_path(self, slot: str) -> Path:
        return self.backup_dir / f"{slot}.bak"

    def has_backup(self, slot: str) -> bool:
        return self.backup_path(slot).exists()

    def create_backup(self, slot: str) -> bool:
        if self.has_backup(slot):
            state = self.backup_state(slot)
            if state == "corrupt":
                logger.error("Backup of %s is corrupt, refusing to use it", slot)
                return False
            if state == "unverified" and not self.backup_record(slot):
                self._record_backup(slot, "existing")
            return state in ("ok", "unverified")
        source = self.slot_path(slot)
        if source is None or not source.exists():
            logger.error("Slot file not found: %s", slot)
            return False
        try:
            shutil.copy2(source, self.backup_path(slot))
        except OSError as exc:
            logger.error("Could not back up %s: %s", slot, exc)
            return False
        self._record_backup(slot, "created")
        return True

    def is_customized(self, slot: str) -> bool:
        backup = self.backup_path(slot)
        current = self.slot_path(slot)
        if not backup.exists() or current is None or not current.exists():
            return False
        try:
            if current.stat().st_size != backup.stat().st_size:
                return True
            return current.read_bytes() != backup.read_bytes()
        except OSError:
            return False

    def verified_slots(self) -> list[str]:
        return [slot for slot in self.available_slots() if self.backup_state(slot) in ("ok", "unverified")]

    def customized_slots(self) -> list[str]:
        return [slot for slot in self.available_slots() if self.is_customized(slot)]

    def activate(self, slot: str, source_file: Path) -> bool:
        if not self.create_backup(slot):
            return False
        target = self.slot_path(slot)
        if target is None:
            return False
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(source_file), target)
            self._hash_cache.clear()
            return True
        except OSError as exc:
            logger.error("Could not write %s: %s", slot, exc)
            return False

    def restore(self, slot: str) -> bool:
        backup = self.backup_path(slot)
        target = self.slot_path(slot)
        if not backup.exists() or target is None:
            return False
        state = self.backup_state(slot)
        if state == "corrupt":
            logger.error("Backup of %s is corrupt, refusing to restore it", slot)
            return False
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(backup, target)
            self._hash_cache.clear()
            if state == "ok":
                expected = str(self.backup_record(slot).get("sha1") or "")
                if expected and self.file_hash(target) != expected:
                    logger.error("Restored slot %s failed integrity verification", slot)
                    return False
            return True
        except OSError as exc:
            logger.error("Could not restore %s: %s", slot, exc)
            return False

    def restore_all(self) -> int:
        restored = 0
        for slot in self.customized_slots():
            if self.restore(slot):
                restored += 1
        return restored


class MapFileManager:
    def __init__(self, maps_dir: Path, slots: SlotManager):
        self.maps_dir = Path(maps_dir)
        self.slots = slots
        self.maps_dir.mkdir(parents=True, exist_ok=True)

    def map_dir(self, item_id: str) -> Path:
        return self.maps_dir / str(item_id)

    def save_map_info(self, item_id: str, info: dict, rebuild: bool = True) -> bool:
        from modules.storage import write_json

        directory = self.map_dir(item_id)
        directory.mkdir(parents=True, exist_ok=True)
        saved = write_json(directory / "info.json", info)
        if saved and rebuild:
            self.rebuild_index()
        return saved

    def rebuild_index(self) -> None:
        from modules.storage import APP_VERSION, SCHEMA_VERSION, write_json

        maps = []
        active_slots: dict[str, str] = {}
        for directory in sorted(self.maps_dir.iterdir()):
            if not directory.is_dir():
                continue
            info = self.load_map_info(directory.name)
            if not info:
                continue
            files = self.map_files(directory.name)
            slot = info.get("active_slot")
            if slot and (not files or not self.slots.file_matches(slot, files[0])):
                slot = None
            if slot:
                active_slots[slot] = str(info.get("name") or directory.name)
            maps.append(
                {
                    "id": str(info.get("id") or directory.name),
                    "name": info.get("name"),
                    "author": info.get("author"),
                    "source": info.get("source"),
                    "active_slot": slot,
                    "file": files[0].name if files else None,
                    "size_bytes": sum(
                        path.stat().st_size for path in directory.rglob("*") if path.is_file()
                    ),
                    "downloaded_at": info.get("downloaded_at"),
                }
            )
        payload = {
            "schema_version": SCHEMA_VERSION,
            "app_version": APP_VERSION,
            "updated_at": datetime.now().isoformat(),
            "maps_count": len(maps),
            "active_slots": active_slots,
            "maps": maps,
        }
        write_json(self.maps_dir.parent / "library.json", payload)

    def load_map_info(self, item_id: str) -> dict:
        try:
            path = self.map_dir(item_id) / "info.json"
            return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def save_preview_image(self, item_id: str, image_data: bytes) -> bool:
        try:
            directory = self.map_dir(item_id)
            directory.mkdir(parents=True, exist_ok=True)
            (directory / "preview.jpg").write_bytes(image_data)
            return True
        except OSError:
            return False

    def get_preview_path(self, item_id: str) -> Path:
        return self.map_dir(item_id) / "preview.jpg"

    def map_files(self, item_id: str) -> list[Path]:
        directory = self.map_dir(item_id)
        if not directory.exists():
            return []
        return sorted(directory.glob("*.upk")) + sorted(directory.glob("*.udk"))

    def activate_map(self, item_id: str, slot: str) -> bool:
        files = self.map_files(item_id)
        if not files:
            logger.error("No map file in %s", self.map_dir(item_id))
            return False

        info = self.load_map_info(item_id)

        old_slot = info.get("active_slot")
        if old_slot and old_slot != slot:
            owner = self.slot_owner(old_slot)
            if owner is not None and str(owner.get("id")) == str(item_id):
                self.slots.restore(old_slot)

        previous = self.slot_owner(slot)
        if previous is not None and str(previous.get("id")) != str(item_id):
            previous["last_slot"] = slot
            previous.pop("active_slot", None)
            self.save_map_info(str(previous.get("id")), previous, rebuild=False)

        if not self.slots.activate(slot, files[0]):
            return False
        info["active_slot"] = slot
        info["activated_at"] = datetime.now().isoformat()
        self.save_map_info(item_id, info)
        return True

    def slot_owner(self, slot: str) -> dict | None:
        for info in self.get_all_maps():
            if info.get("active_slot") != slot:
                continue
            files = self.map_files(str(info.get("id")))
            if files and self.slots.file_matches(slot, files[0]):
                return info
        return None

    def active_owners(self) -> dict[str, str]:
        owners: dict[str, str] = {}
        for info in self.get_all_maps():
            slot = info.get("active_slot")
            if not slot or slot in owners:
                continue
            files = self.map_files(str(info.get("id")))
            if files and self.slots.file_matches(slot, files[0]):
                owners[slot] = str(info.get("name") or info.get("id"))
        return owners

    def active_slots_by_map(self) -> dict[str, str]:
        result: dict[str, str] = {}
        for info in self.get_all_maps():
            slot = info.get("active_slot")
            if not slot:
                continue
            files = self.map_files(str(info.get("id")))
            if files and self.slots.file_matches(slot, files[0]):
                result[str(info.get("id"))] = slot
        return result

    def installed_names(self) -> set[str]:
        import re

        names: set[str] = set()
        for info in self.get_all_maps():
            name = str(info.get("name") or "").lower()
            if name:
                names.add(re.sub(r"[^\w]+", "", name))
        return names

    def deactivate_map(self, item_id: str | None = None) -> int:
        if item_id is None:
            return self.slots.restore_all()
        info = self.load_map_info(item_id)
        slot = info.get("active_slot")
        restored = 0
        if slot and self.slots.restore(slot):
            restored = 1
            info["last_slot"] = slot
            info.pop("active_slot", None)
            self.save_map_info(item_id, info)
        elif not slot:
            info.pop("active_slot", None)
            self.save_map_info(item_id, info)
        return restored

    def deactivate_all(self) -> int:
        restored = 0
        handled: set[str] = set()
        for info in self.get_all_maps():
            slot = info.get("active_slot")
            if slot is None:
                continue
            if slot in handled:
                continue
            handled.add(slot)
            if not self.slots.restore(slot):
                logger.error("Could not restore original slot %s", slot)
                continue
            restored += 1
            info.pop("active_slot", None)
            info["last_slot"] = slot
            self.save_map_info(str(info.get("id")), info, rebuild=False)
        for slot in self.slots.customized_slots():
            if slot in handled:
                continue
            if self.slots.restore(slot):
                restored += 1
        if restored:
            self.rebuild_index()
        return restored

    def active_slot_of(self, item_id: str) -> str | None:
        slot = self.load_map_info(item_id).get("active_slot")
        if slot and self.slots.is_customized(slot):
            return slot
        return None

    def delete_map(self, item_id: str) -> bool:
        directory = self.map_dir(item_id)
        if not directory.exists():
            return False
        self.deactivate_map(item_id)
        try:
            shutil.rmtree(directory)
            return True
        except OSError:
            return False

    def get_all_maps(self) -> list[dict]:
        maps = []
        for directory in self.maps_dir.iterdir():
            if directory.is_dir():
                info = self.load_map_info(directory.name)
                if info:
                    info.setdefault("id", directory.name)
                    maps.append(info)
        return maps

    def reconcile_slots(self) -> list[dict]:
        issues: list[dict] = []
        for info in self.get_all_maps():
            item_id = str(info.get("id"))
            slot = str(info.get("active_slot") or "")
            if not slot:
                continue
            files = self.map_files(item_id)
            still_active = bool(files) and self.slots.file_matches(slot, files[0])
            if still_active:
                if self.slots.backup_is_stale(slot):
                    issues.append(
                        {
                            "id": item_id,
                            "name": str(info.get("name") or item_id),
                            "slot": slot,
                            "state": "backup_stale",
                        }
                    )
                continue
            info["last_slot"] = slot
            info["slot_state"] = "replaced"
            info.pop("active_slot", None)
            self.save_map_info(item_id, info, rebuild=False)
            issues.append(
                {
                    "id": item_id,
                    "name": str(info.get("name") or item_id),
                    "slot": slot,
                    "state": "replaced",
                }
            )
        if issues:
            self.rebuild_index()
        return issues

    def stale_backups(self) -> list[str]:
        return [slot for slot in self.slots.available_slots() if self.slots.backup_is_stale(slot)]

    def get_map_size(self, item_id: str) -> int:
        directory = self.map_dir(item_id)
        if not directory.exists():
            return 0
        return sum(file.stat().st_size for file in directory.rglob("*") if file.is_file())
