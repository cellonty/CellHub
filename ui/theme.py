from __future__ import annotations

from config import COLORS

THEME_DARK = "dark"
THEME_LIGHT = "light"
DEFAULT_THEME = THEME_DARK

DARK = {
    "bg_main": "#0E1015",
    "bg_sidebar": "#12151C",
    "bg_card": "#181C24",
    "bg_card_alt": "#1D222C",
    "bg_hover": "#242A36",
    "bg_input": "#151920",
    "border": "#252B36",
    "border_strong": "#343C4A",
    "accent": "#3472E0",
    "accent_hover": "#4A85EE",
    "accent_pressed": "#2A5FC0",
    "link": "#7DADFF",
    "accent_soft": "rgba(52, 114, 224, 0.20)",
    "text_primary": "#F2F5FB",
    "text_secondary": "#9BA5B7",
    "text_muted": "#7B8699",
    "on_accent": "#FFFFFF",
    "success": "#3DD68C",
    "success_soft": "rgba(61, 214, 140, 0.14)",
    "warning": "#F5B94A",
    "warning_soft": "rgba(245, 185, 74, 0.14)",
    "error": "#FF6B81",
    "error_soft": "rgba(255, 107, 129, 0.14)",
    "star": "#FFC94D",
    "chip_bg": "#212734",
    "scrollbar": "#333B4A",
    "scrollbar_hover": "#4C8DFF",
    "badge_bakkes": "#8A5CF6",
    "badge_leth": "#F08A3C",
    "badge_workshop": "#3B82F6",
    "badge_text": "#FFFFFF",
    "card_image_bg": "#0B0D11",
    "hero_glow": "rgba(76, 141, 255, 0.10)",
    "shadow": "rgba(0, 0, 0, 110)",
}

LIGHT = {
    "bg_main": "#F3F5FA",
    "bg_sidebar": "#FFFFFF",
    "bg_card": "#FFFFFF",
    "bg_card_alt": "#F2F5FA",
    "bg_hover": "#E8EDF6",
    "bg_input": "#FFFFFF",
    "border": "#DDE4EF",
    "border_strong": "#C4CEDD",
    "accent": "#1B63D6",
    "accent_hover": "#3578E8",
    "accent_pressed": "#154EB0",
    "link": "#1B63D6",
    "accent_soft": "rgba(27, 99, 214, 0.10)",
    "text_primary": "#16202E",
    "text_secondary": "#5D6B80",
    "text_muted": "#647084",
    "on_accent": "#FFFFFF",
    "success": "#0C7A4F",
    "success_soft": "rgba(23, 165, 108, 0.12)",
    "warning": "#9C6117",
    "warning_soft": "rgba(201, 135, 26, 0.14)",
    "error": "#C62F4A",
    "error_soft": "rgba(217, 72, 98, 0.12)",
    "star": "#E8A400",
    "chip_bg": "#EEF2F8",
    "scrollbar": "#C5CFDF",
    "scrollbar_hover": "#2F7BF6",
    "badge_bakkes": "#7C4DF0",
    "badge_leth": "#E07B28",
    "badge_workshop": "#2F6FE0",
    "badge_text": "#FFFFFF",
    "card_image_bg": "#E9EEF6",
    "hero_glow": "rgba(47, 123, 246, 0.08)",
    "shadow": "rgba(20, 40, 80, 40)",
}

assert set(DARK) == set(LIGHT)

_current = DEFAULT_THEME


def normalize_theme(name: str | None) -> str:
    return name if name in (THEME_DARK, THEME_LIGHT) else DEFAULT_THEME


def apply_theme(name: str | None) -> str:
    global _current
    _current = normalize_theme(name)
    palette = DARK if _current == THEME_DARK else LIGHT
    COLORS.clear()
    COLORS.update(palette)
    return _current


def current_theme() -> str:
    return _current


def is_dark() -> bool:
    return _current == THEME_DARK


apply_theme(DEFAULT_THEME)
