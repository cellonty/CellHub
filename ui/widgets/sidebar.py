from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from config import COLORS, resource_path
from i18n import tr
from modules.storage import APP_VERSION
from ui.icons import icon, icon_size

NAV_ITEMS = (
    ("workshop_btn", "nav.workshop", "nav_workshop", "nav_workshop_active"),
    ("library_btn", "nav.library", "nav_library", "nav_library_active"),
    ("history_btn", "nav.history", "nav_history", "nav_history_active"),
    ("help_btn", "nav.help", "nav_help", "nav_help_active"),
    ("settings_btn", "nav.settings", "nav_settings", "nav_settings_active"),
)


def build_sidebar_styles() -> str:
    c = COLORS
    return f"""
#sidebar {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {c['bg_sidebar']}, stop:0.55 {c['bg_sidebar']}, stop:1 {c['bg_main']});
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
    background: transparent;
    border: none;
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
    border: 1px solid transparent;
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
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 {c['accent_soft']}, stop:1 rgba(0, 0, 0, 0));
    color: {c['link']};
    border: 1px solid {c['border_strong']};
    border-left: 3px solid {c['accent']};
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
QPushButton#updateBadge {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 {c['accent_hover']}, stop:1 {c['accent']});
    color: {c['on_accent']};
    border: none;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 11px;
    font-weight: 700;
}}
QPushButton#updateBadge:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #7FB2FF, stop:1 {c['accent_hover']});
}}
"""


class Sidebar(QWidget):
    update_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(232)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._build()
        self.setStyleSheet(build_sidebar_styles())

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
                QPixmap(str(logo_path)).scaled(38, 38, Qt.KeepAspectRatio, Qt.SmoothTransformation)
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
        for attr, key, normal_icon, _active_icon in NAV_ITEMS:
            button = QPushButton(tr(key))
            button.setObjectName("navButton")
            button.setIcon(icon(normal_icon))
            button.setIconSize(icon_size(18))
            button.setCursor(Qt.PointingHandCursor)
            button.setMinimumHeight(42)
            nav_layout.addWidget(button)
            setattr(self, attr, button)
        layout.addWidget(nav_holder)

        layout.addStretch()

        footer = QHBoxLayout()
        footer.setContentsMargins(16, 10, 16, 16)
        footer.setSpacing(8)
        version = QLabel(f"v{APP_VERSION}")
        version.setObjectName("versionChip")
        footer.addWidget(version)
        footer.addStretch()
        self.update_btn = QPushButton(tr("update.badge"))
        self.update_btn.setObjectName("updateBadge")
        self.update_btn.setIcon(icon("refresh_white"))
        self.update_btn.setIconSize(icon_size(14))
        self.update_btn.setCursor(Qt.PointingHandCursor)
        self.update_btn.hide()
        self.update_btn.clicked.connect(self.update_requested.emit)
        footer.addWidget(self.update_btn)
        layout.addLayout(footer)

        self.workshop_btn.setProperty("active", True)

    def set_update_available(self, available: bool) -> None:
        self.update_btn.setVisible(available)

    @staticmethod
    def _logo_path() -> Path | None:
        for name in ("logo.png", "logo.ico"):
            candidate = resource_path("assets", name)
            if candidate.exists():
                return candidate
        return None

    def set_active(self, button: QPushButton) -> None:
        for attr, _key, normal_icon, active_icon in NAV_ITEMS:
            candidate = getattr(self, attr)
            candidate.setProperty("active", candidate is button)
            candidate.setIcon(icon(active_icon if candidate is button else normal_icon))
            candidate.style().unpolish(candidate)
            candidate.style().polish(candidate)
            candidate.update()

    def clear_active(self) -> None:
        for attr, _key, normal_icon, _active_icon in NAV_ITEMS:
            candidate = getattr(self, attr)
            candidate.setProperty("active", False)
            candidate.setIcon(icon(normal_icon))
            candidate.style().unpolish(candidate)
            candidate.style().polish(candidate)
            candidate.update()
