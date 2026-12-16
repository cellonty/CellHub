from __future__ import annotations

import math

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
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
from ui.widgets.map_card import MapCard

PAGE_SIZE = 24
MAX_ANIMATED_CARDS = 16
STAGGER_STEP = 18


class Pager(QWidget):
    page_changed = Signal(int)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._page = 0
        self._total = 1
        self._build()

    def _build(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(22, 8, 22, 10)
        layout.setSpacing(10)

        self.range_label = QLabel("")
        self.range_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 11px; font-weight: 600;"
        )
        layout.addWidget(self.range_label)
        layout.addStretch()

        self.prev_btn = self._button("‹")
        self.prev_btn.clicked.connect(lambda: self.page_changed.emit(self._page - 1))
        layout.addWidget(self.prev_btn)

        self.page_label = QLabel("")
        self.page_label.setMinimumWidth(150)
        self.page_label.setAlignment(Qt.AlignCenter)
        self.page_label.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 12px; font-weight: 600;"
        )
        layout.addWidget(self.page_label)

        self.next_btn = self._button("›")
        self.next_btn.clicked.connect(lambda: self.page_changed.emit(self._page + 1))
        layout.addWidget(self.next_btn)

    def _button(self, text: str) -> QPushButton:
        button = QPushButton(text)
        button.setCursor(Qt.PointingHandCursor)
        button.setFixedSize(34, 28)
        button.setStyleSheet(
            f"QPushButton {{ background-color: {COLORS['bg_card']}; color: {COLORS['text_primary']};"
            " border: none; padding: 0; border-radius: 6px; font-size: 20px; font-weight: 700; }"
            f"QPushButton:hover {{ background-color: {COLORS['bg_hover']}; color: {COLORS['accent_hover']}; }}"
            f"QPushButton:disabled {{ color: {COLORS['text_secondary']};"
            f" background-color: {COLORS['bg_main']}; }}"
        )
        return button

    def set_state(self, page: int, total_pages: int, start: int, end: int, total_items: int) -> None:
        self._page = page
        self._total = total_pages
        self.page_label.setText(tr("pager.page", page=page + 1, total=total_pages))
        self.range_label.setText(tr("pager.range", start=start, end=end, total=total_items))
        self.prev_btn.setEnabled(page > 0)
        self.next_btn.setEnabled(page < total_pages - 1)


