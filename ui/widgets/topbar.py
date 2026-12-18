from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from config import COLORS
from i18n import tr
from ui.animations import fade_in, pulse
from ui.icons import icon, icon_size


def sort_options() -> list[str]:
    return [
        tr("sort.popular"),
        tr("sort.new"),
        tr("sort.rating"),
        tr("sort.downloads"),
        tr("sort.name"),
    ]


def build_topbar_styles() -> str:
    c = COLORS
    return f"""
#topbar {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 {c['bg_sidebar']}, stop:1 #131823);
    border-bottom: 1px solid {c['border']};
}}
#pageTitle {{
    color: {c['text_primary']};
    font-size: 20px;
    font-weight: 800;
}}
#pageSubtitle {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
QLineEdit#searchInput {{
    background-color: {c['bg_input']};
    min-height: 38px;
    padding: 0 14px;
    border-radius: 10px;
}}
QComboBox#sortCombo {{
    min-height: 38px;
    padding: 0 14px;
}}
QPushButton#playButton {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {c['accent_hover']}, stop:1 {c['accent']});
    color: {c['on_accent']};
    border: none;
    border-radius: 10px;
    padding: 9px 22px;
    font-size: 13px;
    font-weight: 700;
}}
QPushButton#playButton:hover {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #8FBBFF, stop:1 {c['accent_hover']});
}}
QPushButton#playButton:disabled {{
    background-color: {c['bg_hover']};
    color: {c['text_muted']};
}}
"""


class TopBar(QWidget):
    search_changed = Signal(str)
    sort_changed = Signal(str)
    play_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("topbar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(84)
        self._running = False
        self._status_text = ""
        self._status_tone = "success"
        self._build()
        self.setStyleSheet(build_topbar_styles())
        self._apply_status_style(animate=False)

    def _build(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(26, 14, 26, 14)
        layout.setSpacing(14)

        titles = QVBoxLayout()
        titles.setSpacing(1)
        self.title_label = QLabel(tr("nav.workshop"))
        self.title_label.setObjectName("pageTitle")
        titles.addWidget(self.title_label)
        self.subtitle_label = QLabel(tr("workshop.subtitle"))
        self.subtitle_label.setObjectName("pageSubtitle")
        titles.addWidget(self.subtitle_label)
        layout.addLayout(titles)

        layout.addStretch()

        self.search_input = QLineEdit()
        self.search_input.setObjectName("searchInput")
        self.search_input.setPlaceholderText(tr("search.placeholder"))
        self.search_input.setMinimumHeight(38)
        self.search_input.setFixedWidth(330)
        self.search_input.addAction(icon("search_gray"), QLineEdit.ActionPosition.LeadingPosition)
        self.search_input.textChanged.connect(self.search_changed.emit)
        layout.addWidget(self.search_input)

        self.sort_combo = QComboBox()
        self.sort_combo.setObjectName("sortCombo")
        self.sort_combo.addItems(sort_options())
        self.sort_combo.setMinimumHeight(38)
        self.sort_combo.setMinimumWidth(160)
        self.sort_combo.currentTextChanged.connect(self.sort_changed.emit)
        layout.addWidget(self.sort_combo)

        self.status_badge = QLabel()
        self.status_badge.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status_badge)

        self.play_btn = QPushButton(tr("play.button"))
        self.play_btn.setObjectName("playButton")
        self.play_btn.setMinimumHeight(40)
        self.play_btn.setMinimumWidth(122)
        self.play_btn.setCursor(Qt.PointingHandCursor)
        self.play_btn.setIcon(icon("play_white"))
        self.play_btn.setIconSize(icon_size(16))
        self.play_btn.clicked.connect(self.play_requested.emit)
        layout.addWidget(self.play_btn)

        self._apply_status_style(animate=False)

    def set_page(self, title: str, subtitle: str) -> None:
        self.title_label.setText(title)
        self.subtitle_label.setText(subtitle)

    def set_status(self, text: str, tone: str = "success") -> None:
        if self._status_text == text and self._status_tone == tone:
            return
        changed = bool(self.status_badge.text())
        self._status_text = text
        self._status_tone = tone
        self._apply_status_style(animate=True, changed=changed)

    def _apply_status_style(self, animate: bool = True, changed: bool = True) -> None:
        c = COLORS
        color = c.get(self._status_tone, c["success"])
        soft = c.get(f"{self._status_tone}_soft", c["success_soft"])
        self.status_badge.setText(f"●  {self._status_text}")
        self.status_badge.setStyleSheet(
            f"color: {color};"
            f"background-color: {soft};"
            f"border: 1px solid {color};"
            "border-radius: 15px;"
            "padding: 7px 14px;"
            "font-size: 12px;"
            "font-weight: 600;"
        )
        if not animate:
            return
        if changed:
            pulse(self.status_badge, duration=420)
        else:
            fade_in(self.status_badge, duration=200)

    def set_play_state(self, running: bool) -> None:
        if running == self._running:
            return
        self._running = running
        self.play_btn.setText(tr("play.running") if running else tr("play.button"))
        self.play_btn.setIcon(icon("gamepad_gray" if running else "play_white"))
        self.play_btn.setEnabled(not running)
        pulse(self.play_btn, duration=460)

    def sort_index(self) -> int:
        return max(0, self.sort_combo.currentIndex())
