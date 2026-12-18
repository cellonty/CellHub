from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from config import COLORS
from i18n import tr
from ui.styles import build_styles


def build_update_styles() -> str:
    c = COLORS
    return f"""
#updateHeading {{
    color: {c['text_primary']};
    font-size: 20px;
    font-weight: 800;
}}
#updateCurrent {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#updateNotesTitle {{
    color: {c['text_muted']};
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 1.3px;
}}
#updateNotes {{
    background-color: {c['bg_card']};
    border: 1px solid {c['border']};
    border-radius: 12px;
    color: {c['text_secondary']};
    font-size: 12px;
}}
#updateStatus {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#updateStatus[tone="error"] {{
    color: {c['error']};
    font-weight: 600;
}}
#updateStatus[tone="success"] {{
    color: {c['success']};
    font-weight: 600;
}}
QProgressBar#updateProgress {{
    background-color: {c['bg_hover']};
    border: none;
    border-radius: 4px;
    height: 8px;
}}
QProgressBar#updateProgress::chunk {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 {c['accent']}, stop:1 {c['accent_hover']});
    border-radius: 4px;
}}
QPushButton#updateLater {{
    background-color: {c['bg_card']};
    color: {c['text_primary']};
    border: 1px solid {c['border_strong']};
    border-radius: 10px;
    padding: 9px 18px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#updateLater:hover {{
    background-color: {c['bg_hover']};
    border-color: {c['accent']};
}}
"""


class UpdateDialog(QDialog):
    install_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(tr("update.title"))
        self.setMinimumWidth(520)
        self.setStyleSheet(build_styles() + build_update_styles())
        self._release: dict = {}
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        self.heading = QLabel("")
        self.heading.setObjectName("updateHeading")
        self.heading.setWordWrap(True)
        root.addWidget(self.heading)

        self.current_label = QLabel("")
        self.current_label.setObjectName("updateCurrent")
        root.addWidget(self.current_label)

        notes_title = QLabel(tr("update.notes"))
        notes_title.setObjectName("updateNotesTitle")
        root.addWidget(notes_title)

        self.notes_label = QLabel("")
        self.notes_label.setObjectName("updateNotes")
        self.notes_label.setTextFormat(Qt.PlainText)
        self.notes_label.setWordWrap(True)
        self.notes_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.notes_label.setContentsMargins(14, 12, 14, 12)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.notes_label)
        scroll.setMinimumHeight(150)
        scroll.setMaximumHeight(220)
        root.addWidget(scroll, 1)

        self.progress = QProgressBar()
        self.progress.setObjectName("updateProgress")
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.hide()
        root.addWidget(self.progress)

        self.status = QLabel("")
        self.status.setObjectName("updateStatus")
        self.status.setWordWrap(True)
        root.addWidget(self.status)

        buttons = QHBoxLayout()
        buttons.addStretch()
        self.install_btn = QPushButton(tr("update.install"))
        self.install_btn.setMinimumHeight(38)
        self.install_btn.setCursor(Qt.PointingHandCursor)
        self.install_btn.clicked.connect(self.install_requested.emit)
        buttons.addWidget(self.install_btn)

        self.later_btn = QPushButton(tr("update.later"))
        self.later_btn.setObjectName("updateLater")
        self.later_btn.setMinimumHeight(38)
        self.later_btn.setCursor(Qt.PointingHandCursor)
        self.later_btn.clicked.connect(self.reject)
        buttons.addWidget(self.later_btn)
        root.addLayout(buttons)

    def set_release(self, release: dict, current_version: str) -> None:
        self._release = dict(release)
        self.heading.setText(tr("update.heading", version=release.get("version") or ""))
        self.current_label.setText(tr("update.current", version=current_version))
        notes = str(release.get("notes") or "").strip()
        self.notes_label.setText(notes or tr("update.no_notes"))

    def set_progress(self, percent: float, text: str = "") -> None:
        self.progress.show()
        self.progress.setValue(int(max(0, min(100, percent))))
        if text:
            self.status.setText(text)
            self.status.setProperty("tone", "muted")
            self.status.style().unpolish(self.status)
            self.status.style().polish(self.status)

    def set_installing(self, text: str) -> None:
        self.install_btn.setEnabled(False)
        self.later_btn.setEnabled(False)
        self.status.setText(text)
        self.status.setProperty("tone", "success")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def set_error(self, text: str) -> None:
        self.install_btn.setEnabled(True)
        self.later_btn.setEnabled(True)
        self.progress.hide()
        self.status.setText(text)
        self.status.setProperty("tone", "error")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
