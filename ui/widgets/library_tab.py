from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QGridLayout,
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
from ui.widgets.map_card import MapCard

MAX_STAGGERED_CARDS = 24
STAGGER_STEP = 22


class LibraryTab(QWidget):
    activate_requested = Signal(str)
    delete_requested = Signal(str)
    restore_requested = Signal()
    import_requested = Signal(str)
    details_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._maps: list[dict] = []
        self._maps_dir: Path | None = None
        self._columns = 0
        self._card_width = 0
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.scroll.setStyleSheet(f"background-color: {COLORS['bg_main']}; border: none;")

        self.container = QWidget()
        self.container.setStyleSheet(f"background-color: {COLORS['bg_main']};")
        self.grid = QGridLayout(self.container)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.grid.setContentsMargins(20, 20, 20, 20)
        self.grid.setHorizontalSpacing(18)
        self.grid.setVerticalSpacing(18)
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll, 1)

        empty = QWidget()
        empty_layout = QVBoxLayout(empty)
        empty_layout.setAlignment(Qt.AlignCenter)
        title = QLabel(tr("library.empty.title"))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet(f"color: {COLORS['text_primary']}; font-size: 16px; font-weight: 600;")
        hint = QLabel(tr("library.empty.hint"))
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 12px;")
        empty_layout.addWidget(title)
        empty_layout.addWidget(hint)
        self.empty_widget = empty
        layout.addWidget(self.empty_widget, 1)

        bottom = QHBoxLayout()
        bottom.setContentsMargins(20, 12, 20, 12)
        bottom.setSpacing(10)

        self.import_btn = QPushButton(tr("library.import"))
        self.import_btn.setMinimumHeight(36)
        self.import_btn.setCursor(Qt.PointingHandCursor)
        self.import_btn.setStyleSheet(
            f"QPushButton {{ background-color: {COLORS['accent']}; color: #FFFFFF; border: none;"
            " border-radius: 6px; padding: 8px 16px; font-size: 12px; font-weight: 600; }"
            f"QPushButton:hover {{ background-color: {COLORS['accent_hover']}; }}"
        )
        self.import_btn.clicked.connect(self._pick_file)
        bottom.addWidget(self.import_btn)

        bottom.addStretch()

        self.restore_btn = QPushButton(tr("library.restore"))
        self.restore_btn.setMinimumHeight(36)
        self.restore_btn.setCursor(Qt.PointingHandCursor)
        self.restore_btn.setStyleSheet(
            f"QPushButton {{ background-color: {COLORS['bg_card']}; color: {COLORS['text_primary']};"
            " border: 1px solid #3A3A42; border-radius: 6px; padding: 8px 16px;"
            " font-size: 12px; font-weight: 600; }"
            f"QPushButton:hover {{ background-color: {COLORS['bg_hover']}; border-color: {COLORS['warning']}; }}"
        )
        self.restore_btn.clicked.connect(self._confirm_restore)
        bottom.addWidget(self.restore_btn)
        footer = QWidget()
        footer.setObjectName("pageFooter")
        footer.setLayout(bottom)
        layout.addWidget(footer)

    def _pick_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, tr("library.import.title"), str(Path.home()), tr("library.import.filter")
        )
        if path:
            self.import_requested.emit(path)

    def _confirm_restore(self) -> None:
        answer = QMessageBox.question(
            self,
            tr("library.restore.title"),
            tr("library.restore.question"),
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self.restore_requested.emit()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._maps and self._grid_metrics() != (self._columns, self._card_width):
            self._relayout(animate=False)

    def _grid_metrics(self) -> tuple[int, int]:
        usable = max(240, self.width() - 52)
        columns = max(1, (usable + 18) // 278)
        return columns, (usable - 18 * (columns - 1)) // columns

    def set_maps(self, maps: list[dict], maps_dir: Path | None = None) -> None:
        self._maps = list(maps or [])
        self._maps_dir = Path(maps_dir) if maps_dir else self._maps_dir
        self._relayout(animate=True)

    def _clear_grid(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()

    def _relayout(self, animate: bool = False) -> None:
        self._clear_grid()

        if not self._maps:
            self.scroll.hide()
            self.empty_widget.show()
            return

        self.scroll.show()
        self.empty_widget.hide()

        columns, self._card_width = self._grid_metrics()
        self._columns = columns

        for index, map_data in enumerate(self._maps):
            item_id = str(map_data.get("id") or "")
            preview = None
            if self._maps_dir is not None:
                candidate = self._maps_dir / item_id / "preview.jpg"
                preview = candidate if candidate.exists() else None
            card = MapCard(
                map_data,
                preview_path=preview,
                card_width=self._card_width,
                buttons=[
                    (tr("library.activate"), "primary", lambda i=item_id: self.activate_requested.emit(i)),
                    (tr("library.delete"), "ghost", lambda i=item_id: self._confirm_delete(i)),
                ],
            )
            card.open_details.connect(lambda _uid, i=item_id: self.details_requested.emit(i))
            self.grid.addWidget(card, index // columns, index % columns, Qt.AlignTop)


    def _confirm_delete(self, item_id: str) -> None:
        answer = QMessageBox.question(
            self,
            tr("library.delete.title"),
            tr("library.delete.question"),
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self.delete_requested.emit(item_id)
