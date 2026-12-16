from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QWidget

from config import COLORS
from i18n import tr
from ui.animations import fade_in, pulse


def sort_options() -> list[str]:
    return [tr("sort.popular"), tr("sort.new"), tr("sort.rating"), tr("sort.downloads")]


class TopBar(QWidget):
    search_changed = Signal(str)
    sort_changed = Signal(str)
    play_requested = Signal()
    room_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("topbar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(64)
        self.setStyleSheet(f"#topbar {{ background-color: {COLORS['bg_sidebar']}; }}")
        self._running = False
        self._build()

    def _build(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 14, 20, 14)
        layout.setSpacing(14)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(tr("search.placeholder"))
        self.search_input.setMinimumHeight(36)
        self.search_input.setMaximumWidth(420)
        self.search_input.textChanged.connect(self.search_changed.emit)
        layout.addWidget(self.search_input)

        self.sort_combo = QComboBox()
        self.sort_combo.addItems(sort_options())
        self.sort_combo.setMinimumHeight(36)
        self.sort_combo.setMinimumWidth(170)
        self.sort_combo.currentTextChanged.connect(self.sort_changed.emit)
        layout.addWidget(self.sort_combo)

        layout.addStretch()

        self.status_badge = QLabel()
        self.status_badge.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status_badge)

        self.room_btn = QPushButton(tr("room.open_button"))
        self.room_btn.setMinimumHeight(36)
        self.room_btn.setCursor(Qt.PointingHandCursor)
        self.room_btn.setStyleSheet(
            f"QPushButton {{ background-color: {COLORS['bg_card']}; color: {COLORS['text_primary']};"
            f" border: 1px solid #333A47; border-radius: 8px; padding: 8px 16px;"
            " font-size: 13px; font-weight: 600; }"
            f"QPushButton:hover {{ background-color: {COLORS['bg_hover']};"
            f" border-color: {COLORS['accent']}; }}"
        )
        self.room_btn.clicked.connect(self.room_requested.emit)
        layout.addWidget(self.room_btn)

        self.play_btn = QPushButton(tr("play.button"))
        self.play_btn.setMinimumHeight(36)
        self.play_btn.setMinimumWidth(120)
        self.play_btn.setCursor(Qt.PointingHandCursor)
        self.play_btn.setStyleSheet(
            f"QPushButton {{ background-color: {COLORS['accent']}; color: #FFFFFF; border: none;"
            " border-radius: 6px; padding: 8px 18px; font-size: 13px; font-weight: 700; }"
            f"QPushButton:hover {{ background-color: {COLORS['accent_hover']}; }}"
            f"QPushButton:disabled {{ background-color: {COLORS['bg_hover']};"
            f" color: {COLORS['text_secondary']}; }}"
        )
        self.play_btn.clicked.connect(self.play_requested.emit)
        layout.addWidget(self.play_btn)

        self.set_status(tr("status.original"), "success")

    def set_status(self, text: str, tone: str = "success") -> None:
        if self.status_badge.text().endswith(text):
            return
        changed = bool(self.status_badge.text())
        color = COLORS.get(tone, COLORS["success"])
        red, green, blue = (int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        soft = f"rgba({red}, {green}, {blue}, 0.12)"
        edge = f"rgba({red}, {green}, {blue}, 0.35)"
        self.status_badge.setText(f"●  {text}")
        if changed:
            pulse(self.status_badge, duration=420)
        else:
            fade_in(self.status_badge, duration=200)
        self.status_badge.setStyleSheet(
            f"color: {color};"
            f"background-color: {soft};"
            f"border: 1px solid {edge};"
            "border-radius: 14px;"
            "padding: 6px 14px;"
            "font-size: 12px;"
            "font-weight: 600;"
        )

    def set_play_state(self, running: bool) -> None:
        if running == self._running:
            return
        self._running = running
        self.play_btn.setText(tr("play.running") if running else tr("play.button"))
        self.play_btn.setEnabled(not running)
        pulse(self.play_btn, duration=460)

    def sort_index(self) -> int:
        return max(0, self.sort_combo.currentIndex())
