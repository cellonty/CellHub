"""Core logic for the CellHub setup wizard (no Qt imports here)."""
from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import winreg
from datetime import datetime
from pathlib import Path

APP_NAME = "CellHub"
APP_VERSION = "1.2.5"
APP_EXE = "CellHub.exe"
UNINSTALLER = "uninstall.exe"
ARP_KEY = "CellHub"
SETTINGS_KEY = r"Software\CellHub"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
OLD_INNO_KEY = "{8F3C1D6A-4B7E-4C2A-9E51-7A2D3B6C0F14}_is1"
FLAGS_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

TEST_ROOT = os.environ.get("CELLHUB_INSTALLER_TEST_ROOT", "").strip()
TEST_ROOT_PATH = Path(TEST_ROOT) if TEST_ROOT else None


class InstallError(Exception):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code
        self.detail = detail


class Log:
    def __init__(self, path: str | Path | None = None):
        if path:
            self.path = Path(path)
        else:
            self.path = Path(tempfile.gettempdir()) / "CellHubSetup.log"
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            self.path = Path(tempfile.gettempdir()) / "CellHubSetup.log"

    def write(self, message: str) -> None:
        try:
            with open(self.path, "a", encoding="utf-8") as handle:
                handle.write(f"{datetime.now().isoformat(timespec='seconds')} {message}\n")
        except OSError:
            pass


def resources_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent.parent


def payload_root() -> Path:
    bundled = resources_root() / "payload"
    if bundled.is_dir():
        return bundled
    fallback = Path(__file__).resolve().parent.parent / "dist" / "CellHub"
    return fallback


def license_text() -> str:
    for candidate in (
        resources_root() / "LICENSE",
        payload_root() / "LICENSE",
        Path(__file__).resolve().parent.parent / "LICENSE",
    ):
        try:
            if candidate.is_file():
                return candidate.read_text(encoding="utf-8")
        except OSError:
            continue
    return ""


def _known_folder(csidl: int) -> Path:
    try:
        buffer = ctypes.create_unicode_buffer(260)
        result = ctypes.windll.shell32.SHGetFolderPathW(0, csidl, None, 0, buffer)
        if result == 0 and buffer.value:
            return Path(buffer.value)
    except Exception:
        pass
    return Path.home()


def appdata_root() -> Path:
    if TEST_ROOT_PATH is not None:
        path = TEST_ROOT_PATH / "AppData" / "Roaming"
    else:
        path = Path(os.environ.get("APPDATA") or (_known_folder(0x001A)))
    path.mkdir(parents=True, exist_ok=True)
    return path


def local_appdata_root() -> Path:
    if TEST_ROOT_PATH is not None:
        path = TEST_ROOT_PATH / "AppData" / "Local"
    else:
        path = Path(os.environ.get("LOCALAPPDATA") or (_known_folder(0x001C)))
    path.mkdir(parents=True, exist_ok=True)
    return path


def default_install_dir() -> Path:
    return local_appdata_root() / "Programs" / APP_NAME


def start_menu_programs() -> Path:
    if TEST_ROOT_PATH is not None:
        path = TEST_ROOT_PATH / "StartMenu"
    else:
        path = _known_folder(0x0002)
    path.mkdir(parents=True, exist_ok=True)
    return path


def desktop_directory() -> Path:
    if TEST_ROOT_PATH is not None:
        path = TEST_ROOT_PATH / "Desktop"
    else:
        path = _known_folder(0x0010)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _test_state_path() -> Path:
    assert TEST_ROOT_PATH is not None
    TEST_ROOT_PATH.mkdir(parents=True, exist_ok=True)
    return TEST_ROOT_PATH / "registry_state.json"


def _load_test_state() -> dict:
    path = _test_state_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_test_state(state: dict) -> None:
    try:
        _test_state_path().write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


def read_settings() -> dict:
    if TEST_ROOT_PATH is not None:
        return dict(_load_test_state().get("settings") or {})
    result: dict = {}
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SETTINGS_KEY) as key:
            for name in ("InstallDir", "Language", "DesktopShortcut"):
                try:
                    value, _kind = winreg.QueryValueEx(key, name)
                    result[name] = value
                except FileNotFoundError:
                    pass
    except OSError:
        pass
    return result


