from __future__ import annotations

import asyncio
import logging
import re
import subprocess
import sys
from pathlib import Path

import aiohttp

logger = logging.getLogger(__name__)

REPO_OWNER = "cellonty"
REPO_NAME = "CellHub"
LATEST_URL = f"https://api.github.com/repos/{REPO_OWNER}/{REPO_NAME}/releases/latest"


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


async def fetch_latest_release(timeout: float = 15.0) -> dict | None:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"CellHub/{parse_version(str(sys.version_info))}",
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
    except Exception as exc:
        logger.info("Update check failed: %s", exc)
        return None

    if not isinstance(data, dict):
        return None
    installer = None
    for asset in data.get("assets") or []:
        name = str(asset.get("name") or "")
        if not name.lower().endswith(".exe"):
            continue
        if installer is None or name.lower().startswith("cellhubsetup"):
            installer = asset
    tag = str(data.get("tag_name") or data.get("name") or "")
    return {
        "version": tag.lstrip("vV"),
        "tag": tag,
        "name": str(data.get("name") or tag),
        "notes": str(data.get("body") or ""),
        "page_url": str(data.get("html_url") or ""),
        "asset_name": str((installer or {}).get("name") or ""),
        "asset_url": str((installer or {}).get("browser_download_url") or ""),
        "asset_size": int((installer or {}).get("size") or 0),
    }


async def download_installer(
    url: str,
    target: Path,
    progress_callback=None,
    cancel_check=None,
) -> bool:
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(target.suffix + ".part")
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                url, timeout=aiohttp.ClientTimeout(total=900)
            ) as response:
                if response.status != 200:
                    logger.warning("Update download answered HTTP %s", response.status)
                    return False
                total = int(response.headers.get("content-length") or 0)
                done = 0
                with open(temp, "wb") as handle:
                    async for chunk in response.content.iter_chunked(65536):
                        if cancel_check is not None and cancel_check():
                            handle.close()
                            temp.unlink(missing_ok=True)
                            return False
                        handle.write(chunk)
                        done += len(chunk)
                        if progress_callback is not None and total:
                            progress_callback(min(99.0, done / total * 100.0), done, total)
        temp.replace(target)
        if progress_callback is not None:
            progress_callback(100.0, target.stat().st_size, target.stat().st_size)
        return True
    except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as exc:
        logger.warning("Update download failed: %s", exc)
        temp.unlink(missing_ok=True)
        return False


def launch_installer(installer_path: Path, restart_exe: Path | None = None) -> bool:
    installer_path = Path(installer_path)
    if not installer_path.exists():
        logger.warning("Installer not found: %s", installer_path)
        return False
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        if restart_exe is not None and Path(restart_exe).exists():
            script = installer_path.with_suffix(".cmd")
            script.write_text(
                "@echo off\r\n"
                f'"{installer_path}" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART\r\n'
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
