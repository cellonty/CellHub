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
    "bg_main": "#0E1015",
    "bg_sidebar": "#12151C",
    "bg_card": "#181C24",
    "bg_card_alt": "#1D222C",
    "bg_hover": "#242A36",
    "bg_input": "#151920",
    "border": "#252B36",
    "border_strong": "#343C4A",
    "accent": "#3472E0",
    "accent_hover": "#4A85EE",
    "accent_pressed": "#2A5FC0",
    "link": "#7DADFF",
    "accent_soft": "rgba(52, 114, 224, 0.20)",
    "text_primary": "#F2F5FB",
    "text_secondary": "#9BA5B7",
    "text_muted": "#7B8699",
    "on_accent": "#FFFFFF",
    "success": "#3DD68C",
    "success_soft": "rgba(61, 214, 140, 0.14)",
    "warning": "#F5B94A",
    "warning_soft": "rgba(245, 185, 74, 0.14)",
    "error": "#FF6B81",
    "error_soft": "rgba(255, 107, 129, 0.14)",
    "star": "#FFC94D",
    "chip_bg": "#212734",
    "scrollbar": "#333B4A",
    "scrollbar_hover": "#4C8DFF",
    "badge_bakkes": "#8A5CF6",
    "badge_leth": "#F08A3C",
    "badge_workshop": "#3B82F6",
    "badge_text": "#FFFFFF",
    "card_image_bg": "#0B0D11",
    "hero_glow": "rgba(76, 141, 255, 0.10)",
    "shadow": "rgba(0, 0, 0, 110)",
}
CARD_WIDTH = 280
