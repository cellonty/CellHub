from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QRadialGradient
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
from ui.animations import fade_in
from ui.icons import icon, icon_size, pixmap
from ui.widgets.map_card import MapCard
from ui.widgets.workshop_tab import GRID_SPACING, grid_metrics

MAX_ANIMATED_CARDS = 8
ANIMATION_STEP = 22


def build_library_styles() -> str:
    c = COLORS
    return f"""
#libraryPage {{
    background-color: {c['bg_main']};
}}
#libraryEmptyGlyph {{
    color: {c['text_muted']};
    font-size: 44px;
}}
#libraryEmptyTitle {{
    color: {c['text_primary']};
    font-size: 18px;
    font-weight: 700;
}}
#libraryEmptyHint {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#pageFooter {{
    background-color: {c['bg_sidebar']};
    border-top: 1px solid {c['border']};
}}
"""


class LibraryTab(QWidget):
    activate_requested = Signal(str)
    delete_requested = Signal(str)
    restore_requested = Signal()
    import_requested = Signal(str)
    details_requested = Signal(str)
    check_slots_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("libraryPage")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._maps: list[dict] = []
        self._maps_dir: Path | None = None
        self._columns = 0
        self._card_width = 0
        self._build()
        self.setStyleSheet(build_library_styles())

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        glow = QColor(COLORS["accent"])
        glow.setAlpha(24)
        transparent = QColor(glow)
        transparent.setAlpha(0)
        gradient = QRadialGradient(QPointF(0, 0), max(self.width() * 0.9, 640.0))
        gradient.setColorAt(0.0, glow)
        gradient.setColorAt(1.0, transparent)
        painter.fillRect(self.rect(), gradient)
        painter.end()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setFrameShape(QScrollArea.NoFrame)

        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.grid = QGridLayout(self.container)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.grid.setContentsMargins(24, 20, 24, 20)
        self.grid.setHorizontalSpacing(GRID_SPACING)
        self.grid.setVerticalSpacing(GRID_SPACING)
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll, 1)

        empty = QWidget()
        empty_layout = QVBoxLayout(empty)
        empty_layout.setAlignment(Qt.AlignCenter)
        empty_layout.setSpacing(8)
        glyph = QLabel()
        glyph.setObjectName("libraryEmptyGlyph")
        glyph.setAlignment(Qt.AlignCenter)
        glyph.setPixmap(pixmap("empty_library", 72))
        empty_layout.addWidget(glyph)
        title = QLabel(tr("library.empty.title"))
        title.setObjectName("libraryEmptyTitle")
        title.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(title)
        hint = QLabel(tr("library.empty.hint"))
        hint.setObjectName("libraryEmptyHint")
        hint.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(hint)
        self.empty_widget = empty
        layout.addWidget(self.empty_widget, 1)

        footer = QWidget()
        footer.setObjectName("pageFooter")
        bottom = QHBoxLayout(footer)
        bottom.setContentsMargins(24, 12, 24, 12)
        bottom.setSpacing(10)

        self.import_btn = QPushButton(tr("library.import"))
        self.import_btn.setIcon(icon("folder_gray"))
        self.import_btn.setIconSize(icon_size(16))
        self.import_btn.setMinimumHeight(38)
        self.import_btn.setCursor(Qt.PointingHandCursor)
        self.import_btn.clicked.connect(self._pick_file)
        bottom.addWidget(self.import_btn)

        self.check_slots_btn = QPushButton(tr("library.check_slots"))
        self.check_slots_btn.setObjectName("secondaryBtn")
        self.check_slots_btn.setIcon(icon("check_link"))
        self.check_slots_btn.setIconSize(icon_size(15))
        self.check_slots_btn.setMinimumHeight(38)
        self.check_slots_btn.setCursor(Qt.PointingHandCursor)
        self.check_slots_btn.clicked.connect(self.check_slots_requested.emit)
        bottom.addWidget(self.check_slots_btn)

        bottom.addStretch()

        self.restore_btn = QPushButton(tr("library.restore"))
        self.restore_btn.setObjectName("secondaryBtn")
        self.restore_btn.setIcon(icon("rotate_gray"))
        self.restore_btn.setIconSize(icon_size(15))
        self.restore_btn.setMinimumHeight(38)
        self.restore_btn.setCursor(Qt.PointingHandCursor)
        self.restore_btn.clicked.connect(self._confirm_restore)
        bottom.addWidget(self.restore_btn)
        self.footer = footer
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
        if self._maps and grid_metrics(self.width()) != (self._columns, self._card_width):
            self._relayout()

    def set_maps(self, maps: list[dict], maps_dir: Path | None = None) -> None:
        self._maps = list(maps or [])
        self._maps_dir = Path(maps_dir) if maps_dir else self._maps_dir
        self._relayout()

    def _clear_grid(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()

    def _relayout(self) -> None:
        self._clear_grid()

        if not self._maps:
            self.scroll.hide()
            self.empty_widget.show()
            self.footer.show()
            return

        self.scroll.show()
        self.empty_widget.hide()
        self.footer.show()

        columns, self._card_width = grid_metrics(self.width())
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
                    (
                        tr("library.activate"),
                        "primary",
                        lambda i=item_id: self.activate_requested.emit(i),
                        "play_white",
                    ),
                    (tr("library.delete"), "ghost", lambda i=item_id: self._confirm_delete(i), "trash_gray"),
                ],
            )
            card.open_details.connect(lambda _uid, i=item_id: self.details_requested.emit(i))
            self.grid.addWidget(card, index // columns, index % columns, Qt.AlignTop)
            if index < MAX_ANIMATED_CARDS:
                fade_in(card, duration=220, delay=index * ANIMATION_STEP)

    def _confirm_delete(self, item_id: str) -> None:
        answer = QMessageBox.question(
            self,
            tr("library.delete.title"),
            tr("library.delete.question"),
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self.delete_requested.emit(item_id)
