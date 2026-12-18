from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

import aiohttp

logger = logging.getLogger(__name__)

REPO_OWNER = "cellonty"
REPO_NAME = "CellHub"
LATEST_URL = f"https://api.github.com/repos/{REPO_OWNER}/{REPO_NAME}/releases/latest"
MAX_DOWNLOAD_BYTES = 1_500 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 3_000 * 1024 * 1024
MAX_SINGLE_MEMBER_BYTES = 1_000 * 1024 * 1024
HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")


class UpdatePackageError(Exception):
    """Raised when a downloaded update package is unsafe or invalid."""


def parse_version(text: str) -> tuple[int, ...]:
    numbers = re.findall(r"\d+", str(text or ""))
    return tuple(int(number) for number in numbers[:4]) if numbers else (0,)


def is_newer(latest: str, current: str) -> bool:
    first = parse_version(latest)
    second = parse_version(current)
    length = max(len(first), len(second))
    first = first + (0,) * (length - len(first))
    second = second + (0,) * (length - len(second))
    return first > second


def normalize_sha256(value: str) -> str:
    text = str(value or "").strip().lower()
    if text.startswith("sha256:"):
        text = text.split(":", 1)[1].strip()
    if not text:
        return ""
    return text if HEX_SHA256.match(text) else ""


def parse_checksum_file(text: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in str(text or "").splitlines():
        parts = line.strip().split()
        if len(parts) < 2:
            continue
        digest = normalize_sha256(parts[0])
        name = parts[-1].lstrip("*").replace("\\", "/").split("/")[-1].lower()
        if digest and name:
            result[name] = digest
    return result


def _asset_digest(asset: dict) -> str:
    return normalize_sha256(str(asset.get("digest") or ""))


def _asset_entry(asset: dict, checksums: dict[str, str]) -> dict:
    name = str(asset.get("name") or "")
    digest = _asset_digest(asset) or checksums.get(name.lower(), "")
    return {
        "name": name,
        "url": str(asset.get("browser_download_url") or ""),
        "size": int(asset.get("size") or 0),
        "sha256": digest,
    }


async def _fetch_checksum_text(session: aiohttp.ClientSession, url: str) -> str:
    try:
        async with session.get(
            url, timeout=aiohttp.ClientTimeout(total=15)
        ) as response:
            if response.status != 200:
                return ""
            data = await response.content.read(262_145)
            return data.decode("utf-8", errors="replace")
    except Exception as exc:
        logger.info("Checksum file unavailable: %s", exc)
        return ""


async def fetch_latest_release(timeout: float = 15.0) -> dict | None:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "CellHub-Updater",
    }
    try:
        async with aiohttp.ClientSession(headers=headers) as session:
            async with session.get(
                LATEST_URL, timeout=aiohttp.ClientTimeout(total=timeout)
            ) as response:
                if response.status != 200:
                    logger.info("Update check answered HTTP %s", response.status)
                    return None
                data = await response.json()
            assets = data.get("assets") or [] if isinstance(data, dict) else []
            checksums: dict[str, str] = {}
            for asset in assets:
                name = str(asset.get("name") or "").lower()
                if name.endswith(
                    (".sha256", ".sha256sum", ".sha256sums", ".txt")
                ) and any(
                    marker in name for marker in ("sha256", "checksum", "sha256sums")
                ):
                    text = await _fetch_checksum_text(
                        session, str(asset.get("browser_download_url") or "")
                    )
                    checksums.update(parse_checksum_file(text))
    except Exception as exc:
        logger.info("Update check failed: %s", exc)
        return None

    if not isinstance(data, dict):
        return None
    entries = [
        _asset_entry(asset, checksums)
        for asset in assets
        if str(asset.get("browser_download_url") or "")
    ]
    zips = [entry for entry in entries if entry["name"].lower().endswith(".zip")]
    package = next(
        (entry for entry in zips if "update" in entry["name"].lower()),
        zips[0] if zips else None,
    )
    installer = next(
        (
            entry
            for entry in entries
            if entry["name"].lower().startswith("cellhubsetup")
            and entry["name"].lower().endswith(".exe")
        ),
        None,
    )
    chosen = None
    kind = ""
    if package is not None and package["sha256"]:
        chosen = package
        kind = "package"
    elif installer is not None and installer["sha256"]:
        chosen = installer
        kind = "installer"
    elif package is not None:
        chosen = package
        kind = "package"
    elif installer is not None:
        chosen = installer
        kind = "installer"
    tag = str(data.get("tag_name") or data.get("name") or "")
    return {
        "version": tag.lstrip("vV"),
        "tag": tag,
        "name": str(data.get("name") or tag),
        "notes": str(data.get("body") or ""),
        "page_url": str(data.get("html_url") or ""),
        "kind": kind,
        "asset_name": str((chosen or {}).get("name") or ""),
        "asset_url": str((chosen or {}).get("url") or ""),
        "asset_size": int((chosen or {}).get("size") or 0),
        "asset_sha256": str((chosen or {}).get("sha256") or ""),
        "installer": installer,
    }