def write_settings(install_dir: str, language: str, desktop: bool) -> None:
    if TEST_ROOT_PATH is not None:
        state = _load_test_state()
        state["settings"] = {
            "InstallDir": str(install_dir),
            "Language": language,
            "DesktopShortcut": bool(desktop),
        }
        _save_test_state(state)
        return
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, SETTINGS_KEY) as key:
            winreg.SetValueEx(key, "InstallDir", 0, winreg.REG_SZ, str(install_dir))
            winreg.SetValueEx(key, "Language", 0, winreg.REG_SZ, language)
            winreg.SetValueEx(key, "DesktopShortcut", 0, winreg.REG_DWORD, 1 if desktop else 0)
    except OSError:
        pass


def read_arp() -> dict:
    if TEST_ROOT_PATH is not None:
        return dict(_load_test_state().get("arp") or {})
    result: dict = {}
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY + "\\" + ARP_KEY) as key:
            index = 0
            while True:
                try:
                    name, value, _kind = winreg.EnumValue(key, index)
                    result[name] = value
                    index += 1
                except OSError:
                    break
    except OSError:
        pass
    return result


def write_arp(install_dir: Path, estimated_kb: int) -> None:
    values = {
        "DisplayName": APP_NAME,
        "DisplayVersion": APP_VERSION,
        "Publisher": APP_NAME,
        "InstallLocation": str(install_dir),
        "DisplayIcon": str(install_dir / APP_EXE) + ",0",
        "UninstallString": f'"{install_dir / UNINSTALLER}" /UNINSTALL',
        "QuietUninstallString": f'"{install_dir / UNINSTALLER}" /UNINSTALL /SILENT',
        "NoModify": 1,
        "NoRepair": 1,
        "EstimatedSize": max(1, int(estimated_kb)),
        "InstallDate": datetime.now().strftime("%Y%m%d"),
        "URLInfoAbout": "https://github.com/cellonty/CellHub",
    }
    if TEST_ROOT_PATH is not None:
        state = _load_test_state()
        state["arp"] = {k: str(v) for k, v in values.items()}
        _save_test_state(state)
        return
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY + "\\" + ARP_KEY) as key:
            for name, value in values.items():
                kind = winreg.REG_DWORD if isinstance(value, int) else winreg.REG_SZ
                winreg.SetValueEx(key, name, 0, kind, value)
    except OSError:
        pass


def remove_arp() -> None:
    if TEST_ROOT_PATH is not None:
        state = _load_test_state()
        state.pop("arp", None)
        _save_test_state(state)
        return
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY + "\\" + ARP_KEY)
    except OSError:
        pass


def remove_old_arp_entries() -> None:
    """Remove the old Inno Setup uninstall entry (a different key) under HKCU."""
    if TEST_ROOT_PATH is not None:
        return
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as root:
            names = []
            index = 0
            while True:
                try:
                    names.append(winreg.EnumKey(root, index))
                    index += 1
                except OSError:
                    break
    except OSError:
        return
    for name in names:
        if name == ARP_KEY:
            continue
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY + "\\" + name, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
                display, _ = winreg.QueryValueEx(key, "DisplayName")
        except OSError:
            continue
        if str(display).strip().lower() != APP_NAME.lower():
            continue
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY + "\\" + name)
        except OSError:
            pass


def previous_install_dir() -> Path | None:
    settings = read_settings()
    candidates = []
    if settings.get("InstallDir"):
        candidates.append(Path(str(settings["InstallDir"])))
    arp = read_arp()
    if arp.get("InstallLocation"):
        candidates.append(Path(str(arp["InstallLocation"])))
    candidates.append(default_install_dir())
    for candidate in candidates:
        if (candidate / APP_EXE).is_file():
            return candidate
    return None


def previous_desktop_shortcut() -> bool:
    settings = read_settings()
    if "DesktopShortcut" in settings:
        return bool(settings.get("DesktopShortcut"))
    return (desktop_directory() / "CellHub.lnk").exists()


def previous_language() -> str:
    value = str(read_settings().get("Language") or "").lower()
    if value.startswith("ru"):
        return "ru"
    if value.startswith("en"):
        return "en"
    return ""


