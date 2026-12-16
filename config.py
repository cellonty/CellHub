from dataclasses import dataclass
import os
import sys
from pathlib import Path


def resource_path(*parts: str) -> Path:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base).joinpath(*parts)
    return Path(__file__).resolve().parent.joinpath(*parts)

APP_NAME = "CellHub"


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _is_writable(directory: Path) -> bool:
    try:
        directory.mkdir(parents=True, exist_ok=True)
        probe = directory / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def _pick_data_dir() -> Path:
    candidates = [Path(os.environ.get("APPDATA", Path.home())) / APP_NAME]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / APP_NAME)
    candidates.append(_base_dir() / "CellHubData")
    for candidate in candidates:
        if _is_writable(candidate):
            return candidate
    return candidates[0]


APP_DATA = _pick_data_dir()
MAPS_DIR = APP_DATA / "maps"
BACKUP_DIR = APP_DATA / "backups"
for directory in (APP_DATA, MAPS_DIR, BACKUP_DIR):
    directory.mkdir(parents=True, exist_ok=True)

DEFAULT_MAP_FILE = "Labs_Underpass_P.upk"

COLORS = {
    "bg_main": "#111318",
    "bg_sidebar": "#171A21",
    "bg_card": "#20242D",
    "bg_hover": "#2B303B",
    "accent": "#3686F5",
    "accent_hover": "#57A0FF",
    "text_primary": "#F3F6FC",
    "text_secondary": "#A6B0C2",
    "success": "#32D296",
    "warning": "#F4B740",
    "error": "#FF647C",
}
CARD_WIDTH = 280
CARD_HEIGHT = 158


@dataclass
class DownloadProgress:
    item_id: str
    name: str
    progress: float = 0.0
    status: str = "queued"
    error: str | None = None
