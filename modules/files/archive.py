from __future__ import annotations

import re
import shutil
import zipfile
from io import BytesIO
from pathlib import Path, PurePosixPath

MAX_ARCHIVE_DOWNLOAD = 512 * 1024 * 1024
MAX_UNCOMPRESSED = 1024 * 1024 * 1024
MAX_SINGLE_FILE = 512 * 1024 * 1024
MAX_FILES = 5000
_DRIVE_PREFIX = re.compile(r"^[A-Za-z]:")


def safe_extract_zip(payload: BytesIO | bytes | Path, output_dir: Path) -> None:
    """Extract a map archive into output_dir, rejecting unsafe entries.

    The archive is validated member by member and unpacked into a sibling
    staging directory first; files are moved into output_dir only after the
    whole archive has been extracted successfully.
    """
    output_dir = Path(output_dir)
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    staging = output_dir.parent / (output_dir.name + ".extracting")
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True, exist_ok=True)
    root = staging.resolve()
    total = 0
    files = 0
    try:
        with zipfile.ZipFile(payload) as archive:
            for member in archive.infolist():
                raw = member.filename
                if not raw or raw.endswith("/"):
                    continue
                name = raw.replace("\\", "/")
                if "\x00" in name or name.startswith("/") or _DRIVE_PREFIX.match(name):
                    raise zipfile.BadZipFile(f"unsafe path in archive: {raw}")
                posix = PurePosixPath(name)
                if any(part in ("..", "") for part in posix.parts):
                    raise zipfile.BadZipFile(f"unsafe path in archive: {raw}")
                mode = (member.external_attr >> 16) & 0o170000
                if mode == 0o120000:
                    raise zipfile.BadZipFile(f"symlink in archive: {raw}")
                if member.flag_bits & 0x1:
                    raise zipfile.BadZipFile(f"encrypted entry in archive: {raw}")
                if member.file_size > MAX_SINGLE_FILE:
                    raise zipfile.BadZipFile(f"file too large in archive: {raw}")
                files += 1
                if files > MAX_FILES:
                    raise zipfile.BadZipFile("too many files in archive")
                total += member.file_size
                if total > MAX_UNCOMPRESSED:
                    raise zipfile.BadZipFile("archive is too large after extraction")
                destination = (root / name).resolve()
                if root not in destination.parents:
                    raise zipfile.BadZipFile(f"path escapes output folder: {raw}")
                destination.parent.mkdir(parents=True, exist_ok=True)
                written = 0
                with archive.open(member) as source, open(destination, "wb") as target:
                    while True:
                        chunk = source.read(1024 * 1024)
                        if not chunk:
                            break
                        written += len(chunk)
                        if written > MAX_SINGLE_FILE:
                            raise zipfile.BadZipFile(f"file is too large: {raw}")
                        target.write(chunk)
        top = list(staging.iterdir())
        if len(top) == 1 and top[0].is_dir():
            wrapper = top[0]
            for item in list(wrapper.iterdir()):
                shutil.move(str(item), str(staging / item.name))
            wrapper.rmdir()
        output_dir.mkdir(parents=True, exist_ok=True)
        for entry in list(staging.iterdir()):
            destination = output_dir / entry.name
            if destination.exists():
                if destination.is_dir():
                    shutil.rmtree(destination, ignore_errors=True)
                else:
                    destination.unlink(missing_ok=True)
            shutil.move(str(entry), str(destination))
    finally:
        shutil.rmtree(staging, ignore_errors=True)