def system_language() -> str:
    try:
        lang = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
        if lang in (0x19, 0x22, 0x23):  # Russian, Ukrainian, Belarusian
            return "ru"
    except Exception:
        pass
    return "en"


def parse_args(argv: list[str]) -> dict:
    result = {
        "silent": False,
        "uninstall": False,
        "dir": None,
        "lang": None,
        "log": None,
        "desktop": None,
        "autoinstall": False,
    }
    for arg in argv[1:]:
        text = str(arg).strip()
        low = text.lower()
        if low in ("/verysilent", "/silent", "/s"):
            result["silent"] = True
        elif low == "/uninstall":
            result["uninstall"] = True
        elif low.startswith("/dir="):
            result["dir"] = text[5:].strip('"')
        elif low.startswith("/lang="):
            result["lang"] = text[6:].strip('"').lower()
        elif low.startswith("/log="):
            result["log"] = text[5:].strip('"')
        elif low.startswith("/desktop="):
            result["desktop"] = text[9:].strip('"').lower() in ("1", "true", "yes")
        elif low in ("/autoinstall", "/elevated"):
            result["autoinstall"] = True
    return result


def normalize_language(value: str | None) -> str:
    text = str(value or "").strip().lower()
    if text.startswith("ru"):
        return "ru"
    if text.startswith("en"):
        return "en"
    return ""


def looks_like_cellhub_install(path: Path) -> bool:
    return any((path / marker).exists() for marker in (APP_EXE, "_internal", UNINSTALLER, "unins000.exe"))


def payload_files() -> list[tuple[Path, Path]]:
    root = payload_root()
    if not root.is_dir() or not (root / APP_EXE).is_file():
        raise InstallError("payload_missing", str(root))
    files: list[tuple[Path, Path]] = []
    seen: set[str] = set()
    for path in sorted(root.rglob("*")):
        if path.is_file():
            rel = path.relative_to(root)
            seen.add(rel.as_posix().lower())
            files.append((path, rel))
    for extra in ("README.md", "LICENSE"):
        if extra.lower() in seen:
            continue
        source = resources_root() / extra
        if not source.is_file():
            source = Path(__file__).resolve().parent.parent / extra
        if source.is_file():
            files.append((source, Path(extra)))
    return files


def validate_target(target: Path) -> str:
    """Return an error code or empty string."""
    if target == Path(target.anchor) or str(target).strip() in ("", "."):
        return "folder_invalid"
    if target.exists() and not target.is_dir():
        return "folder_file"
    if target.exists():
        try:
            contents = list(target.iterdir())
        except OSError:
            return "no_access"
        if contents and not looks_like_cellhub_install(target):
            return "folder_not_empty"
    return ""


def _directory_writable(target: Path) -> bool:
    parent = target.parent
    while not parent.exists() and parent != parent.parent:
        parent = parent.parent
    try:
        if target.exists():
            probe = target / f".cellhub-write-test-{os.getpid()}"
        else:
            probe = parent / f".cellhub-write-test-{os.getpid()}"
        probe.write_text("test", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def is_target_writable(target: Path) -> bool:
    target = Path(target)
    if target.exists() and not _directory_writable(target):
        return False
    return _directory_writable(target.parent)


def _processes_under(target: Path) -> list[int]:
    """Return PIDs of running CellHub processes whose executable lives under target."""
    target = Path(target)
    try:
        root = str(target.resolve()).lower()
    except OSError:
        return []
    pids: list[int] = []
    try:
        import psutil
    except ImportError:
        psutil = None
    if psutil is not None:
        for proc in psutil.process_iter(["pid", "exe", "name"]):
            try:
                exe = str(proc.info.get("exe") or "")
                name = str(proc.info.get("name") or "").lower()
                if not exe:
                    continue
                if exe.lower().startswith(root + "\\") or exe.lower() == root:
                    if name in (APP_EXE.lower(), UNINSTALLER.lower()):
                        if proc.info.get("pid") != os.getpid():
                            pids.append(int(proc.info["pid"]))
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return pids
    try:
        import csv
        import io
        output = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command",
             "Get-CimInstance Win32_Process | Select-Object ProcessId,ExecutablePath | ConvertTo-Csv -NoTypeInformation"],
            capture_output=True, text=True, timeout=15, creationflags=FLAGS_NO_WINDOW,
        ).stdout
        for row in csv.DictReader(io.StringIO(output)):
            exe = str(row.get("ExecutablePath") or "")
            if not exe:
                continue
            if exe.lower().startswith(root + "\\") and Path(exe).name.lower() in (APP_EXE.lower(), UNINSTALLER.lower()):
                pid = int(row.get("ProcessId") or 0)
                if pid and pid != os.getpid():
                    pids.append(pid)
    except Exception:
        pass
    return pids


