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
from pathlib import Path

import aiohttp

logger = logging.getLogger(__name__)

REPO_OWNER = "cellonty"
REPO_NAME = "CellHub"
LATEST_URL = f"https://api.github.com/repos/{REPO_OWNER}/{REPO_NAME}/releases/latest"
MAX_DOWNLOAD_BYTES = 1_500 * 1024 * 1024
MIN_FREE_SPACE = 400 * 1024 * 1024
HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")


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
    entries = []
    for asset in assets:
        name = str(asset.get("name") or "")
        url = str(asset.get("browser_download_url") or "")
        if not url:
            continue
        digest = normalize_sha256(str(asset.get("digest") or "")) or checksums.get(
            name.lower(), ""
        )
        entries.append(
            {
                "name": name,
                "url": url,
                "size": int(asset.get("size") or 0),
                "sha256": digest,
            }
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
    tag = str(data.get("tag_name") or data.get("name") or "")
    return {
        "version": tag.lstrip("vV"),
        "tag": tag,
        "name": str(data.get("name") or tag),
        "notes": str(data.get("body") or ""),
        "page_url": str(data.get("html_url") or ""),
        "asset_name": str((installer or {}).get("name") or ""),
        "asset_url": str((installer or {}).get("url") or ""),
        "asset_size": int((installer or {}).get("size") or 0),
        "asset_sha256": str((installer or {}).get("sha256") or ""),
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


def install_directory() -> Path | None:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return None


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def preflight_installer(
    installer_path: Path,
    install_dir: Path,
    expected_sha256: str,
    expected_size: int = 0,
) -> tuple[bool, str]:
    """Validate the downloaded installer before closing CellHub to run it."""
    path = Path(installer_path)
    if not path.is_file():
        return False, "missing"
    expected = normalize_sha256(expected_sha256)
    if not expected:
        return False, "checksum_missing"
    try:
        size = path.stat().st_size
        if size <= 0 or (expected_size and size != int(expected_size)):
            return False, "size"
        if file_sha256(path) != expected:
            return False, "checksum"
        with open(path, "rb") as handle:
            if handle.read(2) != b"MZ":
                return False, "invalid"
        if not Path(install_dir).is_dir():
            return False, "missing"
        if shutil.disk_usage(install_dir).free < MIN_FREE_SPACE:
            return False, "space"
    except OSError:
        return False, "missing"
    return True, ""


_UPDATE_SCRIPT = r'''
param(
    [string]$InstallerPath,
    [string]$InstallDir,
    [string]$ExePath,
    [string]$LangCode,
    [int]$ParentPid,
    [string]$TitleText,
    [string]$SubText,
    [string]$ErrorTitle,
    [string]$ErrorSub,
    [string]$LogPath
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
try { [System.Windows.Forms.Application]::EnableVisualStyles() } catch { }
function Log([string]$Message) {
    try {
        Add-Content -LiteralPath $LogPath -Value ("{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message) -Encoding UTF8
    } catch { }
}
$form = New-Object System.Windows.Forms.Form
$form.Text = 'CellHub'
$form.ClientSize = New-Object System.Drawing.Size(390, 156)
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'None'
$form.BackColor = [System.Drawing.ColorTranslator]::FromHtml('#12151C')
$form.TopMost = $true
$form.ShowInTaskbar = $true
try {
    $accent = New-Object System.Windows.Forms.Panel
    $accent.Location = New-Object System.Drawing.Point(0, 0)
    $accent.Size = New-Object System.Drawing.Size(390, 3)
    $accent.BackColor = [System.Drawing.ColorTranslator]::FromHtml('#3472E0')
    $form.Controls.Add($accent)
} catch { }
$title = New-Object System.Windows.Forms.Label
$title.Text = $TitleText
$title.Font = New-Object System.Drawing.Font('Segoe UI Semibold', 16, [System.Drawing.FontStyle]::Bold)
$title.ForeColor = [System.Drawing.ColorTranslator]::FromHtml('#F2F5FB')
$title.BackColor = [System.Drawing.Color]::Transparent
$title.AutoSize = $true
$title.Location = New-Object System.Drawing.Point(28, 28)
$form.Controls.Add($title)
$sub = New-Object System.Windows.Forms.Label
$sub.Text = $SubText
$sub.Font = New-Object System.Drawing.Font('Segoe UI', 9.5)
$sub.ForeColor = [System.Drawing.ColorTranslator]::FromHtml('#9BA5B7')
$sub.BackColor = [System.Drawing.Color]::Transparent
$sub.AutoSize = $false
$sub.Size = New-Object System.Drawing.Size(336, 22)
$sub.Location = New-Object System.Drawing.Point(30, 70)
$form.Controls.Add($sub)
$track = New-Object System.Windows.Forms.Panel
$track.Location = New-Object System.Drawing.Point(30, 112)
$track.Size = New-Object System.Drawing.Size(330, 6)
$track.BackColor = [System.Drawing.ColorTranslator]::FromHtml('#252B36')
$form.Controls.Add($track)
$bar = New-Object System.Windows.Forms.Panel
$bar.Location = New-Object System.Drawing.Point(0, 0)
$bar.Size = New-Object System.Drawing.Size(96, 6)
$bar.BackColor = [System.Drawing.ColorTranslator]::FromHtml('#4A85EE')
$track.Controls.Add($bar)
$clock = [System.Diagnostics.Stopwatch]::StartNew()
$script:barLeft = -96
$form.Add_Shown({
    try {
        $radius = 14
        $path = New-Object System.Drawing.Drawing2D.GraphicsPath
        $path.AddArc(0, 0, $radius * 2, $radius * 2, 180, 90)
        $path.AddArc($form.Width - $radius * 2, 0, $radius * 2, $radius * 2, 270, 90)
        $path.AddArc($form.Width - $radius * 2, $form.Height - $radius * 2, $radius * 2, $radius * 2, 0, 90)
        $path.AddArc(0, $form.Height - $radius * 2, $radius * 2, $radius * 2, 90, 90)
        $path.CloseFigure()
        $form.Region = New-Object System.Drawing.Region($path)
    } catch { }
    $form.Activate()
})
function Pump([int]$Milliseconds = 35) {
    [System.Windows.Forms.Application]::DoEvents()
    $phase = ($clock.ElapsedMilliseconds % 1600) / 1600.0
    $position = [int]($phase * (330.0 + 96.0)) - 96
    try { $bar.Left = [Math]::Max(-96, [Math]::Min(330, $position)) } catch { }
    Start-Sleep -Milliseconds $Milliseconds
    [System.Windows.Forms.Application]::DoEvents()
}
$form.Show()
Log "helper started"
try {
    $deadline = (Get-Date).AddSeconds(20)
    while ((Get-Process -Id $ParentPid -ErrorAction SilentlyContinue) -and ((Get-Date) -lt $deadline)) { Pump 35 }
    Start-Sleep -Milliseconds 450
    Log "launching installer: $InstallerPath"
    $arguments = @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CLOSEAPPLICATIONS', ('/DIR="' + $InstallDir + '"'), ('/LOG="' + $LogPath + '"'))
    if ($LangCode -ne '') { $arguments += ('/LANG=' + $LangCode) }
    $process = Start-Process -FilePath $InstallerPath -ArgumentList $arguments -PassThru -WindowStyle Hidden
    while (-not $process.HasExited) { Pump 35 }
    $code = $process.ExitCode
    Log "installer exited with code $code"
    if ($code -eq 0 -or $code -eq 3010) {
        if (Test-Path -LiteralPath $ExePath) {
            Start-Sleep -Milliseconds 350
            Start-Process -FilePath $ExePath -WorkingDirectory $InstallDir
            Log "restarted $ExePath"
            $form.Close()
            exit 0
        }
        throw "CellHub.exe missing after install"
    }
    throw "installer exit code $code"
} catch {
    Log ("update failed: " + $_.Exception.Message)
    try {
        $title.Text = $ErrorTitle
        $sub.Text = $ErrorSub
        $form.Refresh()
        $until = (Get-Date).AddSeconds(3)
        while ((Get-Date) -lt $until) { Pump 35 }
        if (Test-Path -LiteralPath $ExePath) {
            Start-Process -FilePath $ExePath -WorkingDirectory $InstallDir
            Log "restarted previous version"
        }
    } catch { }
    try { $form.Close() } catch { }
    exit 1
}
'''


def launch_installer(
    installer_path: Path,
    install_dir: Path,
    exe_path: Path,
    title_text: str,
    subtitle_text: str,
    error_title: str,
    error_subtitle: str,
    log_path: Path | None = None,
    parent_pid: int | None = None,
    language_code: str = "",
) -> bool:
    installer_path = Path(installer_path)
    install_dir = Path(install_dir)
    exe_path = Path(exe_path)
    if not installer_path.is_file():
        logger.warning("Installer not found: %s", installer_path)
        return False
    log_path = Path(log_path) if log_path else updates_directory() / "update.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    script = updates_directory() / "run_update.ps1"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(_UPDATE_SCRIPT.strip() + "\n", encoding="utf-8")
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
        "-InstallerPath",
        str(installer_path),
        "-InstallDir",
        str(install_dir),
        "-ExePath",
        str(exe_path),
        "-LangCode",
        str(language_code or ""),
        "-ParentPid",
        str(parent_pid if parent_pid is not None else os.getpid()),
        "-TitleText",
        title_text,
        "-SubText",
        subtitle_text,
        "-ErrorTitle",
        error_title,
        "-ErrorSub",
        error_subtitle,
        "-LogPath",
        str(log_path),
    ]
    try:
        subprocess.Popen(command, creationflags=flags, close_fds=True)
        return True
    except OSError as exc:
        logger.warning("Could not start update helper: %s", exc)
        return False
