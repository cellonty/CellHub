"""Build the in-app update package and SHA-256 checksum files.

Usage: python tools/package_update.py [version]
Run after PyInstaller and Inno Setup have produced dist\\CellHub and the installer.
"""
from __future__ import annotations

import hashlib
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist" / "CellHub"
OUTPUT = ROOT / "installer_output"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    if len(sys.argv) > 1:
        version = sys.argv[1].lstrip("vV")
    else:
        sys.path.insert(0, str(ROOT))
        from modules.storage import APP_VERSION

        version = APP_VERSION
    exe = DIST / "CellHub.exe"
    internal = DIST / "_internal"
    if not exe.is_file() or not internal.is_dir():
        print(f"[ERROR] Build output not found in {DIST}")
        return 1
    OUTPUT.mkdir(parents=True, exist_ok=True)
    archive = OUTPUT / f"CellHubUpdate-{version}.zip"
    if archive.exists():
        archive.unlink()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
        bundle.write(exe, "CellHub.exe")
        for path in sorted(internal.rglob("*")):
            if path.is_file():
                bundle.write(path, path.relative_to(DIST).as_posix())
    checksum = sha256_file(archive)
    (archive.with_name(archive.name + ".sha256")).write_text(
        f"{checksum}  {archive.name}\n", encoding="utf-8"
    )
    installer = OUTPUT / f"CellHubSetup-{version}.exe"
    if installer.is_file():
        (installer.with_name(installer.name + ".sha256")).write_text(
            f"{sha256_file(installer)}  {installer.name}\n", encoding="utf-8"
        )
    print(f"Update package: {archive}")
    print(f"SHA-256: {checksum}")
    print(f"Size: {archive.stat().st_size / (1024 * 1024):.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
