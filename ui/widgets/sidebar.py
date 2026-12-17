from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from config import COLORS, resource_path
from i18n import tr
from modules.storage import APP_VERSION

NAV_STYLES = """
QPushButton {{
    background-color: transparent;
    color: {secondary};
    border: none;
    border-left: 3px solid transparent;
    padding: 12px 14px;
    font-size: 13px;
    font-weight: 600;
    text-align: left;
}}
QPushButton:hover {{
    background-color: {hover};
    color: {text};
}}
QPushButton[active="true"] {{
    background-color: {hover};
    color: {accent};
    border-left: 3px solid {accent};
}}
"""


class Sidebar(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(212)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"#sidebar {{ background-color: {COLORS['bg_sidebar']}; }}")
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 18, 16, 18)
        header_layout.setSpacing(10)
        header_layout.setAlignment(Qt.AlignVCenter)

        logo_path = self._logo_path()
        if logo_path is not None:
            logo = QLabel()
            logo.setFixedSize(38, 38)
            logo.setAlignment(Qt.AlignCenter)
            logo.setStyleSheet("background-color: #101014; border-radius: 10px; border: 1px solid #2A2A31;")
            logo.setPixmap(
                QPixmap(str(logo_path)).scaled(30, 30, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
            header_layout.addWidget(logo)

        title = QLabel(tr("app.title"))
        title.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 17px; font-weight: 700; letter-spacing: 0.5px;"
        )
        header_layout.addWidget(title)
        header_layout.addStretch()
        layout.addWidget(header)

        divider = QWidget()
        divider.setFixedHeight(1)
        divider.setStyleSheet(f"background-color: {COLORS['bg_card']};")
        layout.addWidget(divider)

        nav_style = NAV_STYLES.format(
            secondary=COLORS["text_secondary"],
            hover=COLORS["bg_hover"],
            text=COLORS["text_primary"],
            accent=COLORS["accent"],
        )
        self.workshop_btn = self._nav_button(tr("nav.workshop"), nav_style)
        self.library_btn = self._nav_button(tr("nav.library"), nav_style)
        self.help_btn = self._nav_button(tr("nav.help"), nav_style)
        self.settings_btn = self._nav_button(tr("nav.settings"), nav_style)
        for button in (self.workshop_btn, self.library_btn, self.help_btn, self.settings_btn):
            layout.addWidget(button)

        layout.addStretch()

        version = QLabel(f"v{APP_VERSION}")
        version.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 10px; padding: 12px 18px;"
        )
        layout.addWidget(version)

        self.workshop_btn.setProperty("active", True)

    @staticmethod
    def _logo_path() -> Path | None:
        for name in ("logo.png", "logo.ico"):
            candidate = resource_path("assets", name)
            if candidate.exists():
                return candidate
        return None

    @staticmethod
    def _nav_button(text: str, style: str) -> QPushButton:
        button = QPushButton(text)
        button.setCursor(Qt.PointingHandCursor)
        button.setStyleSheet(style)
        return button

    def set_active(self, button: QPushButton) -> None:
        for candidate in (self.workshop_btn, self.library_btn, self.help_btn, self.settings_btn):
            candidate.setProperty("active", candidate is button)
            candidate.style().unpolish(candidate)
            candidate.style().polish(candidate)