def wait_for_target_release(target: Path, timeout: float = 20.0, log: Log | None = None) -> None:
    """Wait until processes running from the install folder exit; force them after the timeout."""
    deadline = time.monotonic() + timeout
    warned = False
    while True:
        pids = _processes_under(target)
        if not pids:
            return
        if not warned and log is not None:
            log.write(f"waiting for processes using install folder: {pids}")
            warned = True
        if time.monotonic() >= deadline:
            break
        time.sleep(0.25)
    try:
        import psutil
        for pid in pids:
            try:
                proc = psutil.Process(pid)
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except psutil.TimeoutExpired:
                    proc.kill()
            except Exception:
                pass
    except ImportError:
        for pid in pids:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, creationflags=FLAGS_NO_WINDOW)
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline and _processes_under(target):
        time.sleep(0.2)
    if log is not None:
        log.write(f"remaining processes at end of wait: {_processes_under(target)}")


def ps_quote(value: str | Path) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def create_shortcut(link_path: Path, target: Path, working_dir: Path, icon_path: Path, description: str) -> None:
    link_path.parent.mkdir(parents=True, exist_ok=True)
    script = (
        "$shell = New-Object -ComObject WScript.Shell; "
        f"$s = $shell.CreateShortcut({ps_quote(link_path)}); "
        f"$s.TargetPath = {ps_quote(target)}; "
        f"$s.WorkingDirectory = {ps_quote(working_dir)}; "
        f"$s.IconLocation = {ps_quote(str(icon_path) + ',0')}; "
        f"$s.Description = {ps_quote(description)}; "
        "$s.Save()"
    )
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-Command", script],
        capture_output=True, text=True, creationflags=FLAGS_NO_WINDOW, timeout=30,
    )
    if result.returncode != 0:
        raise InstallError("shortcut_failed", result.stderr.strip()[:300])


def create_shortcuts(install_dir: Path, desktop: bool) -> None:
    start_dir = start_menu_programs() / APP_NAME
    create_shortcut(start_dir / "CellHub.lnk", install_dir / APP_EXE, install_dir, install_dir / APP_EXE, "CellHub")
    create_shortcut(
        start_dir / "Uninstall CellHub.lnk",
        install_dir / UNINSTALLER,
        install_dir,
        install_dir / APP_EXE,
        "Uninstall CellHub",
    )
    if desktop:
        create_shortcut(
            desktop_directory() / "CellHub.lnk",
            install_dir / APP_EXE,
            install_dir,
            install_dir / APP_EXE,
            "CellHub",
        )
    else:
        try:
            (desktop_directory() / "CellHub.lnk").unlink(missing_ok=True)
        except OSError:
            pass


def remove_shortcuts() -> None:
    start_dir = start_menu_programs() / APP_NAME
    if start_dir.exists():
        shutil.rmtree(start_dir, ignore_errors=True)
    try:
        (desktop_directory() / "CellHub.lnk").unlink(missing_ok=True)
    except OSError:
        pass


