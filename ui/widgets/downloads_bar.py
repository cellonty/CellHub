from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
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
from ui.animations import animate_progress

COLLAPSED_HEIGHT = 50
EXPANDED_HEIGHT = 240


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
#downloadsBar {{
    background-color: {c['bg_sidebar']};
    border-top: 1px solid {c['border']};
}}
QPushButton#downloadsToggle {{
    background: transparent;
    border: none;
    text-align: left;
    font-size: 13px;
    font-weight: 700;
    color: {c['text_primary']};
    padding: 4px 0;
}}
QPushButton#downloadsToggle:hover {{ color: {c['link']}; }}
QLabel#downloadsSummary {{
    color: {c['text_secondary']};
    font-size: 11px;
    font-weight: 600;
}}
QPushButton#downloadsClear {{
    background: transparent;
    border: none;
    color: {c['text_secondary']};
    font-size: 11px;
    font-weight: 600;
    padding: 4px 8px;
}}
QPushButton#downloadsClear:hover {{ color: {c['link']}; }}
#downloadRow {{
    border-radius: 8px;
    background: transparent;
}}
#downloadRow:hover {{ background-color: {c['bg_hover']}; }}
QLabel#rowName {{
    color: {c['text_primary']};
    font-size: 12px;
    font-weight: 600;
}}
QLabel#rowStatus {{
    color: {c['text_secondary']};
    font-size: 11px;
}}
QLabel#rowStatus[tone="accent"] {{
    color: {c['link']};
    font-weight: 600;
}}
QLabel#rowStatus[tone="success"] {{
    color: {c['success']};
    font-weight: 600;
}}
QLabel#rowStatus[tone="error"] {{
    color: {c['error']};
    font-weight: 600;
}}
QPushButton#rowCancel {{
    background-color: {c['bg_hover']};
    color: {c['text_primary']};
    border: none;
    border-radius: 6px;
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
    border-radius: 2px;
}}
QProgressBar#rowProgress::chunk {{
    background-color: {c['accent']};
    border-radius: 2px;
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
        layout.setContentsMargins(20, 7, 20, 7)
        layout.setSpacing(14)

        name = QLabel(str(item.get("name") or ""))
        name.setObjectName("rowName")
        name.setFixedWidth(280)
        name.setWordWrap(False)
        layout.addWidget(name)

        self.progress = QProgressBar()
        self.progress.setObjectName("rowProgress")
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(5)
        layout.addWidget(self.progress, 1)

        self.status = QLabel("")
        self.status.setObjectName("rowStatus")
        self.status.setFixedWidth(200)
        self.status.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(self.status)

        self.cancel_btn = QPushButton(tr("downloads.cancel"))
        self.cancel_btn.setObjectName("rowCancel")
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.setFixedSize(90, 28)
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

        self.cancel_btn.setEnabled(
            status in ("queued", "preparing", "downloading", "extracting")
        )
        self.cancel_btn.setText(
            tr("downloads.remove")
            if status in ("completed", "cancelled", "error")
            else tr("downloads.cancel")
        )


class DownloadsBar(QWidget):
    cancel_requested = Signal(str)
    clear_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("downloadsBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._expanded = True
        self._rows: dict[str, DownloadRow] = {}
        self._build()
        self.setFixedHeight(EXPANDED_HEIGHT)
        self.hide()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QWidget()
        header.setFixedHeight(COLLAPSED_HEIGHT)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(22, 0, 22, 0)
        header_layout.setSpacing(12)

        self.toggle_btn = QPushButton("")
        self.toggle_btn.setObjectName("downloadsToggle")
        self.toggle_btn.setCursor(Qt.PointingHandCursor)
        self.toggle_btn.setFixedHeight(30)
        self.toggle_btn.clicked.connect(self.toggle)
        header_layout.addWidget(self.toggle_btn)

        self.summary = QLabel("")
        self.summary.setObjectName("downloadsSummary")
        header_layout.addWidget(self.summary)
        header_layout.addStretch()

        self.clear_btn = QPushButton(tr("downloads.clear"))
        self.clear_btn.setObjectName("downloadsClear")
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.setFixedHeight(28)
        self.clear_btn.clicked.connect(self.clear_requested.emit)
        header_layout.addWidget(self.clear_btn)
        root.addWidget(header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.list_container = QWidget()
        self.list_container.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 0, 0, 8)
        self.list_layout.setSpacing(0)
        self.list_layout.addStretch()
        self.scroll.setWidget(self.list_container)
        root.addWidget(self.scroll, 1)

    def refresh_theme(self) -> None:
        self.setStyleSheet(build_downloads_styles())

    def toggle(self) -> None:
        self._expanded = not self._expanded
        self.setFixedHeight(EXPANDED_HEIGHT if self._expanded else COLLAPSED_HEIGHT)
        self.scroll.setVisible(self._expanded)
        self._update_header()

    def update_downloads(self, items: list[dict]) -> None:
        if not items:
            self.hide()
            self._clear_rows()
            return

        if not self.isVisible():
            self.setFixedHeight(EXPANDED_HEIGHT if self._expanded else COLLAPSED_HEIGHT)
            self.show()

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

        self._update_header()

    def _clear_rows(self) -> None:
        for row in self._rows.values():
            row.setParent(None)
            row.deleteLater()
        self._rows.clear()

    def _update_header(self) -> None:
        active = [row for row in self._rows.values() if row.cancel_btn.isEnabled()]
        total = len(self._rows)
        arrow = "▾" if self._expanded else "▸"
        self.toggle_btn.setText(f"{arrow}  {tr('downloads.title', count=total)}")
        if active:
            values = [max(0, row.progress.value()) for row in self._rows.values()]
            average = sum(values) / max(1, len(values))
            self.summary.setText(f"{average:.0f}%")
        else:
            self.summary.setText(tr("downloads.idle"))
        self.clear_btn.setVisible(not active)
