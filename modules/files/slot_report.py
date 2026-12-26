"""Slot diagnostics for CellHub 1.2.5.

Read-only inspection of the game's arena slots, installed maps and backups.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from modules.files.backup import MapFileManager

STATUS_OK = "ok"
STATUS_REPLACED = "replaced"
STATUS_MISSING_MAP = "missing_map"
STATUS_ORPHAN_BACKUP = "orphan_backup"
STATUS_CORRUPT_BACKUP = "corrupt_backup"
STATUS_STALE_BACKUP = "stale_backup"
STATUS_MISSING_BACKUP = "missing_backup"
STATUS_UNVERIFIED_BACKUP = "unverified_backup"


def build_slot_report(manager: MapFileManager) -> dict:
    """Return a complete, read-only snapshot of slots, maps and backups."""
    slots = manager.slots
    game_root = slots.game_root
    available = slots.available_slots()
    maps = manager.get_all_maps()
    owners = manager.active_owners()
    active_by_map = manager.active_slots_by_map()
    map_by_slot: dict[str, dict] = {}
    for info in maps:
        slot = str(info.get("active_slot") or "")
        if slot:
            map_by_slot.setdefault(slot, info)

    slot_rows: list[dict] = []
    for slot in available:
        state = slots.backup_state(slot)
        backup_record = slots.backup_record(slot)
        row = {
            "slot": slot,
            "map": owners.get(slot, ""),
            "active": slot in owners,
            "backup_state": state,
            "backup_size": int(backup_record.get("size") or 0),
            "backup_created": str(backup_record.get("created_at") or ""),
            "stale": (
                slots.backup_is_stale(slot)
                if state in ("ok", "unverified") and slot not in owners
                else False
            ),
            "customized": slots.is_customized(slot),
        }
        if slot in owners:
            if state == "corrupt":
                row["status"] = STATUS_CORRUPT_BACKUP
            elif state == "missing":
                row["status"] = STATUS_MISSING_BACKUP
            elif row["stale"]:
                row["status"] = STATUS_STALE_BACKUP
            elif state == "unverified":
                row["status"] = STATUS_UNVERIFIED_BACKUP
            else:
                row["status"] = STATUS_OK
        elif state == "corrupt":
            row["status"] = STATUS_CORRUPT_BACKUP
        elif state == "missing":
            row["status"] = STATUS_MISSING_BACKUP
        elif slot in map_by_slot:
            row["status"] = STATUS_REPLACED
        elif row["customized"] and not backup_record:
            row["status"] = STATUS_ORPHAN_BACKUP
        else:
            row["status"] = ""
        slot_rows.append(row)

    map_issues: list[dict] = []
    for info in maps:
        item_id = str(info.get("id") or "")
        name = str(info.get("name") or item_id)
        files = manager.map_files(item_id)
        if not files:
            map_issues.append(
                {"id": item_id, "name": name, "slot": str(info.get("active_slot") or ""), "status": STATUS_MISSING_MAP}
            )
            continue
        slot = str(info.get("active_slot") or "")
        if slot:
            if slot not in available or not slots.file_matches(slot, files[0]):
                map_issues.append(
                    {"id": item_id, "name": name, "slot": slot, "status": STATUS_REPLACED}
                )

    counts = {
        "slots": len(slot_rows),
        "active": sum(1 for row in slot_rows if row["active"]),
        "backed_up": sum(1 for row in slot_rows if row["backup_state"] in ("ok", "unverified")),
        "problems": sum(
            1
            for row in slot_rows
            if row["status"] in (STATUS_CORRUPT_BACKUP, STATUS_MISSING_BACKUP, STATUS_STALE_BACKUP, STATUS_REPLACED, STATUS_ORPHAN_BACKUP)
        )
        + len(map_issues),
        "maps": len(maps),
        "maps_active": sum(1 for info in maps if str(info.get("id") or "") in active_by_map),
    }
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "game_root": str(game_root) if game_root else "",
        "game_found": bool(game_root and Path(game_root).exists()),
        "slots": slot_rows,
        "map_issues": map_issues,
        "counts": counts,
    }
