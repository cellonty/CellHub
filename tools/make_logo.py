"""Generate CellHub logo assets from the original avatar.

- assets/logo.png       original white avatar on a transparent background (in-app sidebar)
- assets/logo_badge.png original avatar on a rounded gradient square (installer, external icon)
- assets/logo.ico       multi-size Windows icon built from logo_badge.png
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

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


def make_badge(avatar: Image.Image, size: int = 1024) -> Image.Image:
    ss = 2
    canvas = size * ss
    # Diagonal blue gradient background
    gradient = Image.new("RGBA", (canvas, canvas))
    pixels = gradient.load()
    top = (74, 133, 238)      # #4A85EE
    bottom = (29, 74, 177)    # #1D4AB1
    for y in range(canvas):
        for x in range(canvas):
            t = x / canvas * 0.35 + y / canvas * 0.65
            pixels[x, y] = (
                int(round(top[0] + (bottom[0] - top[0]) * t)),
                int(round(top[1] + (bottom[1] - top[1]) * t)),
                int(round(top[2] + (bottom[2] - top[2]) * t)),
                255,
            )

    pad = int(canvas * 0.035)
    radius = int(canvas * 0.225)
    mask = Image.new("L", (canvas, canvas), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [pad, pad, canvas - pad - 1, canvas - pad - 1], radius=radius, fill=255
    )
    badge = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    badge.paste(gradient, (0, 0), mask)

    # Subtle glass highlight at the top
    highlight = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    hd = ImageDraw.Draw(highlight)
    hd.ellipse([-canvas * 0.25, -canvas * 0.65, canvas * 1.25, canvas * 0.40], fill=(255, 255, 255, 30))
    highlight.putalpha(
        Image.composite(highlight.getchannel("A"), Image.new("L", (canvas, canvas), 0), mask)
    )
    badge = Image.alpha_composite(badge, highlight)

    draw = ImageDraw.Draw(badge, "RGBA")
    draw.rounded_rectangle(
        [pad, pad, canvas - pad - 1, canvas - pad - 1],
        radius=radius,
        outline=(255, 255, 255, 56),
        width=max(2, int(canvas * 0.007)),
    )

    # White avatar artwork centered on the blue badge
    art_size = int(canvas * 0.92)
    art = avatar.resize((art_size, art_size), Image.Resampling.LANCZOS)
    offset = (canvas - art_size) // 2
    badge.alpha_composite(art, (offset, offset))
    return badge.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    if not SOURCE.exists():
        raise SystemExit(f"Original logo source not found: {SOURCE}")
    ASSETS.mkdir(parents=True, exist_ok=True)
    avatar = make_transparent(SOURCE)
    avatar.save(ASSETS / "logo.png", optimize=True)

    badge = make_badge(avatar, 1024)
    badge.save(ASSETS / "logo_badge.png", optimize=True)

    icon_base = badge.resize((256, 256), Image.Resampling.LANCZOS)
    icon_base.save(
        ASSETS / "logo.ico",
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)],
    )
    print("Generated", ASSETS / "logo.png", avatar.size, avatar.mode)
    print("Generated", ASSETS / "logo_badge.png", badge.size, badge.mode)
    print("Generated", ASSETS / "logo.ico")


if __name__ == "__main__":
    main()
