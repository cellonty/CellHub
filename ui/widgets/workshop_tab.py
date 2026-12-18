from __future__ import annotations

import math
import re

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QRadialGradient
from PySide6.QtWidgets import (
    QButtonGroup,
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
from ui.animations import fade_in
from ui.icons import icon, icon_size, pair_icon, pixmap
from ui.widgets.map_card import MapCard

PAGE_SIZE = 24
GRID_SPACING = 20
MIN_CARD_WIDTH = 240
MAX_ANIMATED_CARDS = 8
ANIMATION_STEP = 22


def grid_metrics(width: int) -> tuple[int, int]:
    usable = max(MIN_CARD_WIDTH, width - 52)
    columns = max(1, (usable + GRID_SPACING) // 270)
    card_width = max(MIN_CARD_WIDTH, (usable - GRID_SPACING * (columns - 1)) // columns)
    return columns, card_width


def build_workshop_styles() -> str:
    c = COLORS
    return f"""
#workshopPage {{
    background-color: {c['bg_main']};
}}
#workshopCount {{
    color: {c['text_secondary']};
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#filterChip {{
    background-color: {c['bg_card']};
    color: {c['text_secondary']};
    border: 1px solid {c['border']};
    border-radius: 9px;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#filterChip:hover {{
    background-color: {c['bg_hover']};
    color: {c['text_primary']};
    border-color: {c['border_strong']};
}}
QPushButton#filterChip:checked {{
    background-color: {c['accent_soft']};
    color: {c['link']};
    border-color: {c['accent']};
    font-weight: 700;
}}
#workshopEmptyGlyph {{
    color: {c['text_muted']};
    font-size: 44px;
}}
#workshopEmptyTitle {{
    color: {c['text_primary']};
    font-size: 18px;
    font-weight: 700;
}}
#workshopEmptyHint {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#pagerRange {{
    color: {c['text_secondary']};
    font-size: 12px;
    font-weight: 600;
}}
#pagerLabel {{
    background-color: {c['accent_soft']};
    color: {c['link']};
    border-radius: 8px;
    font-size: 12px;
    font-weight: 700;
    padding: 5px 12px;
}}
QPushButton#pagerButton {{
    background-color: {c['bg_card']};
    color: {c['text_primary']};
    border: 1px solid {c['border']};
    border-radius: 8px;
    padding: 0;
    font-size: 18px;
    font-weight: 700;
}}
QPushButton#pagerButton:hover {{
    background-color: {c['bg_hover']};
    border-color: {c['accent']};
    color: {c['link']};
}}
QPushButton#pagerButton:disabled {{
    background-color: transparent;
    color: {c['text_muted']};
    border-color: {c['border']};
}}
#pageFooter {{
    background-color: {c['bg_sidebar']};
    border-top: 1px solid {c['border']};
}}
"""


class Pager(QWidget):
    page_changed = Signal(int)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._page = 0
        self._total = 1
        self._build()

    def _build(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.range_label = QLabel("")
        self.range_label.setObjectName("pagerRange")
        layout.addWidget(self.range_label)
        layout.addStretch()

        self.prev_btn = self._button("chevron_left")
        self.prev_btn.clicked.connect(lambda: self.page_changed.emit(self._page - 1))
        layout.addWidget(self.prev_btn)

        self.page_label = QLabel("")
        self.page_label.setObjectName("pagerLabel")
        self.page_label.setMinimumWidth(140)
        self.page_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.page_label)

        self.next_btn = self._button("chevron_right")
        self.next_btn.clicked.connect(lambda: self.page_changed.emit(self._page + 1))
        layout.addWidget(self.next_btn)

    def _button(self, icon_name: str) -> QPushButton:
        button = QPushButton("")
        button.setObjectName("pagerButton")
        button.setIcon(icon(icon_name))
        button.setIconSize(icon_size(16))
        button.setCursor(Qt.PointingHandCursor)
        button.setFixedSize(34, 30)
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
    favorite_toggled = Signal(str)
    source_changed = Signal(str)
    favorites_only_changed = Signal(bool)
    in_library_only_changed = Signal(bool)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("workshopPage")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._maps: list[dict] = []
        self._cards: dict[str, MapCard] = {}
        self._preview_lookup = None
        self._downloaded_names: set[str] = set()
        self._favorites: set[str] = set()
        self._columns = 0
        self._card_width = 0
        self._page = 0
        self._page_size = PAGE_SIZE
        self._build()
        self.setStyleSheet(build_workshop_styles())

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        glow = QColor(COLORS["accent"])
        glow.setAlpha(26)
        transparent = QColor(glow)
        transparent.setAlpha(0)
        gradient = QRadialGradient(QPointF(0, 0), max(self.width() * 0.9, 640.0))
        gradient.setColorAt(0.0, glow)
        gradient.setColorAt(1.0, transparent)
        painter.fillRect(self.rect(), gradient)
        painter.end()

    def set_preview_lookup(self, lookup) -> None:
        self._preview_lookup = lookup

    def _filter_chip(
        self, text: str, off_icon: str | None = None, on_icon: str | None = None
    ) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName("filterChip")
        button.setCheckable(True)
        button.setCursor(Qt.PointingHandCursor)
        button.setMinimumHeight(30)
        if off_icon and on_icon:
            button.setIcon(pair_icon(off_icon, on_icon))
            button.setIconSize(icon_size(14))
        return button

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(24, 14, 24, 6)
        self.count_label = QLabel("")
        self.count_label.setObjectName("workshopCount")
        header_layout.addWidget(self.count_label)
        header_layout.addStretch()
        layout.addWidget(header)

        filters = QWidget()
        filter_layout = QHBoxLayout(filters)
        filter_layout.setContentsMargins(24, 2, 24, 10)
        filter_layout.setSpacing(8)

        self._source_group = QButtonGroup(self)
        self._source_group.setExclusive(True)
        self.source_buttons: dict[str, QPushButton] = {}
        for source, key in (
            ("all", "filter.all"),
            ("bakkesplugins", "filter.modify"),
            ("lethamyr", "filter.lethamyr"),
        ):
            button = self._filter_chip(tr(key))
            button.clicked.connect(lambda _checked=False, value=source: self.source_changed.emit(value))
            self._source_group.addButton(button)
            self.source_buttons[source] = button
            filter_layout.addWidget(button)
        self.source_buttons["all"].setChecked(True)

        self.favorites_btn = self._filter_chip(
            tr("filter.favorites"), "heart_gray", "heart_red_filled"
        )
        self.favorites_btn.toggled.connect(self.favorites_only_changed.emit)
        filter_layout.addWidget(self.favorites_btn)

        self.in_library_btn = self._filter_chip(
            tr("filter.library"), "check_gray", "check_link"
        )
        self.in_library_btn.toggled.connect(self.in_library_only_changed.emit)
        filter_layout.addWidget(self.in_library_btn)

        filter_layout.addStretch()
        layout.addWidget(filters)

        self.loading_bar = QProgressBar()
        self.loading_bar.setRange(0, 0)
        self.loading_bar.setTextVisible(False)
        self.loading_bar.setFixedHeight(2)
        self.loading_bar.hide()
        layout.addWidget(self.loading_bar)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setFrameShape(QScrollArea.NoFrame)

        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.grid = QGridLayout(self.container)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.grid.setContentsMargins(24, 8, 24, 20)
        self.grid.setHorizontalSpacing(GRID_SPACING)
        self.grid.setVerticalSpacing(GRID_SPACING)
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll, 1)

        self.empty_widget = QWidget()
        empty_layout = QVBoxLayout(self.empty_widget)
        empty_layout.setAlignment(Qt.AlignCenter)
        empty_layout.setSpacing(8)
        glyph = QLabel()
        glyph.setObjectName("workshopEmptyGlyph")
        glyph.setAlignment(Qt.AlignCenter)
        glyph.setPixmap(pixmap("empty_workshop", 72))
        empty_layout.addWidget(glyph)
        title = QLabel(tr("workshop.empty.title"))
        title.setObjectName("workshopEmptyTitle")
        title.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(title)
        self.empty_hint = QLabel(tr("workshop.empty.hint"))
        self.empty_hint.setObjectName("workshopEmptyHint")
        self.empty_hint.setAlignment(Qt.AlignCenter)
        self.empty_hint.setWordWrap(True)
        empty_layout.addWidget(self.empty_hint)
        self.empty_widget.hide()
        layout.addWidget(self.empty_widget, 1)

        footer = QWidget()
        footer.setObjectName("pageFooter")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(24, 10, 24, 10)
        self.pager = Pager()
        self.pager.page_changed.connect(self.go_to_page)
        footer_layout.addWidget(self.pager)
        footer.hide()
        self.footer = footer
        layout.addWidget(footer)

    def _filters_active(self) -> bool:
        return bool(
            self.favorites_btn.isChecked()
            or self.in_library_btn.isChecked()
            or not self.source_buttons["all"].isChecked()
        )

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
        if self._maps and grid_metrics(self.width()) != (self._columns, self._card_width):
            self._render_page()

    def set_maps(self, maps: list[dict]) -> None:
        self._maps = list(maps or [])
        self._page = 0
        self.set_loading(False)
        self._render_page()

    def go_to_page(self, page: int) -> None:
        total_pages = self.total_pages()
        if page < 0 or page >= total_pages or page == self._page:
            return
        self._page = page
        self._render_page()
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

    def set_favorites(self, favorites: set[str]) -> None:
        self._favorites = set(favorites or ())
        for uid, card in self._cards.items():
            card.set_favorite(uid in self._favorites)

    def _apply_downloaded_marks(self) -> None:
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

    def _render_page(self) -> None:
        self._clear()

        if not self._maps:
            self.scroll.hide()
            self.footer.hide()
            self.empty_widget.show()
            self.count_label.setText("")
            self.empty_hint.setText(
                tr("workshop.empty.hint_filters")
                if self._filters_active()
                else tr("workshop.empty.hint")
            )
            return

        self.scroll.show()
        self.empty_widget.hide()
        self._update_count()
        self.footer.show()

        total_pages = self.total_pages()
        self._page = max(0, min(self._page, total_pages - 1))
        start = self._page * self._page_size
        page_items = self._maps[start : start + self._page_size]

        self._columns, self._card_width = grid_metrics(self.width())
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
                        "download_white",
                    )
                ],
                favorite=uid in self._favorites,
            )
            card.open_details.connect(self.details_requested.emit)
            card.favorite_toggled.connect(self.favorite_toggled.emit)
            self._cards[uid] = card
            self.grid.addWidget(card, index // self._columns, index % self._columns, Qt.AlignTop)
            if index < MAX_ANIMATED_CARDS:
                fade_in(card, duration=220, delay=index * ANIMATION_STEP)

        self._apply_downloaded_marks()

        self.pager.set_state(
            self._page,
            total_pages,
            start + 1,
            min(start + self._page_size, len(self._maps)),
            len(self._maps),
        )