def perform_install(
    payload: Path,
    target: Path,
    desktop: bool,
    language: str,
    log: Log,
    progress=None,
    uninstaller_source: Path | None = None,
) -> dict:
    target = Path(target)
    log.write(f"install requested target={target} desktop={desktop}")
    report = progress or (lambda percent, text="": None)
    report(2, "preparing")
    error = validate_target(target)
    if error:
        raise InstallError(error)
    files = payload_files()
    total_size = sum(src.stat().st_size for src, _rel in files)
    files_count = len(files)
    staging = target.parent / (target.name + ".installing")
    backup: Path | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        staging.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise InstallError("no_access", str(exc)) from exc
    try:
        done_size = 0
        done_count = 0
        for src, rel in files:
            destination = staging / rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, destination)
            done_size += src.stat().st_size
            done_count += 1
            if done_count % 3 == 0 or done_count == files_count:
                report(min(86, int(done_size / max(1, total_size) * 84) + 2), "copying")
        # Copy the installer as uninstaller
        if uninstaller_source is not None and Path(uninstaller_source).is_file():
            shutil.copyfile(uninstaller_source, staging / UNINSTALLER)
        report(88, "finalizing")
        if target.exists():
            wait_for_target_release(target, timeout=20.0, log=log)
            backup = target.parent / (target.name + f".old-{int(time.time())}")
            if backup.exists():
                shutil.rmtree(backup, ignore_errors=True)
            try:
                os.replace(target, backup)
            except PermissionError as exc:
                moved = False
                for _attempt in range(60):
                    time.sleep(0.25)
                    try:
                        os.replace(target, backup)
                        moved = True
                        break
                    except PermissionError:
                        continue
                if not moved:
                    raise InstallError("running", str(exc)) from exc
        try:
            os.replace(staging, target)
        except Exception:
            if backup is not None and backup.exists() and not target.exists():
                try:
                    os.replace(backup, target)
                except OSError:
                    pass
            raise
        report(92, "shortcuts")
        create_shortcuts(target, desktop)
        write_settings(str(target), language, desktop)
        write_arp(target, int(done_size / 1024))
        remove_old_arp_entries()
        if backup is not None and backup.exists():
            shutil.rmtree(backup, ignore_errors=True)
        report(100, "done")
        log.write(f"install success target={target} files={files_count}")
        return {"target": str(target), "files": files_count, "bytes": done_size}
    except InstallError:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    except OSError as exc:
        shutil.rmtree(staging, ignore_errors=True)
        log.write(f"install error {exc}")
        if isinstance(exc, PermissionError):
            raise InstallError("running", str(exc)) from exc
        raise InstallError("generic", str(exc)) from exc
    except Exception as exc:
        shutil.rmtree(staging, ignore_errors=True)
        log.write(f"install error {exc}")
        raise InstallError("generic", str(exc)) from exc


def perform_uninstall(target: Path, log: Log, silent: bool = False) -> None:
    target = Path(target)
    log.write(f"uninstall requested target={target} silent={silent}")
    remove_shortcuts()
    remove_arp()
    if TEST_ROOT_PATH is not None:
        state = _load_test_state()
        state.pop("settings", None)
        state.pop("arp", None)
        _save_test_state(state)
    else:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, SETTINGS_KEY)
        except OSError:
            pass
        remove_old_arp_entries()
    if not target.exists():
        return
    # If this process is the installed uninstaller, schedule removal of leftovers.
    running_in_target = False
    try:
        if getattr(sys, "frozen", False):
            running_in_target = Path(sys.executable).resolve().parent == target.resolve()
    except OSError:
        pass
    if running_in_target:
        leftovers = []
        for entry in list(target.iterdir()):
            if entry.name.lower() in (UNINSTALLER.lower(),):
                leftovers.append(entry.name)
                continue
            try:
                if entry.is_dir():
                    shutil.rmtree(entry, ignore_errors=False)
                else:
                    entry.unlink()
            except OSError:
                leftovers.append(entry.name)
        if leftovers:
            cleanup = (
                "Start-Sleep -Seconds 2; "
                f"for ($i = 0; $i -lt 30; $i++) {{ "
                f"if (Test-Path -LiteralPath {ps_quote(target)}) {{ "
                f"Remove-Item -LiteralPath {ps_quote(target)} -Recurse -Force -ErrorAction SilentlyContinue }} "
                f"if (-not (Test-Path -LiteralPath {ps_quote(target)})) {{ break }}; "
                "Start-Sleep -Milliseconds 500 }"
            )
            subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-Command", cleanup],
                creationflags=FLAGS_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP,
                close_fds=True,
            )
        log.write(f"uninstall scheduled cleanup for {leftovers}")
    else:
        shutil.rmtree(target, ignore_errors=True)
        log.write("uninstall removed install directory")


def launch_elevated(args: list[str]) -> bool:
    try:
        parameters = subprocess.list2cmdline(args)
        result = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, parameters, None, 1)
        return int(result) > 32
    except Exception:
        return False
