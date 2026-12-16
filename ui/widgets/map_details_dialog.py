from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from config import COLORS
from i18n import tr
from ui.styles import STYLES
from ui.widgets.map_card import format_count, rounded_pixmap

DETAILS_WIDTH = 760
THUMB_WIDTH = 128
THUMB_HEIGHT = 72

DIALOG_STYLES = f"""
QDialog {{ background-color: {COLORS['bg_main']}; }}
QLabel {{ color: {COLORS['text_primary']}; background: transparent; }}
QScrollArea {{ border: none; background: transparent; }}
QPushButton {{ background-color: {COLORS['accent']}; color: #FFFFFF; border: none;
               border-radius: 6px; padding: 10px 22px; font-size: 13px; font-weight: 600; }}
QPushButton:hover {{ background-color: {COLORS['accent_hover']}; }}
QPushButton:disabled {{ background-color: {COLORS['bg_hover']}; color: {COLORS['text_secondary']}; }}
QPushButton#secondary {{ background-color: {COLORS['bg_card']}; color: {COLORS['text_primary']};
                          border: 1px solid #3A3A42; }}
QPushButton#secondary:hover {{ background-color: {COLORS['bg_hover']}; }}
QScrollBar:vertical {{ background-color: {COLORS['bg_main']}; width: 10px; border-radius: 5px; }}
QScrollBar::handle:vertical {{ background-color: {COLORS['bg_card']}; border-radius: 5px; }}
QScrollBar::handle:vertical:hover {{ background-color: {COLORS['bg_hover']}; }}
"""


