"""Generate branded Inno Setup wizard images for CellHub."""
from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from modules.storage import APP_VERSION

OUT = ROOT / "installer_assets"
OUT.mkdir(parents=True, exist_ok=True)

LOGO = ROOT / "assets" / "logo.png"
FONT_DIR = Path(r"C:\Windows\Fonts")


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        FONT_DIR / name,
        FONT_DIR / "segoeui.ttf",
        FONT_DIR / "arial.ttf",
    ]
    for candidate in candidates:
        if candidate.exists():
            try:
                return ImageFont.truetype(str(candidate), size)
            except OSError:
                continue
    return ImageFont.load_default()


def vertical_gradient(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    width, height = size
    image = Image.new("RGB", size)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        t = y / max(1, height - 1)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        draw.line([(0, y), (width, y)], fill=color)
    return image


def radial_glow(size: tuple[int, int], center: tuple[float, float], radius: float, color: tuple[int, int, int], alpha: int) -> Image.Image:
    width, height = size
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    pixels = layer.load()
    cx, cy = center
    for y in range(height):
        dy = y - cy
        for x in range(width):
            distance = math.hypot(x - cx, dy)
            if distance < radius:
                t = 1.0 - distance / radius
                t = t * t
                pixels[x, y] = (color[0], color[1], color[2], int(alpha * t))
    return layer


def spaced_text(draw: ImageDraw.ImageDraw, center_x: float, y: float, text: str, fnt: ImageFont.FreeTypeFont, fill, spacing: float) -> None:
    widths = [draw.textlength(char, font=fnt) for char in text]
    total = sum(widths) + spacing * (len(text) - 1)
    x = center_x - total / 2
    for char, width in zip(text, widths, strict=True):
        draw.text((x, y), char, font=fnt, fill=fill)
        x += width + spacing


def avatar_square(size: int, padding: float = 0.06) -> Image.Image:
    """Trim transparent margins of the original avatar and center it in a square canvas."""
    avatar = Image.open(LOGO).convert("RGBA")
    bbox = avatar.getchannel("A").getbbox()
    if bbox:
        avatar = avatar.crop(bbox)
    inner = int(size * (1.0 - padding * 2))
    scale = min(inner / avatar.width, inner / avatar.height)
    new_size = (max(1, int(avatar.width * scale)), max(1, int(avatar.height * scale)))
    avatar = avatar.resize(new_size, Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.alpha_composite(avatar, ((size - new_size[0]) // 2, (size - new_size[1]) // 2))
    return canvas


def paste_avatar(base: Image.Image, box: tuple[int, int, int, int]) -> None:
    x, y, width, height = box
    art = avatar_square(max(width, height))
    if art.size != (width, height):
        art = art.resize((width, height), Image.Resampling.LANCZOS)
    base.paste(art.convert("RGB"), (x, y), art.getchannel("A"))


def make_large() -> Image.Image:
    width, height = 430, 824
    image = vertical_gradient((width, height), (20, 27, 41), (10, 13, 20)).convert("RGBA")

    # Soft accent glows
    image = Image.alpha_composite(image, radial_glow((width, height), (215, 175), 330, (52, 114, 224), 78))
    image = Image.alpha_composite(image, radial_glow((width, height), (215, 720), 300, (74, 133, 238), 46))
    draw = ImageDraw.Draw(image, "RGBA")

    # Subtle grid dots
    for gy in range(36, height - 24, 32):
        for gx in range(24, width - 12, 32):
            draw.ellipse([gx, gy, gx + 1, gy + 1], fill=(125, 173, 255, 26))

    # Orbit rings behind the logo card
    for radius, alpha, line_width in ((152, 52, 1), (198, 32, 1), (248, 18, 1)):
        cx, cy = 215, 190
        draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], outline=(125, 173, 255, alpha), width=line_width)
    for angle in range(0, 360, 45):
        radial = math.radians(angle)
        x1 = 215 + math.cos(radial) * 198
        y1 = 190 + math.sin(radial) * 198
        x2 = 215 + math.cos(radial) * 206
        y2 = 190 + math.sin(radial) * 206
        draw.line([(x1, y1), (x2, y2)], fill=(125, 173, 255, 110), width=2)

    # Transparent avatar directly on the artwork with a soft glow
    glow_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow_layer)
    glow_draw.ellipse([158, 136, 272, 250], fill=(74, 133, 238, 150))
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(28))
    image = Image.alpha_composite(image, glow_layer)
    paste_avatar(image, (150, 124, 130, 130))
    draw = ImageDraw.Draw(image, "RGBA")

    # Brand typography
    title_font = font("segoeuib.ttf", 46)
    draw.text((width / 2, 342), "CellHub", font=title_font, fill=(242, 245, 251, 255), anchor="mm")
    subtitle_font = font("seguisb.ttf", 12)
    spaced_text(draw, width / 2, 390, "ROCKET LEAGUE MAP MANAGER", subtitle_font, (125, 173, 255, 235), 2.3)

    # Accent divider
    draw.rounded_rectangle([188, 430, 242, 433], radius=1, fill=(74, 133, 238, 255))

    feature_font = font("segoeui.ttf", 13)
    draw.text((width / 2, 468), "Workshop  •  Favorites  •  History", font=feature_font, fill=(155, 165, 183, 240), anchor="mm")

    # Feature rows
    features = [
        ("download_gray.png", "Map downloads & library"),
        ("heart_red.png", "Favorites and download history"),
        ("refresh_link.png", "Automatic in-app updates"),
    ]
    row_y = 556
    label_font = font("segoeui.ttf", 13)
    for icon_name, text in features:
        icon_path = ROOT / "assets" / "icons" / icon_name
        draw.rounded_rectangle([78, row_y, 118, row_y + 40], radius=12, fill=(28, 38, 58, 235), outline=(74, 133, 238, 110), width=1)
        if icon_path.exists():
            icon = Image.open(icon_path).convert("RGBA").resize((22, 22), Image.Resampling.LANCZOS)
            image.alpha_composite(icon, (87, row_y + 9))
        draw = ImageDraw.Draw(image, "RGBA")
        draw.text((132, row_y + 20), text, font=label_font, fill=(201, 211, 227, 255), anchor="lm")
        row_y += 52

    # Version pill
    pill = [167, 736, 263, 770]
    draw.rounded_rectangle(pill, radius=17, fill=(24, 38, 65, 245), outline=(125, 173, 255, 180), width=1)
    version_font = font("seguisb.ttf", 12)
    draw.text((width / 2, 752), f"v{APP_VERSION}", font=version_font, fill=(214, 229, 255, 255), anchor="mm")

    footer_font = font("segoeui.ttf", 10)
    draw.text((width / 2, 798), "github.com/cellonty/CellHub", font=footer_font, fill=(124, 137, 158, 255), anchor="mm")
    return image


def make_small() -> Image.Image:
    return avatar_square(147, padding=0.05)


large = make_large()
large.convert("RGB").save(OUT / "wizard_large.png", optimize=True)
small = make_small()
small.save(OUT / "wizard_small.png", optimize=True)
print("Generated", OUT / "wizard_large.png", large.size)
print("Generated", OUT / "wizard_small.png", small.size)