async def download_asset(
    url: str,
    target: Path,
    expected_sha256: str,
    expected_size: int = 0,
    progress_callback=None,
    cancel_check=None,
) -> tuple[bool, str]:
    expected = normalize_sha256(expected_sha256)
    if not expected:
        return False, "checksum_missing"
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(target.name + ".part")
    hasher = hashlib.sha256()
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                url, timeout=aiohttp.ClientTimeout(total=1800)
            ) as response:
                if response.status != 200:
                    logger.warning("Update download answered HTTP %s", response.status)
                    return False, "network"
                total = int(response.headers.get("content-length") or 0) or int(expected_size or 0)
                if total > MAX_DOWNLOAD_BYTES:
                    return False, "size"
                done = 0
                with open(temp, "wb") as handle:
                    async for chunk in response.content.iter_chunked(65536):
                        if cancel_check is not None and cancel_check():
                            handle.close()
                            temp.unlink(missing_ok=True)
                            return False, "cancelled"
                        done += len(chunk)
                        if done > MAX_DOWNLOAD_BYTES:
                            handle.close()
                            temp.unlink(missing_ok=True)
                            return False, "size"
                        handle.write(chunk)
                        hasher.update(chunk)
                        if progress_callback is not None and total:
                            progress_callback(min(99.0, done / total * 100.0), done, total)
        if expected_size and done != int(expected_size):
            temp.unlink(missing_ok=True)
            return False, "size"
        if hasher.hexdigest() != expected:
            temp.unlink(missing_ok=True)
            logger.warning("Update checksum mismatch: expected %s got %s", expected, hasher.hexdigest())
            return False, "checksum"
        temp.replace(target)
        if progress_callback is not None:
            progress_callback(100.0, done, done)
        return True, ""
    except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as exc:
        logger.warning("Update download failed: %s", exc)
        temp.unlink(missing_ok=True)
        return False, "network"


def updates_directory() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or tempfile.gettempdir()
    return Path(base) / "CellHub" / "updates"


def safe_extract_zip(archive_path: Path, staging_dir: Path) -> Path:
    """Extract an update archive safely and return the folder containing CellHub.exe."""
    staging_dir = Path(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)
    root = staging_dir.resolve()
    total = 0
    try:
        with zipfile.ZipFile(archive_path) as archive:
            for member in archive.infolist():
                name = member.filename.replace("\\", "/")
                if not name or name.endswith("/"):
                    continue
                if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
                    raise UpdatePackageError(f"absolute path in archive: {name}")
                posix = PurePosixPath(name)
                if any(part == ".." for part in posix.parts):
                    raise UpdatePackageError(f"parent path in archive: {name}")
                mode = (member.external_attr >> 16) & 0o170000
                if mode == 0o120000:
                    raise UpdatePackageError(f"symlink in archive: {name}")
                if member.file_size > MAX_SINGLE_MEMBER_BYTES:
                    raise UpdatePackageError(f"file is too large: {name}")
                total += member.file_size
                if total > MAX_UNCOMPRESSED_BYTES:
                    raise UpdatePackageError("archive is too large after extraction")
                dest = (root / name).resolve()
                if dest != root and root not in dest.parents:
                    raise UpdatePackageError(f"path escapes staging directory: {name}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as source, open(dest, "wb") as target:
                    shutil.copyfileobj(source, target, 1024 * 1024)
    except zipfile.BadZipFile as exc:
        raise UpdatePackageError(f"not a valid zip archive: {exc}") from exc

    candidates = [path.parent for path in root.rglob("CellHub.exe") if path.is_file()]
    if not candidates:
        raise UpdatePackageError("CellHub.exe is missing from the update package")
    candidates.sort(key=lambda path: len(path.parts))
    return candidates[0]


def prepare_update(archive_path: Path, version: str, base_dir: Path | None = None) -> Path:
    base = Path(base_dir) if base_dir is not None else updates_directory()
    safe_version = re.sub(r"[^0-9A-Za-z._-]+", "_", str(version or "update"))
    target = base / safe_version / "stage"
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True, exist_ok=True)
    return safe_extract_zip(Path(archive_path), target)


def install_directory() -> Path | None:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return None


