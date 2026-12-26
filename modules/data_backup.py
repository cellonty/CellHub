"""Export and import of CellHub user data (favorites, history, settings subset)."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

EXPORT_VERSION = 1


def build_export(
    favorites: list[str],
    history: list[dict],
    library: list[dict],
    settings: dict | None = None,
) -> dict:
    safe_settings = {}
    for key in ("language", "game_path", "auto_restore"):
        if settings and key in settings:
            safe_settings[key] = settings[key]
    return {
        "format": "cellhub-backup",
        "version": EXPORT_VERSION,
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "favorites": sorted({str(item) for item in favorites if str(item)}),
        "history": [dict(item) for item in history if isinstance(item, dict)][:100],
        "library": [
            {
                "id": str(item.get("id") or ""),
                "name": str(item.get("name") or ""),
                "author": str(item.get("author") or ""),
            }
            for item in library
            if str(item.get("id") or "")
        ],
        "settings": safe_settings,
    }


def export_to_file(path: str | Path, payload: dict) -> bool:
    target = Path(path)
    try:
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    except OSError:
        return False


def validate_import(data) -> tuple[bool, str]:
    if not isinstance(data, dict) or data.get("format") != "cellhub-backup":
        return False, "not_cellhub"
    if int(data.get("version") or 0) > EXPORT_VERSION:
        return False, "newer_version"
    favorites = data.get("favorites")
    history = data.get("history")
    if not isinstance(favorites, list) or not isinstance(history, list):
        return False, "invalid_shape"
    if not all(isinstance(item, str) for item in favorites):
        return False, "invalid_favorites"
    if not all(isinstance(item, dict) for item in history):
        return False, "invalid_history"
    return True, ""


def parse_import(path: str | Path) -> tuple[dict | None, str]:
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None, "unreadable"
    ok, reason = validate_import(raw)
    if not ok:
        return None, reason
    return raw, ""


def merge_favorites(existing: set[str], imported: list[str], replace: bool = False) -> set[str]:
    incoming = {str(item) for item in imported if str(item)}
    return incoming if replace else set(existing) | incoming


def merge_history(existing: list[dict], imported: list[dict], replace: bool = False) -> list[dict]:
    incoming = [dict(item) for item in imported if isinstance(item, dict)][:100]
    if replace:
        return incoming
    seen = set()
    merged = []
    for entry in list(existing) + incoming:
        key = (str(entry.get("uid") or ""), str(entry.get("status") or ""), str(entry.get("timestamp") or ""))
        if key in seen:
            continue
        seen.add(key)
        merged.append(entry)
    merged.sort(key=lambda item: str(item.get("timestamp") or ""), reverse=True)
    return merged[:100]
