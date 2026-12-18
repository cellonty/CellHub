from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from config import COLORS, resource_path
from i18n import tr
from modules.storage import APP_VERSION

NAV_ITEMS = (
    ("workshop_btn", "nav.workshop", "▦"),
    ("library_btn", "nav.library", "▤"),
    ("help_btn", "nav.help", "?"),
    ("settings_btn", "nav.settings", "⚙"),
)


def build_sidebar_styles() -> str:
    c = COLORS
    return f"""
#sidebar {{
    background-color: {c['bg_sidebar']};
    border-right: 1px solid {c['border']};
}}
#brandTitle {{
    color: {c['text_primary']};
    font-size: 18px;
    font-weight: 800;
    letter-spacing: 0.2px;
}}
#brandSubtitle {{
    color: {c['text_muted']};
    font-size: 11px;
}}
#brandLogo {{
    background-color: {c['bg_card']};
    border: 1px solid {c['border']};
    border-radius: 12px;
}}
#navSection {{
    color: {c['text_muted']};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.4px;
}}
QPushButton#navButton {{
    background-color: transparent;
    color: {c['text_secondary']};
    border: none;
    border-radius: 10px;
    padding: 11px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#navButton:hover {{
    background-color: {c['bg_hover']};
    color: {c['text_primary']};
}}
QPushButton#navButton[active="true"] {{
    background-color: {c['accent_soft']};
    color: {c['link']};
}}
#versionChip {{
    background-color: {c['bg_card']};
    border: 1px solid {c['border']};
    border-radius: 8px;
    color: {c['text_muted']};
    font-size: 11px;
    font-weight: 600;
    padding: 5px 10px;
}}
"""


class Sidebar(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(232)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._build()
        self.refresh_theme()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        brand = QWidget()
        brand_layout = QVBoxLayout(brand)
        brand_layout.setContentsMargins(18, 22, 18, 18)
        brand_layout.setSpacing(0)

        top_row = QHBoxLayout()
        top_row.setSpacing(12)
        logo_path = self._logo_path()
        if logo_path is not None:
            logo = QLabel()
            logo.setObjectName("brandLogo")
            logo.setFixedSize(42, 42)
            logo.setAlignment(Qt.AlignCenter)
            logo.setPixmap(
                QPixmap(str(logo_path)).scaled(28, 28, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
            top_row.addWidget(logo)

        text_column = QVBoxLayout()
        text_column.setSpacing(1)
        title = QLabel(tr("app.title"))
        title.setObjectName("brandTitle")
        text_column.addWidget(title)
        subtitle = QLabel(tr("app.subtitle"))
        subtitle.setObjectName("brandSubtitle")
        subtitle.setWordWrap(True)
        text_column.addWidget(subtitle)
        top_row.addLayout(text_column, 1)
        brand_layout.addLayout(top_row)
        layout.addWidget(brand)

        section = QLabel(tr("nav.section"))
        section.setObjectName("navSection")
        section.setContentsMargins(20, 8, 20, 8)
        layout.addWidget(section)

        nav_holder = QWidget()
        nav_layout = QVBoxLayout(nav_holder)
        nav_layout.setContentsMargins(12, 0, 12, 0)
        nav_layout.setSpacing(4)
        for attr, key, glyph in NAV_ITEMS:
            button = QPushButton(f"{glyph}   {tr(key)}")
            button.setObjectName("navButton")
            button.setCursor(Qt.PointingHandCursor)
            button.setMinimumHeight(42)
            nav_layout.addWidget(button)
            setattr(self, attr, button)
        layout.addWidget(nav_holder)

        layout.addStretch()

        footer = QHBoxLayout()
        footer.setContentsMargins(16, 10, 16, 16)
        version = QLabel(f"v{APP_VERSION}")
        version.setObjectName("versionChip")
        footer.addWidget(version)
        footer.addStretch()
        layout.addLayout(footer)

        self.workshop_btn.setProperty("active", True)

    def refresh_theme(self) -> None:
        self.setStyleSheet(build_sidebar_styles())

    @staticmethod
    def _logo_path() -> Path | None:
        for name in ("logo.png", "logo.ico"):
            candidate = resource_path("assets", name)
            if candidate.exists():
                return candidate
        return None

    def set_active(self, button: QPushButton) -> None:
        for attr, _key, _glyph in NAV_ITEMS:
            candidate = getattr(self, attr)
            candidate.setProperty("active", candidate is button)
            candidate.style().unpolish(candidate)
            candidate.style().polish(candidate)
