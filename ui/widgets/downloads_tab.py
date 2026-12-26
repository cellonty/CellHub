from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from config import COLORS
from i18n import tr
from ui.animations import animate_progress
from ui.icons import pixmap


def format_bytes(value: int) -> str:
    size = float(value or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} GB"


def build_downloads_styles() -> str:
    c = COLORS
    return f"""
#downloadsPage {{
    background-color: {c['bg_main']};
}}
#downloadsCount {{
    color: {c['text_secondary']};
    font-size: 12px;
    font-weight: 600;
}}
#downloadRow {{
    border-radius: 10px;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {c['bg_card']}, stop:1 {c['bg_card_alt']});
    border: 1px solid {c['border']};
}}
#downloadRow:hover {{
    border-color: {c['border_strong']};
}}
#rowName {{
    color: {c['text_primary']};
    font-size: 13px;
    font-weight: 650;
}}
#rowStatus {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#rowStatus[tone="accent"] {{ color: {c['link']}; font-weight: 600; }}
#rowStatus[tone="success"] {{ color: {c['success']}; font-weight: 600; }}
#rowStatus[tone="error"] {{ color: {c['error']}; font-weight: 600; }}
QPushButton#rowCancel {{
    background-color: {c['bg_hover']};
    color: {c['text_primary']};
    border: none;
    border-radius: 7px;
    font-size: 11px;
    font-weight: 600;
    padding: 4px 10px;
}}
QPushButton#rowCancel:hover {{
    background-color: {c['error_soft']};
    color: {c['error']};
}}
QPushButton#rowCancel:disabled {{ color: {c['text_muted']}; }}
QProgressBar#rowProgress {{
    background-color: {c['bg_hover']};
    border: none;
    border-radius: 3px;
}}
QProgressBar#rowProgress::chunk {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 {c['accent']}, stop:1 {c['accent_hover']});
    border-radius: 3px;
}}
#downloadsEmptyGlyph {{ color: {c['text_muted']}; }}
#downloadsEmptyTitle {{
    color: {c['text_primary']};
    font-size: 18px;
    font-weight: 700;
}}
#downloadsEmptyHint {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#pageFooter {{
    background-color: {c['bg_sidebar']};
    border-top: 1px solid {c['border']};
}}
"""


class DownloadRow(QWidget):
    cancel_requested = Signal(str)

    def __init__(self, item: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("downloadRow")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.item_id = str(item.get("id") or "")
        self._build(item)

    def _build(self, item: dict) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 9, 16, 9)
        layout.setSpacing(14)

        title = str(item.get("name") or "")
        name = QLabel(title)
        name.setTextFormat(Qt.PlainText)
        name.setObjectName("rowName")
        name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        name.setWordWrap(True)
        name.setToolTip(title)
        layout.addWidget(name, 2)

        self.progress = QProgressBar()
        self.progress.setObjectName("rowProgress")
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        layout.addWidget(self.progress, 1)

        self.status = QLabel("")
        self.status.setObjectName("rowStatus")
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.status.setWordWrap(True)
        self.status.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(self.status, 2)

        self.cancel_btn = QPushButton(tr("downloads.cancel"))
        self.cancel_btn.setObjectName("rowCancel")
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.setMinimumSize(96, 30)
        self.cancel_btn.clicked.connect(lambda: self.cancel_requested.emit(self.item_id))
        layout.addWidget(self.cancel_btn)

        self.apply(item)

    def _set_tone(self, text: str, tone: str) -> None:
        self.status.setText(text)
        self.status.setProperty("tone", tone)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def apply(self, item: dict) -> None:
        status = str(item.get("status") or "")
        progress = float(item.get("progress") or 0)
        animate_progress(self.progress, progress)

        downloaded = int(item.get("downloaded") or 0)
        total = int(item.get("total") or 0)
        speed = float(item.get("speed") or 0)

        if status == "downloading":
            parts = []
            if total:
                parts.append(f"{format_bytes(downloaded)} / {format_bytes(total)}")
            if speed > 0:
                parts.append(f"{format_bytes(int(speed))}/s")
            parts.append(f"{progress:.0f}%")
            self._set_tone("   ".join(parts), "accent")
        elif status == "extracting":
            self._set_tone(tr("downloads.extracting"), "accent")
        elif status == "completed":
            self._set_tone(tr("downloads.completed"), "success")
        elif status == "cancelled":
            self._set_tone(tr("downloads.cancelled"), "muted")
        elif status == "error":
            self._set_tone(tr("downloads.failed"), "error")
        elif status == "preparing":
            self._set_tone(tr("downloads.preparing"), "muted")
        else:
            self._set_tone(tr("downloads.queued"), "muted")

        self.cancel_btn.setText(
            tr("downloads.remove")
            if status in ("completed", "cancelled", "error")
            else tr("downloads.cancel")
        )


class DownloadsTab(QWidget):
    cancel_requested = Signal(str)
    clear_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("downloadsPage")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._rows: dict[str, DownloadRow] = {}
        self._build()
        self.setStyleSheet(build_downloads_styles())

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(24, 16, 24, 8)
        self.count_label = QLabel("")
        self.count_label.setObjectName("downloadsCount")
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
        self.list_layout.addStretch()
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll, 1)

        self.empty_widget = QWidget()
        empty_layout = QVBoxLayout(self.empty_widget)
        empty_layout.setAlignment(Qt.AlignCenter)
        empty_layout.setSpacing(8)
        glyph = QLabel()
        glyph.setObjectName("downloadsEmptyGlyph")
        glyph.setAlignment(Qt.AlignCenter)
        glyph.setPixmap(pixmap("download_gray", 64))
        empty_layout.addWidget(glyph)
        title = QLabel(tr("downloads.empty.title"))
        title.setObjectName("downloadsEmptyTitle")
        title.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(title)
        hint = QLabel(tr("downloads.empty.hint"))
        hint.setObjectName("downloadsEmptyHint")
        hint.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(hint)
        self.empty_widget.hide()
        layout.addWidget(self.empty_widget, 1)

        footer = QWidget()
        footer.setObjectName("pageFooter")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(24, 12, 24, 12)
        footer_layout.addStretch()
        self.clear_btn = QPushButton(tr("downloads.clear"))
        self.clear_btn.setObjectName("secondaryBtn")
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.setMinimumHeight(34)
        self.clear_btn.clicked.connect(self.clear_requested.emit)
        footer_layout.addWidget(self.clear_btn)
        self.footer = footer
        layout.addWidget(footer)
        self._update_state([])

    def update_downloads(self, items: list[dict]) -> None:
        incoming = {str(item.get("id")): item for item in items}
        for item_id in list(self._rows):
            if item_id not in incoming:
                row = self._rows.pop(item_id)
                row.setParent(None)
                row.deleteLater()

        for item_id, item in incoming.items():
            row = self._rows.get(item_id)
            if row is None:
                row = DownloadRow(item)
                row.cancel_requested.connect(self.cancel_requested.emit)
                self._rows[item_id] = row
                self.list_layout.insertWidget(self.list_layout.count() - 1, row)
            else:
                row.apply(item)

        self._update_state(items)

    def _update_state(self, items: list[dict]) -> None:
        has_rows = bool(self._rows)
        self.scroll.setVisible(has_rows)
        self.empty_widget.setVisible(not has_rows)
        self.footer.setVisible(has_rows)
        if has_rows:
            self.count_label.setText(tr("downloads.count", count=len(self._rows)))
            self.clear_btn.setEnabled(
                any(item.get("status") in ("completed", "cancelled", "error") for item in items)
            )
        else:
            self.count_label.setText("")