class MapDetailsDialog(QDialog):
    download_requested = Signal(str, str)

    def __init__(self, map_data: dict, preview_path: Path | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.map_data = map_data
        self.item_id = str(map_data.get("id") or "")
        self.uid = str(map_data.get("uid") or self.item_id)
        self._gallery: list[Path] = []
        self._thumb_labels: list[QLabel] = []
        self._index = 0

        self.setWindowTitle(str(self.map_data.get("name") or ""))
        screen = parent.screen() if parent is not None else self.screen()
        area = screen.availableGeometry()
        self._width = min(DETAILS_WIDTH, area.width() - 48)
        self._cover_height = min(360, self._width * 9 // 16, area.height() * 2 // 5)
        self.setFixedWidth(self._width)
        self.setStyleSheet(STYLES + DIALOG_STYLES)
        self._build(preview_path)
        self.resize(self._width, min(680, area.height() - 64))

    def _build(self, preview_path: Path | None) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.big_preview = QLabel()
        self.big_preview.setFixedSize(self._width, self._cover_height)
        self.big_preview.setAlignment(Qt.AlignCenter)
        if preview_path is not None and Path(preview_path).exists():
            pixmap = QPixmap(str(preview_path))
            if not pixmap.isNull():
                self.big_preview.setPixmap(
                    pixmap.scaled(self._width, self._cover_height, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
            else:
                self._preview_placeholder()
        else:
            self._preview_placeholder()
        root.addWidget(self.big_preview)

        self.thumbs_widget = QWidget()
        self.thumbs_row = QHBoxLayout(self.thumbs_widget)
        self.thumbs_row.setContentsMargins(0, 0, 0, 0)
        self.thumbs_row.setSpacing(6)
        root.addWidget(self.thumbs_widget)
        self.thumbs_widget.hide()

        info = QWidget()
        info.setStyleSheet(f"background-color: {COLORS['bg_main']};")
        layout = QVBoxLayout(info)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        head = QHBoxLayout()
        self.title_label = QLabel(str(self.map_data.get("name") or ""))
        self.title_label.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 22px; font-weight: 700; background: transparent;"
        )
        self.title_label.setWordWrap(True)
        head.addWidget(self.title_label, 1)

        self.stars_label = QLabel("")
        self.stars_label.setStyleSheet("font-size: 16px; background: transparent;")
        head.addWidget(self.stars_label, 0, Qt.AlignTop)
        layout.addLayout(head)

        self.author_label = QLabel("")
        self.author_label.setTextFormat(Qt.RichText)
        self.author_label.setOpenExternalLinks(True)
        self.author_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 13px; background: transparent;"
        )
        layout.addWidget(self.author_label)

        self.meta_label = QLabel("")
        self.meta_label.setWordWrap(True)
        self.meta_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 12px; background: transparent;"
        )
        layout.addWidget(self.meta_label)

        self.stats_label = QLabel("")
        self.stats_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 12px; background: transparent;"
        )
        layout.addWidget(self.stats_label)

        self.description_title = QLabel(tr("details.description"))
        self.description_title.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 14px; font-weight: 600;"
            " background: transparent; margin-top: 6px;"
        )
        layout.addWidget(self.description_title)

        self.description_label = QLabel(tr("details.loading"))
        self.description_label.setTextFormat(Qt.RichText)
        self.description_label.setOpenExternalLinks(True)
        self.description_label.setWordWrap(True)
        self.description_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.description_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 13px; background: transparent;"
        )

        self.description_scroll = QScrollArea()
        self.description_scroll.setWidgetResizable(True)
        self.description_scroll.setWidget(self.description_label)
        self.description_scroll.setMinimumHeight(72)
        layout.addWidget(self.description_scroll, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)

        self.download_btn = QPushButton(tr("card.download"))
        self.download_btn.setMinimumHeight(40)
        self.download_btn.setMinimumWidth(180)
        self.download_btn.clicked.connect(
            lambda: self.download_requested.emit(
                self.uid, str(self.map_data.get("name") or self.item_id)
            )
        )
        buttons.addWidget(self.download_btn)

        page_url = str(self.map_data.get("url") or "")

        open_btn = QPushButton(tr("details.open_page"))
        open_btn.setObjectName("secondary")
        open_btn.setMinimumHeight(40)
        open_btn.setCursor(Qt.PointingHandCursor)
        open_btn.setEnabled(bool(page_url))
        open_btn.clicked.connect(
            lambda _checked=False, url=page_url: QDesktopServices.openUrl(QUrl(url)) if url else None
        )
        buttons.addWidget(open_btn)
        buttons.addStretch()
        footer = QWidget()
        footer.setObjectName("pageFooter")
        buttons.setContentsMargins(20, 12, 20, 12)
        footer.setLayout(buttons)

        root.addWidget(info, 1)
        root.addWidget(footer)

    def _preview_placeholder(self) -> None:
        self.big_preview.setText(tr("details.no_cover"))
        self.big_preview.setStyleSheet(
            f"background-color: #0C0C0E; color: {COLORS['text_secondary']}; font-size: 13px;"
        )

    def populate(self, details: dict) -> None:
        name = details.get("name") or self.map_data.get("name")
        if name:
            self.title_label.setText(str(name))
            self.setWindowTitle(str(name))

        rating_value = float(details.get("rating") or 0)
        filled_count = int(rating_value)
        filled = "★" * filled_count
        empty = "☆" * max(0, 5 - filled_count)
        count = int(details.get("ratings_count") or 0)

        if rating_value <= 0 and not count:
            self.stars_label.setText(
                f"<span style='color:{COLORS['text_secondary']};font-size:12px'>"
                f"{tr('details.no_ratings')}</span>"
            )
        else:
            count_text = ""
            if count:
                label = tr("details.ratings", count=f"{count:,}").replace(",", " ")
                count_text = (
                    f" &nbsp;<span style='color:{COLORS['text_secondary']};font-size:12px'>"
                    f"{label}</span>"
                )
            self.stars_label.setText(
                f"<span style='color:#FFC107'>{filled}</span>"
                f"<span style='color:#3A3A42'>{empty}</span>"
                f"<span style='color:{COLORS['text_primary']};font-size:13px'>"
                f"&nbsp;{rating_value:.1f}</span>{count_text}"
            )

        author = details.get("author") or self.map_data.get("author") or "Unknown"
        author_url = str(details.get("author_url") or "")
        if author_url:
            self.author_label.setText(
                f"<span style='color:{COLORS['text_secondary']}'>{tr('details.author')}</span> "
                f"<a href='{author_url}' style='color:{COLORS['accent']};text-decoration:none'>{author}</a>"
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
                f"<div style='color:{COLORS['text_secondary']};font-size:13px;line-height:1.45'>"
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
                thumb.setPixmap(rounded_pixmap(pixmap, THUMB_WIDTH, THUMB_HEIGHT, 4))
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
                pixmap.scaled(self._width, self._cover_height, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
        for position, thumb in enumerate(self._thumb_labels):
            border_color = COLORS["accent"] if position == index else "transparent"
            thumb.setStyleSheet(f"border: 2px solid {border_color};")
