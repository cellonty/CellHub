from __future__ import annotations

import html as html_module
from pathlib import Path
from urllib.parse import urlsplit

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from config import COLORS
from i18n import tr
from ui.icons import icon, icon_size, image_tag
from ui.styles import build_styles
from ui.widgets.map_card import format_count, rounded_pixmap

DETAILS_WIDTH = 860
THUMB_WIDTH = 128
THUMB_HEIGHT = 72


def _is_safe_url(url: str, hosts: tuple[str, ...]) -> bool:
    if not url or any(ch in url for ch in ("'", '"', "<", ">", " ", "\t", "\n", "\r")):
        return False
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").lower()
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and parsed.username is None
        and parsed.password is None
        and any(host == allowed or host.endswith("." + allowed) for allowed in hosts)
    )


def build_details_styles() -> str:
    c = COLORS
    return f"""
#detailsBody {{
    background-color: {c['bg_main']};
}}
#detailsTitle {{
    color: {c['text_primary']};
    font-size: 24px;
    font-weight: 800;
}}
#detailsAuthor {{
    color: {c['text_secondary']};
    font-size: 13px;
}}
#detailsMeta {{
    color: {c['text_muted']};
    font-size: 12px;
}}
#detailsStats {{
    background-color: {c['chip_bg']};
    border-radius: 9px;
    color: {c['text_secondary']};
    font-size: 12px;
    font-weight: 600;
    padding: 7px 12px;
}}
#detailsSection {{
    color: {c['text_muted']};
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 1.3px;
}}
#detailsDescription {{
    color: {c['text_secondary']};
    font-size: 13px;
}}
#detailsDivider {{
    background-color: {c['border']};
    max-height: 1px;
    min-height: 1px;
}}
#detailsHeroPlaceholder {{
    background-color: {c['card_image_bg']};
    color: {c['text_secondary']};
    font-size: 13px;
}}
QPushButton#detailsSecondary {{
    background-color: {c['bg_card']};
    color: {c['text_primary']};
    border: 1px solid {c['border_strong']};
    border-radius: 10px;
    padding: 10px 20px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#detailsSecondary:hover {{
    background-color: {c['bg_hover']};
    border-color: {c['accent']};
}}
QPushButton#detailsPrimary {{
    background-color: {c['accent']};
    color: {c['on_accent']};
    border: none;
    border-radius: 10px;
    padding: 10px 22px;
    font-size: 13px;
    font-weight: 700;
}}
QPushButton#detailsPrimary:hover {{ background-color: {c['accent_hover']}; }}
QPushButton#detailsPrimary:disabled {{
    background-color: {c['bg_hover']};
    color: {c['text_muted']};
}}
QPushButton#detailsFavorite {{
    background-color: transparent;
    color: {c['text_secondary']};
    border: 1px solid {c['border_strong']};
    border-radius: 10px;
    padding: 10px 16px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#detailsFavorite:hover {{
    border-color: {c['error']};
    color: {c['error']};
}}
QPushButton#detailsFavorite:checked {{
    background-color: {c['error_soft']};
    border-color: {c['error']};
    color: {c['error']};
}}
#pageFooter {{
    background-color: {c['bg_sidebar']};
    border-top: 1px solid {c['border']};
}}
QPushButton#detailsClose {{
    background-color: rgba(10, 12, 18, 0.65);
    color: #FFFFFF;
    border: 1px solid rgba(255, 255, 255, 0.25);
    border-radius: 16px;
    padding: 0;
    font-size: 15px;
    font-weight: 700;
}}
QPushButton#detailsClose:hover {{
    background-color: {c['error']};
    border-color: {c['error']};
}}
"""


