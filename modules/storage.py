from __future__ import annotations

from datetime import datetime
import json
import logging
import os
import shutil
from pathlib import Path

APP_VERSION = "1.2.2"
SCHEMA_VERSION = 3

logger = logging.getLogger(__name__)

DEFAULT_SETTINGS = {
    "schema_version": SCHEMA_VERSION,
    "app_version": APP_VERSION,
    "language": "en",
    "game_path": "",
    "page_size": 24,
    "auto_restore": False,
}


def _process_identity(pid: int) -> tuple[int, str] | None:
    """Время старта и имя процесса: PID в Windows переиспользуется."""
    try:
        import psutil

        if not psutil.pid_exists(pid):
            return None
        process = psutil.Process(pid)
        return int(process.create_time()), (process.name() or "").lower()
    except Exception:
        return None


def process_alive(pid: int) -> bool:
    return _process_identity(pid) is not None


def _lock_owner_is_running(content: list[str]) -> bool:
    if not content or not content[0].isdigit():
        return False
    pid = int(content[0])
    stored_time = int(content[1]) if len(content) > 1 and content[1].isdigit() else 0
    identity = _process_identity(pid)
    if identity is None:
        return False
    create_time, name = identity
    # тот же PID мог достаться другому процессу после перезапуска
    if stored_time and abs(create_time - stored_time) > 2:
        return False
    return "cellhub" in name or "python" in name


def acquire_instance_lock(app_data: Path) -> bool:
    lock_path = Path(app_data) / "instance.lock"
    pid = os.getpid()
    identity = _process_identity(pid)
    payload = f"{pid} {identity[0] if identity else 0}\n"
    try:
        if lock_path.exists():
            content = lock_path.read_text(encoding="utf-8", errors="ignore").split()
            owner_pid = int(content[0]) if content and content[0].isdigit() else 0
            if owner_pid and owner_pid != pid and _lock_owner_is_running(content):
                return False
            logger.info("Stale instance lock removed (pid %s)", owner_pid or "?")
        lock_path.write_text(payload, encoding="utf-8")
        return True
    except OSError as exc:
        logger.warning("Could not write instance lock: %s", exc)
        return True


def release_instance_lock(app_data: Path) -> None:
    lock_path = Path(app_data) / "instance.lock"
    try:
        if lock_path.exists():
            content = lock_path.read_text(encoding="utf-8", errors="ignore").split()
            if content and content[0].isdigit() and int(content[0]) == os.getpid():
                lock_path.unlink()
    except OSError:
        pass


def read_json(path: Path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def write_json(path: Path, data) -> bool:
    target = Path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_suffix(target.suffix + ".tmp")
        temp.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        if target.exists():
            shutil.copy2(target, target.with_suffix(target.suffix + ".bak"))
        os.replace(temp, target)
        return True
    except (OSError, TypeError) as exc:
        logger.error("Could not write %s: %s", target, exc)
        return False


def ensure_layout(app_data: Path) -> dict[str, Path]:
    layout = {
        "root": Path(app_data),
        "maps": Path(app_data) / "maps",
        "backups": Path(app_data) / "backups",
        "previews": Path(app_data) / "previews",
    }
    for path in layout.values():
        path.mkdir(parents=True, exist_ok=True)
    return layout


def load_settings(path: Path) -> dict:
    settings = dict(DEFAULT_SETTINGS)
    stored = read_json(path, {})
    if isinstance(stored, dict):
        settings.update({key: value for key, value in stored.items() if value is not None})
    settings["schema_version"] = SCHEMA_VERSION
    settings["app_version"] = APP_VERSION
    settings.setdefault("language", DEFAULT_SETTINGS["language"])
    return settings


def save_settings(path: Path, settings: dict) -> bool:
    payload = dict(settings)
    payload["schema_version"] = SCHEMA_VERSION
    payload["app_version"] = APP_VERSION
    payload["updated_at"] = datetime.now().isoformat()
    return write_json(path, payload)


def migrate(app_data: Path, settings_path: Path) -> list[str]:
    actions: list[str] = []
    again = ensure_layout(app_data)

    legacy_steamcmd = again["root"] / "steamcmd"
    if legacy_steamcmd.exists():
        try:
            shutil.rmtree(legacy_steamcmd)
            actions.append("removed legacy steamcmd folder")
        except OSError as exc:
            logger.warning("Could not remove legacy steamcmd folder: %s", exc)

    for directory in again["maps"].iterdir():
        if not directory.is_dir():
            continue
        if any(directory.iterdir()):
            continue
        try:
            directory.rmdir()
            actions.append(f"removed empty map folder {directory.name}")
        except OSError:
            pass

    if not settings_path.exists():
        save_settings(settings_path, dict(DEFAULT_SETTINGS))
        actions.append("created settings.json with defaults")
        return actions

    stored = read_json(settings_path, {})
    if not isinstance(stored, dict):
        save_settings(settings_path, dict(DEFAULT_SETTINGS))
        actions.append("recreated corrupt settings.json")
        return actions

    version = int(stored.get("schema_version") or 1)
    if version < SCHEMA_VERSION:
        merged = dict(DEFAULT_SETTINGS)
        merged.update(stored)
        save_settings(settings_path, merged)
        actions.append(f"migrated settings from schema {version} to {SCHEMA_VERSION}")
    elif stored.get("app_version") != APP_VERSION:
        # метаданные обновляем, чтобы по settings.json было видно реальную версию
        refreshed = dict(stored)
        refresh_settings = save_settings(settings_path, refreshed)
        if refresh_settings:
            actions.append(f"recorded app version {APP_VERSION}")

    return actions


def data_summary(app_data: Path) -> dict:
    root = Path(app_data)
    maps_dir = root / "maps"
    backups_dir = root / "backups"
    maps = 0
    for directory in maps_dir.iterdir() if maps_dir.exists() else []:
        if directory.is_dir() and (directory / "info.json").exists():
            maps += 1
    backups = len(list(backups_dir.glob("*.bak"))) if backups_dir.exists() else 0
    size = 0
    for path in root.rglob("*"):
        if path.is_file():
            try:
                size += path.stat().st_size
            except OSError:
                pass
    return {
        "root": str(root),
        "maps": maps,
        "backups": backups,
        "size_bytes": size,
    }
