"""Generate the CellHub application mark (PNG) and Windows icon (ICO)."""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
SIZE = 1024
SS = 2  # supersampling factor


def lerp(a: int, b: int, t: float) -> int:
    return int(round(a + (b - a) * t))


def make_mark(size: int) -> Image.Image:
    canvas = size * SS
    image = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))

    # Diagonal gradient background
    gradient = Image.new("RGBA", (canvas, canvas))
    pixels = gradient.load()
    top = (84, 143, 246)      # #548FF6
    bottom = (37, 86, 199)    # #2556C7
    for y in range(canvas):
        for x in range(canvas):
            t = (x / canvas * 0.35 + y / canvas * 0.65)
            pixels[x, y] = (lerp(top[0], bottom[0], t), lerp(top[1], bottom[1], t), lerp(top[2], bottom[2], t), 255)

    # Rounded square mask
    margin = int(canvas * 0.035)
    radius = int(canvas * 0.225)
    mask = Image.new("L", (canvas, canvas), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [margin, margin, canvas - margin - 1, canvas - margin - 1], radius=radius, fill=255
    )
    image.paste(gradient, (0, 0), mask)

    # Soft top highlight inside the mark
    highlight = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    hd = ImageDraw.Draw(highlight)
    hd.ellipse([-canvas * 0.25, -canvas * 0.65, canvas * 1.25, canvas * 0.42], fill=(255, 255, 255, 34))
    highlight.putalpha(Image.composite(highlight.getchannel("A"), Image.new("L", (canvas, canvas), 0), mask))
    image = Image.alpha_composite(image, highlight)

    draw = ImageDraw.Draw(image, "RGBA")

    # Subtle border
    draw.rounded_rectangle(
        [margin, margin, canvas - margin - 1, canvas - margin - 1],
        radius=radius,
        outline=(255, 255, 255, 48),
        width=max(2, int(canvas * 0.008)),
    )

    # Bold geometric C: a clean ring with a wedge opening on the right
    cx, cy = canvas / 2, canvas / 2
    outer_rx, outer_ry = canvas * 0.260, canvas * 0.280
    inner_rx, inner_ry = canvas * 0.126, canvas * 0.146
    c_mask = Image.new("L", (canvas, canvas), 0)
    md = ImageDraw.Draw(c_mask)
    md.ellipse(
        [cx - outer_rx, cy - outer_ry, cx + outer_rx, cy + outer_ry], fill=255
    )
    md.ellipse(
        [cx - inner_rx, cy - inner_ry, cx + inner_rx, cy + inner_ry], fill=0
    )
    spread = math.tan(math.radians(36))
    md.polygon(
        [
            (cx, cy),
            (canvas * 1.2, cy - canvas * 1.2 * spread),
            (canvas * 1.2, cy + canvas * 1.2 * spread),
        ],
        fill=0,
    )
    white = Image.new("RGBA", (canvas, canvas), (255, 255, 255, 255))
    image.paste(white, (0, 0), c_mask)
    draw = ImageDraw.Draw(image, "RGBA")

    # Accent node in the opening of the C
    dot_r = canvas * 0.052
    dot_x, dot_y = cx + outer_rx * 0.72, cy
    draw.ellipse(
        [dot_x - dot_r, dot_y - dot_r, dot_x + dot_r, dot_y + dot_r],
        fill=(255, 201, 77, 255),
    )

    return image.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    mark = make_mark(SIZE)
    mark.save(ASSETS / "logo.png", optimize=True)
    # Multi-resolution Windows icon
    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)]
    icon_base = mark.resize((256, 256), Image.Resampling.LANCZOS)
    icon_base.save(ASSETS / "logo.ico", format="ICO", sizes=sizes)
    mark.resize((512, 512), Image.Resampling.LANCZOS).save(ASSETS / "logo_512.png", optimize=True)
    print("Generated", ASSETS / "logo.png", mark.size)
    print("Generated", ASSETS / "logo.ico")


if __name__ == "__main__":
    main()