def can_write_directory(path: Path) -> bool:
    path = Path(path)
    if not path.is_dir():
        return False
    probe = path / f".cellhub-write-test-{os.getpid()}"
    try:
        probe.write_text("test", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


_APPLY_SCRIPT = r'''
param(
    [int]$ParentPid,
    [string]$InstallDir,
    [string]$SourceDir,
    [string]$ExeName,
    [string]$LogFile
)
$ErrorActionPreference = 'Stop'
function Log([string]$Message) {
    try {
        Add-Content -LiteralPath $LogFile -Value ("{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message) -Encoding UTF8
    } catch { }
}
function Move-WithRetry([string]$Source, [string]$Destination) {
    for ($i = 0; $i -lt 60; $i++) {
        try {
            Move-Item -LiteralPath $Source -Destination $Destination -Force -ErrorAction Stop
            return
        } catch {
            Start-Sleep -Milliseconds 300
        }
    }
    throw "Could not move $Source to $Destination"
}
function Copy-WithRetry([string]$Source, [string]$Destination) {
    for ($i = 0; $i -lt 60; $i++) {
        try {
            Copy-Item -LiteralPath $Source -Destination $Destination -Recurse -Force -ErrorAction Stop
            return
        } catch {
            Start-Sleep -Milliseconds 300
        }
    }
    throw "Could not copy $Source to $Destination"
}
try {
    Log "waiting for process $ParentPid"
    $deadline = (Get-Date).AddSeconds(60)
    while ((Get-Process -Id $ParentPid -ErrorAction SilentlyContinue) -and ((Get-Date) -lt $deadline)) {
        Start-Sleep -Milliseconds 250
    }
    Start-Sleep -Milliseconds 500
    Log "applying update from $SourceDir to $InstallDir"
    $suffix = ".cellhub-old-" + (Get-Date -Format 'yyyyMMddHHmmss')
    $records = @()
    $entries = @(Get-ChildItem -LiteralPath $SourceDir -Force)
    foreach ($item in $entries) {
        $name = $item.Name
        if ($name -notin @($ExeName, '_internal')) { continue }
        $target = Join-Path $InstallDir $name
        $backup = Join-Path $InstallDir ($name + $suffix)
        $hadOld = Test-Path -LiteralPath $target
        $records += @{ Target = $target; Backup = $backup; HadOld = $hadOld }
        if ($hadOld) {
            Move-WithRetry $target $backup
        }
        try {
            Move-WithRetry $item.FullName $target
        } catch {
            Copy-WithRetry $item.FullName $target
            Remove-Item -LiteralPath $item.FullName -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
    $exePath = Join-Path $InstallDir $ExeName
    if (-not (Test-Path -LiteralPath $exePath)) {
        throw "CellHub.exe was not installed"
    }
    foreach ($record in $records) {
        if ($record.HadOld) {
            Remove-Item -LiteralPath $record.Backup -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
    Log "update applied; starting $exePath"
    Start-Process -FilePath $exePath -WorkingDirectory $InstallDir
    exit 0
} catch {
    Log ("update failed: " + $_.Exception.Message)
    if ($records) {
        foreach ($record in $records) {
            try {
                if (Test-Path -LiteralPath $record.Target) {
                    Remove-Item -LiteralPath $record.Target -Recurse -Force -ErrorAction SilentlyContinue
                }
                if ($record.HadOld -and (Test-Path -LiteralPath $record.Backup)) {
                    Move-Item -LiteralPath $record.Backup -Destination $record.Target -Recurse -Force -ErrorAction SilentlyContinue
                }
            } catch { }
        }
        Log "previous files restored"
    }
    exit 1
}
'''


def launch_package_apply(
    package_root: Path,
    install_dir: Path,
    parent_pid: int | None = None,
    log_path: Path | None = None,
) -> bool:
    package_root = Path(package_root)
    install_dir = Path(install_dir)
    exe_name = "CellHub.exe"
    if not (package_root / exe_name).is_file():
        logger.warning("Update package root has no %s: %s", exe_name, package_root)
        return False
    if not install_dir.is_dir() or not can_write_directory(install_dir):
        logger.warning("Install directory is not writable: %s", install_dir)
        return False
    log_path = Path(log_path) if log_path else updates_directory() / "apply.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    script = updates_directory() / "apply_update.ps1"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(_APPLY_SCRIPT, encoding="utf-8")
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    command = [
        "powershell.exe",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-WindowStyle",
        "Hidden",
        "-File",
        str(script),
        "-ParentPid",
        str(parent_pid if parent_pid is not None else os.getpid()),
        "-InstallDir",
        str(install_dir),
        "-SourceDir",
        str(package_root),
        "-ExeName",
        exe_name,
        "-LogFile",
        str(log_path),
    ]
    try:
        subprocess.Popen(command, creationflags=flags, close_fds=True)
        return True
    except OSError as exc:
        logger.warning("Could not start update helper: %s", exc)
        return False


def launch_installer(
    installer_path: Path,
    restart_exe: Path | None = None,
    parent_pid: int | None = None,
) -> bool:
    installer_path = Path(installer_path)
    if not installer_path.exists():
        logger.warning("Installer not found: %s", installer_path)
        return False
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        if restart_exe is not None and Path(restart_exe).exists():
            pid = parent_pid if parent_pid is not None else os.getpid()
            script = installer_path.with_suffix(".cmd")
            script.write_text(
                "@echo off\r\n"
                f"powershell.exe -NoProfile -Command \"Wait-Process -Id {pid} -Timeout 60 -ErrorAction SilentlyContinue\"\r\n"
                f'"{installer_path}" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS\r\n'
                f'start "" "{restart_exe}"\r\n',
                encoding="utf-8",
            )
            subprocess.Popen(
                ["cmd", "/c", str(script)],
                creationflags=flags,
                close_fds=True,
            )
        else:
            subprocess.Popen(
                [str(installer_path), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                creationflags=flags,
                close_fds=True,
            )
        return True
    except OSError as exc:
        logger.warning("Could not start installer: %s", exc)
        return False
