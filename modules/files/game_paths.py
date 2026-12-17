from __future__ import annotations

import json
import logging
import string
import subprocess
import time
from pathlib import Path

from i18n import tr

logger = logging.getLogger(__name__)

GAME_FOLDER_NAMES = ("rocketleague", "RocketLeague", "Rocket League")
COMMON_ROOTS = (
    "Program Files\\Epic Games",
    "Program Files (x86)\\Epic Games",
    "Epic Games",
    "Games",
    "Program Files\\Steam\\steamapps\\common",
    "SteamLibrary\\steamapps\\common",
    "Games\\SteamLibrary\\steamapps\\common",
)


class GamePathFinder:
    @staticmethod
    def find_epic_games_path(time_budget: float = 6.0) -> Path | None:
        started = time.monotonic()

        for finder in (
            GamePathFinder._find_in_epic_manifests,
            GamePathFinder._find_in_steam,
        ):
            found = finder()
            if found:
                return found

        found = GamePathFinder._scan_drives(started, time_budget)
        if found:
            return found

        logger.info("Game folder was not found automatically")
        return None

    @staticmethod
    def _find_in_epic_manifests() -> Path | None:
        manifests_candidates = [
            Path(r"C:\ProgramData\Epic\EpicGamesLauncher\Data\Manifests"),
            Path.home() / "AppData/Local/EpicGamesLauncher/Saved/Data/Manifests",
        ]
        for manifests_dir in manifests_candidates:
            found = GamePathFinder.find_in_manifests(manifests_dir)
            if found:
                return found
        return None

    @staticmethod
    def _find_in_steam() -> Path | None:
        libraries = []
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
                steam_path, _ = winreg.QueryValueEx(key, "SteamPath")
                if steam_path:
                    libraries.append(Path(steam_path))
        except (ImportError, OSError):
            pass

        for base in list(libraries):
            vdf = base / "steamapps" / "libraryfolders.vdf"
            if not vdf.exists():
                continue
            try:
                text = vdf.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for line in text.splitlines():
                if '"path"' not in line:
                    continue
                parts = line.split('"')
                if len(parts) >= 4:
                    libraries.append(Path(parts[3].replace("\\\\", "\\")))

        for library in libraries:
            for name in GAME_FOLDER_NAMES:
                candidate = library / "steamapps" / "common" / name
                if GamePathFinder.validate_game_path(candidate):
                    return candidate
        return None

    @staticmethod
    def _scan_drives(started: float, time_budget: float) -> Path | None:
        for letter in string.ascii_uppercase:
            drive = Path(f"{letter}:\\")
            if not drive.exists():
                continue
            for root_name in COMMON_ROOTS:
                root = drive / root_name
                if not root.is_dir():
                    continue
                for folder_name in GAME_FOLDER_NAMES:
                    candidate = root / folder_name
                    if GamePathFinder.validate_game_path(candidate):
                        return candidate

        for letter in string.ascii_uppercase:
            if time.monotonic() - started > time_budget:
                return None
            drive = Path(f"{letter}:\\")
            if not drive.exists():
                continue
            try:
                children = list(drive.iterdir())
            except OSError:
                continue
            for child in children:
                if time.monotonic() - started > time_budget:
                    return None
                if not child.is_dir():
                    continue
                for folder_name in GAME_FOLDER_NAMES:
                    candidate = child / folder_name
                    if GamePathFinder.validate_game_path(candidate):
                        return candidate
        return None

    @staticmethod
    def find_in_manifests(manifests_dir: Path) -> Path | None:
        if not manifests_dir.exists():
            return None
        for manifest_file in manifests_dir.glob("*.item"):
            try:
                data = json.loads(manifest_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            app_name = str(data.get("AppName", "")).lower()
            display_name = str(data.get("DisplayName", "")).lower()
            if "rocket" not in app_name and "rocket" not in display_name:
                continue
            location = data.get("InstallLocation")
            candidate = Path(location) if location else None
            if candidate and candidate.exists():
                return candidate
        return None

    @staticmethod
    def validate_game_path(game_path: Path | str | None) -> bool:
        if not game_path:
            return False
        root = Path(game_path)
        if (root / "TAGame" / "CookedPCConsole").exists():
            return True
        return (root / "Binaries" / "Win64" / "RocketLeague.exe").exists()

    @staticmethod
    def find_original_map_file(game_path: Path | str) -> Path | None:
        target = Path(game_path) / "TAGame" / "CookedPCConsole" / "Labs_Underpass_P.upk"
        return target if target.exists() else None

    @staticmethod
    def find_launcher(game_path: Path | str) -> Path | None:
        binaries = Path(game_path) / "Binaries" / "Win64"
        for name in ("RocketLeague.exe", "RocketLeague_EAC.exe", "Launcher.exe"):
            candidate = binaries / name
            if candidate.exists():
                return candidate
        return None

    @staticmethod
    def launch_game(game_path: Path | str) -> tuple[bool, str]:
        launcher = GamePathFinder.find_launcher(game_path)
        if launcher is None:
            return False, tr("error.launcher_missing")
        try:
            subprocess.Popen([str(launcher)], cwd=str(launcher.parent), close_fds=True)
            return True, launcher.name
        except OSError as exc:
            return False, tr("error.launch_failed", error=exc)