class WorkshopTab(QWidget):
    download_requested = Signal(str, str)
    details_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._maps: list[dict] = []
        self._cards: dict[str, MapCard] = {}
        self._preview_lookup = None
        self._downloaded_names: set[str] = set()
        self._columns = 0
        self._card_width = 0
        self._page = 0
        self._page_size = PAGE_SIZE
        self._build()

    def set_preview_lookup(self, lookup) -> None:
        self._preview_lookup = lookup

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QWidget()
        header.setFixedHeight(32)
        header.setStyleSheet(f"background-color: {COLORS['bg_main']};")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(22, 6, 22, 0)
        self.count_label = QLabel("")
        self.count_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 11px; font-weight: 600;"
        )
        header_layout.addWidget(self.count_label)
        header_layout.addStretch()
        layout.addWidget(header)

        self.loading_bar = QProgressBar()
        self.loading_bar.setRange(0, 0)
        self.loading_bar.setTextVisible(False)
        self.loading_bar.setFixedHeight(2)
        self.loading_bar.hide()
        self.loading_bar.setStyleSheet(
            f"QProgressBar {{ background-color: {COLORS['bg_main']}; border: none; }}"
            f"QProgressBar::chunk {{ background-color: {COLORS['accent']}; }}"
        )
        layout.addWidget(self.loading_bar)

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
        self.grid.setContentsMargins(20, 12, 20, 12)
        self.grid.setHorizontalSpacing(18)
        self.grid.setVerticalSpacing(18)
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll)

        self.empty_label = QLabel(tr("workshop.empty"))
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 14px; padding: 40px;"
        )
        self.empty_label.hide()
        layout.addWidget(self.empty_label)

        self.pager = Pager()
        self.pager.page_changed.connect(self.go_to_page)
        self.pager.hide()
        layout.addWidget(self.pager)

    def set_loading(self, loading: bool) -> None:
        self.loading_bar.setVisible(loading)
        if loading:
            self.count_label.setText(tr("workshop.loading"))
        elif self._maps:
            self._update_count()

    def _update_count(self) -> None:
        self.count_label.setText(tr("workshop.count", count=len(self._maps)))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._maps and self._grid_metrics() != (self._columns, self._card_width):
            self._render_page(animate=False)

    def _grid_metrics(self) -> tuple[int, int]:
        usable = max(240, self.width() - 52)
        columns = max(1, (usable + 18) // 278)
        return columns, (usable - 18 * (columns - 1)) // columns

    def set_maps(self, maps: list[dict]) -> None:
        self._maps = list(maps or [])
        self._page = 0
        self.set_loading(False)
        self._render_page(animate=True)

    def go_to_page(self, page: int) -> None:
        total_pages = self.total_pages()
        if page < 0 or page >= total_pages or page == self._page:
            return
        self._page = page
        self._render_page(animate=False)
        self.scroll.verticalScrollBar().setValue(0)

    def total_pages(self) -> int:
        return max(1, math.ceil(len(self._maps) / self._page_size))

    def refresh_previews(self) -> None:
        if self._preview_lookup is None:
            return
        by_uid = {str(item.get("uid")): item for item in self._maps}
        for uid, card in self._cards.items():
            map_data = by_uid.get(uid)
            if map_data is None:
                continue
            card.set_preview(self._preview_lookup(map_data))

    def get_map(self, uid: str) -> dict | None:
        for map_data in self._maps:
            if str(map_data.get("uid")) == str(uid):
                return map_data
        return None

    def set_downloaded_names(self, normalized_names: set[str]) -> None:
        self._downloaded_names = set(normalized_names or ())
        self._apply_downloaded_marks()

    def _apply_downloaded_marks(self) -> None:
        import re

        for map_data in self._maps:
            uid = str(map_data.get("uid") or "")
            card = self._cards.get(uid)
            if card is None:
                continue
            key = re.sub(r"[^\w]+", "", str(map_data.get("name") or "").lower())
            card.mark_as_downloaded(bool(key) and key in self._downloaded_names)

    def update_download_state(self, uid: str, progress: float, status: str) -> None:
        card = self._cards.get(str(uid))
        if card is not None:
            card.set_download_state(progress, status)

    def _clear(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self._cards = {}

    def _render_page(self, animate: bool = True) -> None:
        self._clear()

        if not self._maps:
            self.scroll.hide()
            self.pager.hide()
            self.empty_label.show()
            self.count_label.setText("")
            return

        self.scroll.show()
        self.empty_label.hide()
        self._update_count()
        self.pager.show()

        total_pages = self.total_pages()
        self._page = max(0, min(self._page, total_pages - 1))
        start = self._page * self._page_size
        page_items = self._maps[start : start + self._page_size]

        self._columns, self._card_width = self._grid_metrics()
        for index, map_data in enumerate(page_items):
            uid = str(map_data.get("uid") or "")
            name = str(map_data.get("name") or "")
            preview = None
            if self._preview_lookup is not None:
                preview = self._preview_lookup(map_data)
            card = MapCard(
                map_data,
                preview_path=preview,
                card_width=self._card_width,
                buttons=[
                    (
                        tr("card.download"),
                        "primary",
                        lambda u=uid, n=name: self.download_requested.emit(u, n),
                    )
                ],
            )
            card.open_details.connect(self.details_requested.emit)
            self._cards[uid] = card
            self.grid.addWidget(card, index // self._columns, index % self._columns, Qt.AlignTop)


        self._apply_downloaded_marks()

        self.pager.set_state(
            self._page,
            total_pages,
            start + 1,
            min(start + self._page_size, len(self._maps)),
            len(self._maps),
        )