class MapDetailsDialog(QDialog):
    download_requested = Signal(str, str)
    favorite_toggled = Signal(str)

    def __init__(self, map_data: dict, preview_path: Path | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.map_data = map_data
        self.item_id = str(map_data.get("id") or "")
        self.uid = str(map_data.get("uid") or self.item_id)
        self._gallery: list[Path] = []
        self._current_preview_path = Path(preview_path) if preview_path is not None else None
        self._thumb_labels: list[QLabel] = []
        self._index = 0

        self.setWindowTitle(str(self.map_data.get("name") or ""))
        screen = parent.screen() if parent is not None else self.screen()
        area = screen.availableGeometry()
        self._width = max(720, parent.width() if parent is not None else area.width() - 48)
        self._cover_height = self._compute_cover_height(self._width)
        self.setMinimumWidth(720)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setStyleSheet(build_styles() + build_details_styles())
        self._build(preview_path)
        self.resize(self._width, min(720, area.height() - 64))

    def _compute_cover_height(self, width: int) -> int:
        parent = self.parentWidget()
        window = parent.window() if parent is not None else None
        window_height = window.height() if window is not None else self.screen().availableGeometry().height()
        return max(230, min(430, width * 9 // 16, int(window_height * 0.40)))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        width = max(720, self.width())
        height = self._compute_cover_height(width)
        if height == self._cover_height and width == self._width:
            return
        self._width = width
        self._cover_height = height
        self.big_preview.setFixedSize(width, height)
        self.close_btn.move(width - 44, 12)
        if self._gallery and 0 <= self._index < len(self._gallery):
            self._show_cover(self._gallery[self._index])
        else:
            self._show_cover(self._current_preview_path)

    def _build(self, preview_path: Path | None) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.big_preview = QLabel()
        self.big_preview.setFixedSize(self._width, self._cover_height)
        self.big_preview.setAlignment(Qt.AlignCenter)
        self._show_cover(preview_path)

        self.close_btn = QPushButton("\u2715", self.big_preview)
        self.close_btn.setObjectName("detailsClose")
        self.close_btn.setFixedSize(32, 32)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.move(self._width - 44, 12)
        self.close_btn.clicked.connect(self.close)
        root.addWidget(self.big_preview)

        self.thumbs_widget = QWidget()
        self.thumbs_row = QHBoxLayout(self.thumbs_widget)
        self.thumbs_row.setContentsMargins(24, 10, 24, 0)
        self.thumbs_row.setSpacing(6)
        root.addWidget(self.thumbs_widget)
        self.thumbs_widget.hide()

        info = QWidget()
        info.setObjectName("detailsBody")
        layout = QVBoxLayout(info)
        layout.setContentsMargins(26, 18, 26, 14)
        layout.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(14)
        self.title_label = QLabel(str(self.map_data.get("name") or ""))
        self.title_label.setObjectName("detailsTitle")
        self.title_label.setWordWrap(True)
        head.addWidget(self.title_label, 1)

        self.stars_label = QLabel("")
        self.stars_label.setStyleSheet("font-size: 16px; background: transparent;")
        head.addWidget(self.stars_label, 0, Qt.AlignTop)
        layout.addLayout(head)

        self.author_label = QLabel("")
        self.author_label.setObjectName("detailsAuthor")
        self.author_label.setTextFormat(Qt.RichText)
        self.author_label.setOpenExternalLinks(True)
        layout.addWidget(self.author_label)

        self.meta_label = QLabel("")
        self.meta_label.setObjectName("detailsMeta")
        self.meta_label.setWordWrap(True)
        layout.addWidget(self.meta_label)

        self.stats_label = QLabel("")
        self.stats_label.setObjectName("detailsStats")
        layout.addWidget(self.stats_label, 0, Qt.AlignLeft)

        divider = QFrame()
        divider.setObjectName("detailsDivider")
        divider.setFixedHeight(1)
        layout.addWidget(divider)

        self.description_title = QLabel(tr("details.description"))
        self.description_title.setObjectName("detailsSection")
        layout.addWidget(self.description_title)

        self.description_label = QLabel(tr("details.loading"))
        self.description_label.setObjectName("detailsDescription")
        self.description_label.setTextFormat(Qt.RichText)
        self.description_label.setOpenExternalLinks(True)
        self.description_label.setWordWrap(True)
        self.description_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.description_label.setContentsMargins(0, 0, 8, 0)

        self.description_scroll = QScrollArea()
        self.description_scroll.setWidgetResizable(True)
        self.description_scroll.setWidget(self.description_label)
        self.description_scroll.setMinimumHeight(72)
        layout.addWidget(self.description_scroll, 1)

        footer = QWidget()
        footer.setObjectName("pageFooter")
        buttons = QHBoxLayout(footer)
        buttons.setContentsMargins(26, 12, 26, 12)
        buttons.setSpacing(10)

        self.favorite_btn = QPushButton(tr("favorite.button"))
        self.favorite_btn.setObjectName("detailsFavorite")
        self.favorite_btn.setCheckable(True)
        self.favorite_btn.setIcon(icon("heart_red"))
        self.favorite_btn.setIconSize(icon_size(15))
        self.favorite_btn.setMinimumHeight(42)
        self.favorite_btn.setCursor(Qt.PointingHandCursor)
        self.favorite_btn.clicked.connect(self._on_favorite_clicked)
        buttons.addWidget(self.favorite_btn)

        self.download_btn = QPushButton(tr("card.download"))
        self.download_btn.setObjectName("detailsPrimary")
        self.download_btn.setIcon(icon("download_white"))
        self.download_btn.setIconSize(icon_size(16))
        self.download_btn.setMinimumHeight(42)
        self.download_btn.setMinimumWidth(180)
        self.download_btn.setCursor(Qt.PointingHandCursor)
        self.download_btn.clicked.connect(
            lambda: self.download_requested.emit(
                self.uid, str(self.map_data.get("name") or self.item_id)
            )
        )
        buttons.addWidget(self.download_btn)

        page_url = str(self.map_data.get("url") or "")
        if not _is_safe_url(page_url, ("modifyapp.com", "lethamyr.com")):
            page_url = ""
        self.open_btn = QPushButton(tr("details.open_page"))
        self.open_btn.setObjectName("detailsSecondary")
        self.open_btn.setIcon(icon("external_link_gray"))
        self.open_btn.setIconSize(icon_size(15))
        self.open_btn.setMinimumHeight(42)
        self.open_btn.setCursor(Qt.PointingHandCursor)
        self.open_btn.setEnabled(bool(page_url))
        self.open_btn.clicked.connect(
            lambda _checked=False, url=page_url: QDesktopServices.openUrl(QUrl(url)) if url else None
        )
        buttons.addWidget(self.open_btn)
        buttons.addStretch()

        root.addWidget(info, 1)
        root.addWidget(footer)

    def _show_cover(self, path: Path | None) -> None:
        if path is not None and Path(path).exists():
            pixmap = QPixmap(str(path))
            if not pixmap.isNull():
                self.big_preview.setPixmap(
                    rounded_pixmap(pixmap, self._width, self._cover_height, 0)
                )
                return
        self._preview_placeholder()

    def _preview_placeholder(self) -> None:
        self.big_preview.setObjectName("detailsHeroPlaceholder")
        self.big_preview.setStyleSheet(
            f"background-color: {COLORS['card_image_bg']}; color: {COLORS['text_secondary']}; font-size: 13px;"
        )
        self.big_preview.setText(tr("details.no_cover"))

    def populate(self, details: dict) -> None:
        name = details.get("name") or self.map_data.get("name")
        if name:
            self.title_label.setText(str(name))
            self.setWindowTitle(str(name))

        c = COLORS
        rating_value = float(details.get("rating") or 0)
        filled_count = int(rating_value)
        filled = image_tag("star_gold", 14) * filled_count
        empty = image_tag("star_outline", 14) * max(0, 5 - filled_count)
        count = int(details.get("ratings_count") or 0)

        self.stars_label.setTextFormat(Qt.RichText)
        if rating_value <= 0 and not count:
            self.stars_label.setText(
                f"<span style='color:{c['text_secondary']};font-size:12px'>"
                f"{tr('details.no_ratings')}</span>"
            )
        else:
            count_text = ""
            if count:
                label = tr("details.ratings", count=f"{count:,}").replace(",", " ")
                count_text = (
                    f" &nbsp;<span style='color:{c['text_secondary']};font-size:12px'>"
                    f"{label}</span>"
                )
            self.stars_label.setText(
                f"{filled}{empty}"
                f"<span style='color:{c['text_primary']};font-size:13px'>"
                f"&nbsp;{rating_value:.1f}</span>{count_text}"
            )

        author = html_module.escape(str(details.get("author") or self.map_data.get("author") or "Unknown"))
        author_url = str(details.get("author_url") or "")
        if author_url and _is_safe_url(author_url, ("modifyapp.com",)):
            safe_author_url = html_module.escape(author_url, quote=True)
            self.author_label.setText(
                f"<span style='color:{c['text_secondary']}'>{tr('details.author')}</span> "
                f"<a href='{safe_author_url}' style='color:{c['link']};text-decoration:none'>{author}</a>"
            )
        else:
            self.author_label.setText(f"{tr('details.author')} {author}")

        meta_parts: list[str] = []
        if details.get("file_size"):
            meta_parts.append(tr("details.size", value=details["file_size"]))
        if details.get("posted"):
            meta_parts.append(tr("details.posted", value=details["posted"]))
        if details.get("updated"):
            meta_parts.append(tr("details.updated", value=details["updated"]))
        tags = details.get("tags") or []
        if tags:
            meta_parts.append(tr("details.tags", value=", ".join(tags)))
        self.meta_label.setText("   •   ".join(meta_parts))
        self.meta_label.setVisible(bool(meta_parts))

        stats_parts: list[str] = []
        if details.get("subscribers"):
            stats_parts.append(tr("details.subscribers", value=format_count(int(details["subscribers"]))))
        if details.get("favorites"):
            stats_parts.append(tr("details.favorites", value=format_count(int(details["favorites"]))))
        visitors = int(details.get("visitors") or details.get("views") or 0)
        if visitors:
            stats_parts.append(tr("details.views", value=format_count(visitors)))
        self.stats_label.setText("   •   ".join(stats_parts))
        self.stats_label.setVisible(bool(stats_parts))

        description_html = (details.get("description_html") or "").strip()
        if description_html:
            self.description_label.setText(
                f"<div style='color:{c['text_secondary']};font-size:13px;line-height:1.5'>"
                f"{description_html}</div>"
            )
        else:
            self.description_label.setText(tr("details.no_description"))

    def set_gallery(self, paths: list[Path]) -> None:
        valid = []
        for path in dict.fromkeys(map(Path, paths)):
            pixmap = QPixmap(str(path))
            if not pixmap.isNull():
                valid.append(path)
        if not valid:
            return
        self._gallery = valid

        while self.thumbs_row.count():
            item = self.thumbs_row.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self._thumb_labels = []

        if len(valid) == 1:
            self._select_image(0)
            self.thumbs_widget.hide()
            return

        for index, path in enumerate(valid):
            thumb = QLabel()
            thumb.setFixedSize(THUMB_WIDTH, THUMB_HEIGHT)
            thumb.setAlignment(Qt.AlignCenter)
            pixmap = QPixmap(str(path))
            if not pixmap.isNull():
                thumb.setPixmap(rounded_pixmap(pixmap, THUMB_WIDTH, THUMB_HEIGHT, 6))
            thumb.setCursor(Qt.PointingHandCursor)
            thumb.setStyleSheet("border: 2px solid transparent;")
            thumb.mousePressEvent = self._make_thumb_handler(index)
            self._thumb_labels.append(thumb)
            self.thumbs_row.addWidget(thumb)
        self.thumbs_row.addStretch()
        self.thumbs_widget.show()
        self._select_image(0)

    def set_downloaded(self) -> None:
        self.download_btn.setEnabled(False)
        self.download_btn.setText(tr("card.in_library"))

    def set_favorite(self, favorite: bool) -> None:
        self.favorite_btn.blockSignals(True)
        self.favorite_btn.setChecked(bool(favorite))
        self.favorite_btn.setIcon(icon("heart_red_filled" if favorite else "heart_red"))
        self.favorite_btn.setText(tr("favorite.button"))
        self.favorite_btn.blockSignals(False)

    def set_favorite_visible(self, visible: bool) -> None:
        self.favorite_btn.setVisible(visible)

    def _on_favorite_clicked(self, checked: bool) -> None:
        self.favorite_btn.setIcon(icon("heart_red_filled" if checked else "heart_red"))
        self.favorite_toggled.emit(self.uid)

    def _make_thumb_handler(self, index: int):
        def handler(event):
            self._select_image(index)

        return handler

    def _select_image(self, index: int) -> None:
        if not self._gallery:
            return
        self._index = index
        pixmap = QPixmap(str(self._gallery[index]))
        if not pixmap.isNull():
            self.big_preview.setPixmap(
                rounded_pixmap(pixmap, self._width, self._cover_height, 0)
            )
        for position, thumb in enumerate(self._thumb_labels):
            border_color = COLORS["accent"] if position == index else "transparent"
            thumb.setStyleSheet(f"border: 2px solid {border_color};")
