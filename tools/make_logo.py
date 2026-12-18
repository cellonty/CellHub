"""Restore the original CellHub avatar with only its black background removed.

The original grayscale artwork is stored in tools/logo_original.png.  Every pixel's
brightness becomes alpha (black -> fully transparent, white -> opaque) while the
visible artwork stays white, so it renders cleanly on the dark interface and on
the installer artwork.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "tools" / "logo_original.png"
ASSETS = ROOT / "assets"


def make_transparent(source: Path) -> Image.Image:
    original = Image.open(source).convert("RGB")
    gray = original.convert("L")
    width, height = original.size
    result = Image.new("RGBA", (width, height), (255, 255, 255, 0))
    result.putalpha(gray)
    return result


def main() -> None:
    if not SOURCE.exists():
        raise SystemExit(f"Original logo source not found: {SOURCE}")
    ASSETS.mkdir(parents=True, exist_ok=True)
    mark = make_transparent(SOURCE)
    mark.save(ASSETS / "logo.png", optimize=True)
    icon_base = mark.resize((256, 256), Image.Resampling.LANCZOS)
    icon_base.save(
        ASSETS / "logo.ico",
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)],
    )
    print("Generated", ASSETS / "logo.png", mark.size, mark.mode)
    print("Generated", ASSETS / "logo.ico")


if __name__ == "__main__":
    main()
