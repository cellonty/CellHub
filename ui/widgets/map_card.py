from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from config import CARD_WIDTH, COLORS
from i18n import tr
from ui.animations import animate_progress, mix_color
from ui.icons import icon, icon_size, image_tag

RADIUS = 16
PREVIEW_ASPECT = 16 / 9

SOURCE_BADGES = {
    "workshop": ("WORKSHOP", "badge_workshop"),
    "bakkesplugins": ("BAKKESPLUGINS", "badge_bakkes"),
    "lethamyr": ("LETHAMYR", "badge_leth"),
}


def rounded_pixmap(
    pixmap: QPixmap,
    width: int,
    height: int,
    radius: int = 10,
    bottom_radius: int | None = None,
) -> QPixmap:
    if pixmap.isNull():
        return pixmap
    scaled = pixmap.scaled(width, height, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    x = max(0, (scaled.width() - width) // 2)
    y = max(0, (scaled.height() - height) // 2)
    cropped = scaled.copy(x, y, width, height)

    result = QPixmap(width, height)
    result.fill(Qt.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    bottom = radius if bottom_radius is None else bottom_radius
    path = QPainterPath()
    path.moveTo(radius, 0)
    path.lineTo(width - radius, 0)
    path.quadTo(width, 0, width, radius)
    path.lineTo(width, height - bottom)
    if bottom:
        path.quadTo(width, height, width - bottom, height)
    path.lineTo(bottom, height)
    if bottom:
        path.quadTo(0, height, 0, height - bottom)
    path.lineTo(0, radius)
    path.quadTo(0, 0, radius, 0)
    path.closeSubpath()
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, cropped)
    painter.end()
    return result


def format_count(value: int) -> str:
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 1_000:
        return f"{value / 1_000:.1f}K"
    return str(value)


def build_card_styles() -> str:
    c = COLORS
    return f"""
#cardTitle {{
    color: {c['text_primary']};
    font-size: 14px;
    font-weight: 650;
}}
#cardAuthor {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#cardStat {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#cardSlot {{
    color: {c['warning']};
    font-size: 12px;
    font-weight: 600;
}}
#downloadedBadge {{
    background-color: rgba(8, 16, 22, 0.28);
    color: {c['success']};
    border: 1px solid rgba(61, 214, 140, 0.50);
    border-radius: 7px;
    padding: 3px 8px;
    font-size: 10px;
    font-weight: 700;
}}
QPushButton#favoriteButton {{
    background-color: rgba(8, 12, 18, 0.18);
    color: #FFFFFF;
    border: 1px solid rgba(255, 255, 255, 0.55);
    border-radius: 15px;
    padding: 0;
    font-size: 15px;
}}
QPushButton#favoriteButton:hover {{
    background-color: rgba(8, 12, 18, 0.36);
    border-color: rgba(255, 255, 255, 0.80);
}}
QPushButton#favoriteButton:checked {{
    background-color: rgba(255, 90, 110, 0.20);
    border-color: rgba(255, 107, 129, 0.85);
    color: #FF6B81;
}}
"""


class PreviewLabel(QLabel):
    pass


def button_style(kind: str) -> str:
    c = COLORS
    if kind == "primary":
        return (
            f"QPushButton {{ background-color: {c['accent']}; color: {c['on_accent']}; border: none;"
            " border-radius: 9px; font-size: 12px; font-weight: 650; padding: 7px 10px; }"
            f"QPushButton:hover {{ background-color: {c['accent_hover']}; }}"
            f"QPushButton:pressed {{ background-color: {c['accent_pressed']}; }}"
            f"QPushButton:disabled {{ background-color: {c['bg_hover']};"
            f" color: {c['text_muted']}; }}"
        )
    return (
        f"QPushButton {{ background-color: transparent; color: {c['text_secondary']};"
        f" border: 1px solid {c['border']}; border-radius: 9px; font-size: 12px;"
        " font-weight: 600; padding: 7px 10px; }"
        f"QPushButton:hover {{ background-color: {c['error_soft']};"
        f" border-color: {c['error']}; color: {c['error']}; }}"
    )


def make_button(text: str, kind: str, icon_name: str | None = None) -> QPushButton:
    button = QPushButton(text)
    button.setCursor(Qt.PointingHandCursor)
    button.setMinimumHeight(34)
    button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    button.setProperty("buttonKind", kind)
    if icon_name:
        button.setIcon(icon(icon_name))
        button.setIconSize(icon_size(15))
    button.setStyleSheet(button_style(kind))
    return button


class MapCard(QFrame):
    open_details = Signal(str)
    favorite_toggled = Signal(str)

    def __init__(
        self,
        map_data: dict,
        preview_path: Path | None = None,
        buttons: list[tuple[str, str, Callable[[], None]]] | None = None,
        parent: QWidget | None = None,
        card_width: int | None = None,
        favorite: bool = False,
    ):
        super().__init__(parent)
        self.map_data = map_data
        self._favorite = bool(favorite)
        self._card_width = max(240, int(card_width or CARD_WIDTH))
        self._preview_height = round(self._card_width / PREVIEW_ASPECT)
        self._preview_path = preview_path
        self._buttons = buttons or []
        self._primary_button: QPushButton | None = None
        self._hover = 0.0
        self._hover_animation = QPropertyAnimation(self, b"hoverProgress", self)
        self._hover_animation.setDuration(170)
        self._hover_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.setObjectName("mapCard")
        self.setFixedWidth(self._card_width)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self._button_widgets: list[tuple[QPushButton, str, str | None]] = []
        self._badge_key = "badge_workshop"
        self._extra_badge_key = ""
        self.secondary_badge: QLabel | None = None
        self._build()
        self.apply_styles()

    def apply_styles(self) -> None:
        self.setStyleSheet(build_card_styles())
        self.preview.setObjectName("cardPreview")
        self.preview.setStyleSheet(
            f"QLabel#cardPreview {{ background-color: {COLORS['card_image_bg']};"
            f" border-top-left-radius: {RADIUS}px; border-top-right-radius: {RADIUS}px; }}"
        )
        self.source_badge.setStyleSheet(
            f"background-color: {COLORS[self._badge_key]}; color: {COLORS['badge_text']};"
            " border-radius: 7px; padding: 3px 9px; font-size: 9px; font-weight: 800;"
            " letter-spacing: 0.7px;"
        )
        self.source_badge.ensurePolished()
        self.source_badge.adjustSize()
        self.source_badge.move(10, 10)
        if self.secondary_badge is not None:
            self.secondary_badge.setStyleSheet(
                f"background-color: {COLORS[self._extra_badge_key]}; color: {COLORS['badge_text']};"
                " border-radius: 7px; padding: 3px 9px; font-size: 9px; font-weight: 800;"
                " letter-spacing: 0.7px;"
            )
            self.secondary_badge.ensurePolished()
            self.secondary_badge.adjustSize()
            x = self.source_badge.x() + self.source_badge.width() + 6
            if x + self.secondary_badge.width() > self._card_width - 46:
                self.secondary_badge.move(10, 10 + self.source_badge.height() + 5)
            else:
                self.secondary_badge.move(x, 10)
        for button, kind, _icon_name in self._button_widgets:
            button.setStyleSheet(button_style(kind))
        self.progress_bar.setStyleSheet(
            f"QProgressBar {{ background-color: {COLORS['bg_hover']}; border: none; border-radius: 2px; }}"
            f"QProgressBar::chunk {{ background-color: {COLORS['accent']}; border-radius: 2px; }}"
        )
        self._render_preview()
        self.update()

    def get_hover(self) -> float:
        return self._hover

    def set_hover(self, value: float) -> None:
        self._hover = value
        self.update()

    hoverProgress = Property(float, get_hover, set_hover)

    def enterEvent(self, event) -> None:
        self._animate_hover(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._animate_hover(0.0)
        super().leaveEvent(event)

    def _animate_hover(self, target: float) -> None:
        self._hover_animation.stop()
        self._hover_animation.setStartValue(self._hover)
        self._hover_animation.setEndValue(target)
        self._hover_animation.start()

    def paintEvent(self, event) -> None:
        c = COLORS
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        path = QPainterPath()
        path.addRoundedRect(rect, RADIUS, RADIUS)
        painter.fillPath(path, QColor(c["bg_card"]))

        if self._preview_path and self.preview.pixmap() is not None and not self.preview.pixmap().isNull():
            preview_rect = QRectF(0.5, 0.5, self.width() - 1.0, self._preview_height - 1.0)
            gradient = QLinearGradient(0, self._preview_height * 0.70, 0, self._preview_height)
            gradient.setColorAt(0.0, QColor(0, 0, 0, 0))
            gradient.setColorAt(1.0, QColor(0, 0, 0, 80))
            painter.save()
            painter.setClipRect(preview_rect)
            painter.fillRect(preview_rect, gradient)
            painter.restore()

        if self._hover > 0.01:
            glow = mix_color(c["accent"], c["accent_hover"], self._hover)
            for width, alpha in ((6.0, 22), (3.5, 48), (2.0, 90)):
                ring = QColor(glow)
                ring.setAlpha(int(alpha * self._hover))
                painter.setPen(QPen(ring, width))
                painter.drawPath(path)

        border = mix_color(c["border"], c["accent_hover"], self._hover)
        painter.setPen(QPen(border, 1.0 + 0.8 * self._hover))
        painter.drawPath(path)
        painter.end()
        super().paintEvent(event)

    def _build(self) -> None:
        height = self._preview_height
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.preview = PreviewLabel()
        self.preview.setFixedSize(self._card_width, height)
        self.preview.setAlignment(Qt.AlignCenter)
        self._render_preview()

        source = str(self.map_data.get("source") or "workshop")
        badge_text, badge_key = SOURCE_BADGES.get(source, SOURCE_BADGES["workshop"])
        self._badge_key = badge_key
        for extra in (self.map_data.get("also_sources") or [])[:1]:
            extra_label, extra_key = SOURCE_BADGES.get(str(extra), ("", ""))
            if extra_label and extra_key != badge_key:
                self._extra_badge_key = extra_key
                self.secondary_badge = QLabel(extra_label, self.preview)
                self.secondary_badge.setObjectName("secondarySourceBadge")
                break
        self.source_badge = QLabel(badge_text, self.preview)
        self.source_badge.adjustSize()
        self.source_badge.move(10, 10)
        layout.addWidget(self.preview)

        info = QWidget()
        info.setAttribute(Qt.WA_StyledBackground, True)
        info.setStyleSheet("background: transparent;")
        info_layout = QVBoxLayout(info)
        info_layout.setContentsMargins(14, 12, 14, 14)
        info_layout.setSpacing(6)

        name = QLabel(str(self.map_data.get("name") or ""))
        name.setObjectName("cardTitle")
        name.setWordWrap(True)
        name.setFixedHeight(40)
        name.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        info_layout.addWidget(name)

        author = QLabel(tr("card.author", author=self.map_data.get("author") or "Unknown"))
        author.setObjectName("cardAuthor")
        info_layout.addWidget(author)

        rating = float(self.map_data.get("rating") or 0)
        downloads_count = int(self.map_data.get("subscriptions") or 0)
        active_slot = str(self.map_data.get("active_slot") or "")
        stats_widget = QWidget()
        stats_widget.setFixedHeight(22)
        stats_widget.setStyleSheet("background: transparent;")
        stats = QHBoxLayout(stats_widget)
        stats.setContentsMargins(0, 0, 0, 0)
        stats.setSpacing(14)
        if rating > 0:
            rating_label = QLabel(f"{image_tag('star_gold', 12)}&nbsp;{rating:.1f}")
            rating_label.setObjectName("cardStat")
            rating_label.setTextFormat(Qt.RichText)
            stats.addWidget(rating_label)
        if downloads_count > 0:
            downloads_label = QLabel(f"{image_tag('download_gray', 12)}&nbsp;{format_count(downloads_count)}")
            downloads_label.setObjectName("cardStat")
            downloads_label.setTextFormat(Qt.RichText)
            stats.addWidget(downloads_label)
        stats.addStretch()
        if active_slot:
            from modules.files.backup import slot_display_name

            badge = QLabel(f"{image_tag('map_pin_warning', 12)}&nbsp;{slot_display_name(active_slot)}")
            badge.setObjectName("cardSlot")
            badge.setTextFormat(Qt.RichText)
            stats.addWidget(badge)
        info_layout.addWidget(stats_widget)

        if self._buttons:
            row = QHBoxLayout()
            row.setSpacing(8)
            for spec in self._buttons:
                text, kind, callback = spec[0], spec[1], spec[2]
                icon_name = spec[3] if len(spec) > 3 else None
                button = make_button(text, kind, icon_name)
                button.clicked.connect(lambda _checked=False, cb=callback: cb())
                if kind == "primary":
                    self._primary_button = button
                self._button_widgets.append((button, kind, icon_name))
                row.addWidget(button, 1)
            info_layout.addLayout(row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(4)
        policy = self.progress_bar.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.progress_bar.setSizePolicy(policy)
        self.progress_bar.hide()
        info_layout.addWidget(self.progress_bar)

        layout.addWidget(info)

        self.downloaded_badge = QLabel(
            f"{image_tag('check_green', 10)}&nbsp;{tr('card.downloaded')}", self.preview
        )
        self.downloaded_badge.setObjectName("downloadedBadge")
        self.downloaded_badge.setTextFormat(Qt.RichText)
        self.downloaded_badge.setFixedHeight(22)
        self.downloaded_badge.hide()
        self.downloaded_badge.move(10, height - 32)

        self.favorite_btn = QPushButton("", self.preview)
        self.favorite_btn.setObjectName("favoriteButton")
        self.favorite_btn.setCheckable(True)
        self.favorite_btn.setCursor(Qt.PointingHandCursor)
        self.favorite_btn.setFixedSize(30, 30)
        self.favorite_btn.setIconSize(icon_size(16))
        self.favorite_btn.setToolTip(tr("card.favorite"))
        self.favorite_btn.move(self._card_width - 40, 10)
        self.favorite_btn.clicked.connect(self._on_favorite_clicked)
        self.set_favorite(self._favorite)

    def set_preview(self, preview_path: Path | None) -> None:
        self._preview_path = preview_path
        self._render_preview()

    def set_favorite(self, favorite: bool) -> None:
        self._favorite = bool(favorite)
        self.favorite_btn.blockSignals(True)
        self.favorite_btn.setChecked(bool(favorite))
        self.favorite_btn.setIcon(icon("heart_red_filled" if favorite else "heart_white"))
        self.favorite_btn.blockSignals(False)

    def _on_favorite_clicked(self, checked: bool) -> None:
        self._favorite = bool(checked)
        self.favorite_btn.setIcon(icon("heart_red_filled" if checked else "heart_white"))
        self.favorite_toggled.emit(str(self.map_data.get("uid") or self.map_data.get("id") or ""))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.open_details.emit(str(self.map_data.get("uid") or self.map_data.get("id") or ""))
        super().mousePressEvent(event)

    def set_download_state(self, progress: float, status: str) -> None:
        primary = self._primary_button
        if status in ("queued", "downloading"):
            self.progress_bar.show()
            percent = int(max(0.0, min(100.0, progress)))
            animate_progress(self.progress_bar, percent)
            if primary is not None:
                primary.setEnabled(False)
                primary.setText(tr("card.downloading", percent=percent))
        elif status == "completed":
            self.progress_bar.show()
            animate_progress(self.progress_bar, 100)
            if primary is not None:
                primary.setEnabled(False)
                primary.setText(tr("card.in_library"))
        elif status in ("error", "restored", "cancelled"):
            self.progress_bar.hide()
            if primary is not None:
                primary.setEnabled(True)
                primary.setText(tr("card.download"))

    def set_downloaded(self) -> None:
        self.set_download_state(100.0, "completed")

    def mark_as_downloaded(self, downloaded: bool) -> None:
        self.downloaded_badge.setVisible(downloaded)
        if self._primary_button is None:
            return
        self._primary_button.setEnabled(not downloaded)
        self._primary_button.setText(tr("card.in_library") if downloaded else tr("card.download"))

    def _render_preview(self) -> None:
        if self._preview_path and Path(self._preview_path).exists():
            pixmap = QPixmap(str(self._preview_path))
            if not pixmap.isNull():
                self.preview.setPixmap(
                    rounded_pixmap(pixmap, self._card_width, self._preview_height, RADIUS, bottom_radius=0)
                )
                return

        placeholder = QPixmap(self._card_width, self._preview_height)
        placeholder.fill(QColor(COLORS["card_image_bg"]))
        painter = QPainter(placeholder)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setBrush(QColor(COLORS["bg_hover"]))
        painter.setPen(Qt.NoPen)
        radius = 32
        painter.drawEllipse(
            self._card_width // 2 - radius,
            self._preview_height // 2 - radius,
            radius * 2,
            radius * 2,
        )
        painter.setPen(QColor(COLORS["text_secondary"]))
        font = QFont()
        font.setPixelSize(32)
        font.setBold(True)
        painter.setFont(font)
        letter = (str(self.map_data.get("name") or "?").strip() or "?")[:1].upper()
        painter.drawText(placeholder.rect(), Qt.AlignCenter, letter)
        painter.end()
        self.preview.setPixmap(placeholder)
