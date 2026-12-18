from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from config import COLORS
from i18n import tr
from ui.icons import icon, icon_size, pixmap


def build_history_styles() -> str:
    c = COLORS
    return f"""
#historyPage {{
    background-color: {c['bg_main']};
}}
#historyCount {{
    color: {c['text_secondary']};
    font-size: 12px;
    font-weight: 600;
}}
#historyCard {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {c['bg_card']}, stop:1 {c['bg_card_alt']});
    border: 1px solid {c['border']};
    border-radius: 12px;
}}
#historyName {{
    color: {c['text_primary']};
    font-size: 14px;
    font-weight: 650;
}}
#historyMeta {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#historyStatus {{
    border-radius: 7px;
    padding: 3px 9px;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 0.5px;
}}
#historyStatus[tone="success"] {{
    background-color: {c['success_soft']};
    color: {c['success']};
}}
#historyStatus[tone="error"] {{
    background-color: {c['error_soft']};
    color: {c['error']};
}}
QPushButton#historyAction {{
    background-color: {c['bg_hover']};
    color: {c['text_primary']};
    border: 1px solid {c['border_strong']};
    border-radius: 8px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 650;
}}
QPushButton#historyAction:hover {{
    border-color: {c['accent']};
    color: {c['link']};
}}
#historyEmptyGlyph {{
    color: {c['text_muted']};
    font-size: 44px;
}}
#historyEmptyTitle {{
    color: {c['text_primary']};
    font-size: 18px;
    font-weight: 700;
}}
#historyEmptyHint {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#pageFooter {{
    background-color: {c['bg_sidebar']};
    border-top: 1px solid {c['border']};
}}
"""


def format_date(value: str) -> str:
    text = str(value or "")
    if "T" in text:
        date_part, _, time_part = text.partition("T")
        return f"{date_part}  {time_part[:5]}"
    return text


class HistoryRow(QFrame):
    redownload_requested = Signal(str, str)

    def __init__(self, entry: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("historyCard")
        self.entry = entry
        uid = str(entry.get("uid") or "")
        name = str(entry.get("name") or "Unknown map")
        status = str(entry.get("status") or "completed")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 11, 14, 11)
        layout.setSpacing(12)

        text = QVBoxLayout()
        text.setSpacing(2)
        name_label = QLabel(name)
        name_label.setObjectName("historyName")
        text.addWidget(name_label)
        meta_parts = [format_date(str(entry.get("timestamp") or ""))]
        author = str(entry.get("author") or "")
        if author:
            meta_parts.append(author)
        source = str(entry.get("source") or "")
        if source:
            meta_parts.append(source)
        meta = QLabel("  ·  ".join(part for part in meta_parts if part))
        meta.setObjectName("historyMeta")
        text.addWidget(meta)
        layout.addLayout(text, 1)

        if status == "failed":
            label = tr("history.status.failed")
            tone = "error"
        elif status == "deleted":
            label = tr("history.status.deleted")
            tone = "muted"
        else:
            label = tr("history.status.completed")
            tone = "success"
        status_label = QLabel(label)
        status_label.setObjectName("historyStatus")
        status_label.setProperty("tone", tone)
        layout.addWidget(status_label, 0, Qt.AlignVCenter)

        redownload = QPushButton(tr("history.redownload"))
        redownload.setObjectName("historyAction")
        redownload.setIcon(icon("rotate_gray"))
        redownload.setIconSize(icon_size(14))
        redownload.setVisible(status != "deleted")
        redownload.setCursor(Qt.PointingHandCursor)
        redownload.setMinimumHeight(32)
        redownload.clicked.connect(lambda: self.redownload_requested.emit(uid, name))
        layout.addWidget(redownload)


class HistoryTab(QWidget):
    redownload_requested = Signal(str, str)
    clear_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("historyPage")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._entries: list[dict] = []
        self._build()
        self.setStyleSheet(build_history_styles())

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(24, 16, 24, 8)
        self.count_label = QLabel("")
        self.count_label.setObjectName("historyCount")
        header_layout.addWidget(self.count_label)
        header_layout.addStretch()
        layout.addWidget(header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(self.container)
        self.list_layout.setContentsMargins(24, 8, 24, 20)
        self.list_layout.setSpacing(10)
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll, 1)

        self.empty_widget = QWidget()
        empty_layout = QVBoxLayout(self.empty_widget)
        empty_layout.setAlignment(Qt.AlignCenter)
        empty_layout.setSpacing(8)
        glyph = QLabel()
        glyph.setObjectName("historyEmptyGlyph")
        glyph.setAlignment(Qt.AlignCenter)
        glyph.setPixmap(pixmap("empty_history", 72))
        empty_layout.addWidget(glyph)
        title = QLabel(tr("history.empty.title"))
        title.setObjectName("historyEmptyTitle")
        title.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(title)
        hint = QLabel(tr("history.empty.hint"))
        hint.setObjectName("historyEmptyHint")
        hint.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(hint)
        self.empty_widget.hide()
        layout.addWidget(self.empty_widget, 1)

        footer = QWidget()
        footer.setObjectName("pageFooter")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(24, 12, 24, 12)
        footer_layout.addStretch()
        self.clear_btn = QPushButton(tr("history.clear"))
        self.clear_btn.setObjectName("secondaryBtn")
        self.clear_btn.setIcon(icon("trash_gray"))
        self.clear_btn.setIconSize(icon_size(15))
        self.clear_btn.setMinimumHeight(36)
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.clicked.connect(self._confirm_clear)
        footer_layout.addWidget(self.clear_btn)
        self.footer = footer
        layout.addWidget(footer)

    def set_entries(self, entries: list[dict]) -> None:
        self._entries = list(entries or [])
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()

        if not self._entries:
            self.scroll.hide()
            self.empty_widget.show()
            self.count_label.setText("")
            self.clear_btn.setEnabled(False)
            return

        self.scroll.show()
        self.empty_widget.hide()
        self.clear_btn.setEnabled(True)
        self.count_label.setText(tr("history.count", count=len(self._entries)))
        for entry in self._entries:
            row = HistoryRow(entry)
            row.redownload_requested.connect(self.redownload_requested.emit)
            self.list_layout.addWidget(row)
        self.list_layout.addStretch()

    def _confirm_clear(self) -> None:
        answer = QMessageBox.question(
            self,
            tr("history.clear.title"),
            tr("history.clear.question"),
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self.clear_requested.emit()
