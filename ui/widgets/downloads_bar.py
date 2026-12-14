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

COLLAPSED_HEIGHT = 46
EXPANDED_HEIGHT = 236


def format_bytes(value: int) -> str:
    size = float(value or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} GB"


class DownloadRow(QWidget):
    cancel_requested = Signal(str)

    def __init__(self, item: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.item_id = str(item.get("id") or "")
        self._build(item)

    def _build(self, item: dict) -> None:
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(
            f"QWidget {{ background-color: transparent; border-radius: 8px; }}"
            f"QWidget:hover {{ background-color: {COLORS['bg_hover']}; }}"
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 6, 20, 6)
        layout.setSpacing(14)

        name = QLabel(str(item.get("name") or ""))
        name.setFixedWidth(280)
        name.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 12px; font-weight: 600; background: transparent;"
        )
        name.setWordWrap(False)
        layout.addWidget(name)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(5)
        self.progress.setStyleSheet(
            f"QProgressBar {{ background-color: {COLORS['bg_hover']}; border: none; border-radius: 2px; }}"
            f"QProgressBar::chunk {{ background-color: {COLORS['accent']}; border-radius: 2px; }}"
        )
        layout.addWidget(self.progress, 1)

        self.status = QLabel("")
        self.status.setFixedWidth(190)
        self.status.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.status.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 11px; background: transparent;"
        )
        layout.addWidget(self.status)

        self.cancel_btn = QPushButton(tr("downloads.cancel"))
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.setFixedSize(86, 26)
        self.cancel_btn.setStyleSheet(
            f"QPushButton {{ background-color: {COLORS['bg_hover']}; color: {COLORS['text_primary']};"
            " border: none; border-radius: 4px; font-size: 11px; font-weight: 600; }"
            f"QPushButton:hover {{ background-color: rgba(255, 82, 82, 0.22); color: {COLORS['error']}; }}"
            f"QPushButton:disabled {{ color: {COLORS['text_secondary']}; }}"
        )
        self.cancel_btn.clicked.connect(lambda: self.cancel_requested.emit(self.item_id))
        layout.addWidget(self.cancel_btn)

        self.apply(item)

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
            self.status.setText("   ".join(parts))
            self.status.setStyleSheet(
                f"color: {COLORS['accent_hover']}; font-size: 11px; font-weight: 600; background: transparent;"
            )
        elif status == "extracting":
            self.status.setText(tr("downloads.extracting"))
            self.status.setStyleSheet(
                f"color: {COLORS['accent_hover']}; font-size: 11px; font-weight: 600; background: transparent;"
            )
        elif status == "completed":
            self.status.setText(tr("downloads.completed"))
            self.status.setStyleSheet(
                f"color: {COLORS['success']}; font-size: 11px; font-weight: 600; background: transparent;"
            )
        elif status == "cancelled":
            self.status.setText(tr("downloads.cancelled"))
            self.status.setStyleSheet(
                f"color: {COLORS['text_secondary']}; font-size: 11px; background: transparent;"
            )
        elif status == "error":
            self.status.setText(tr("downloads.failed"))
            self.status.setStyleSheet(
                f"color: {COLORS['error']}; font-size: 11px; font-weight: 600; background: transparent;"
            )
        elif status == "preparing":
            self.status.setText(tr("downloads.preparing"))
            self.status.setStyleSheet(
                f"color: {COLORS['text_secondary']}; font-size: 11px; background: transparent;"
            )
        else:
            self.status.setText(tr("downloads.queued"))
            self.status.setStyleSheet(
                f"color: {COLORS['text_secondary']}; font-size: 11px; background: transparent;"
            )

        self.cancel_btn.setEnabled(
            status in ("queued", "preparing", "downloading", "extracting")
        )
        if status in ("completed", "cancelled", "error"):
            self.cancel_btn.setText(tr("downloads.remove"))
        else:
            self.cancel_btn.setText(tr("downloads.cancel"))


class DownloadsBar(QWidget):
    cancel_requested = Signal(str)
    clear_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("downloadsBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(
            f"#downloadsBar {{ background-color: {COLORS['bg_sidebar']};"
            f" border-top: 1px solid {COLORS['bg_card']}; }}"
        )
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
        header_layout.setContentsMargins(20, 0, 20, 0)
        header_layout.setSpacing(12)

        self.toggle_btn = QPushButton("")
        self.toggle_btn.setCursor(Qt.PointingHandCursor)
        self.toggle_btn.setFixedHeight(28)
        self.toggle_btn.setStyleSheet(
            "QPushButton { background: transparent; border: none; font-size: 12px;"
            f" font-weight: 700; color: {COLORS['text_primary']}; text-align: left; }}"
        )
        self.toggle_btn.clicked.connect(self.toggle)
        header_layout.addWidget(self.toggle_btn)

        self.summary = QLabel("")
        self.summary.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 11px; background: transparent;"
        )
        header_layout.addWidget(self.summary)
        header_layout.addStretch()

        self.clear_btn = QPushButton(tr("downloads.clear"))
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.setFixedHeight(26)
        self.clear_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; color: {COLORS['text_secondary']};"
            " font-size: 11px; font-weight: 600; }"
            f"QPushButton:hover {{ color: {COLORS['accent_hover']}; }}"
        )
        self.clear_btn.clicked.connect(self.clear_requested.emit)
        header_layout.addWidget(self.clear_btn)
        root.addWidget(header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.scroll.setStyleSheet("background: transparent; border: none;")
        self.list_container = QWidget()
        self.list_container.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 0, 0, 8)
        self.list_layout.setSpacing(0)
        self.list_layout.addStretch()
        self.scroll.setWidget(self.list_container)
        root.addWidget(self.scroll, 1)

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
