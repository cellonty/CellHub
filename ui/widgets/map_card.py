from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from config import CARD_WIDTH, COLORS
from i18n import tr
from ui.animations import animate_progress, mix_color

RADIUS = 10
PREVIEW_ASPECT = 16 / 9

SOURCE_BADGES = {
    "workshop": ("WORKSHOP", "#1B6FB8"),
    "bakkesplugins": ("BAKKES", "#8A4FD1"),
    "lethamyr": ("LETH", "#D97A1B"),
}


def rounded_pixmap(pixmap: QPixmap, width: int, height: int, radius: int = RADIUS) -> QPixmap:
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
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, width, height), radius, radius)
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


def make_button(text: str, kind: str) -> QPushButton:
    button = QPushButton(text)
    button.setCursor(Qt.PointingHandCursor)
    button.setMinimumHeight(30)
    if kind == "primary":
        style = (
            f"QPushButton {{ background-color: {COLORS['accent']}; color: #FFFFFF; border: none;"
            " border-radius: 5px; font-size: 12px; font-weight: 600; padding: 6px 10px; }"
            f"QPushButton:hover {{ background-color: {COLORS['accent_hover']}; }}"
            f"QPushButton:pressed {{ background-color: #0063C1; }}"
            f"QPushButton:disabled {{ background-color: {COLORS['bg_hover']};"
            f" color: {COLORS['text_secondary']}; }}"
        )
    else:
        style = (
            f"QPushButton {{ background-color: {COLORS['bg_hover']}; color: {COLORS['text_primary']};"
            " border: none; border-radius: 5px; font-size: 12px; font-weight: 500; padding: 6px 10px; }"
            f"QPushButton:hover {{ background-color: rgba(255, 82, 82, 0.22); color: {COLORS['error']}; }}"
        )
    button.setStyleSheet(style)
    return button


class MapCard(QFrame):
    open_details = Signal(str)

    def __init__(
        self,
        map_data: dict,
        preview_path: Path | None = None,
        buttons: list[tuple[str, str, Callable[[], None]]] | None = None,
        parent: QWidget | None = None,
        card_width: int | None = None,
    ):
        super().__init__(parent)
        self.map_data = map_data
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
        self.setStyleSheet(
            f"#mapCard {{ background-color: {COLORS['bg_card']}; border: none;"
            f" border-radius: {RADIUS}px; }}"
        )
        self.setMouseTracking(True)
        self._build()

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
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        path = QPainterPath()
        path.addRoundedRect(rect, RADIUS, RADIUS)

        if self._hover > 0.01:
            glow = mix_color(COLORS["accent"], COLORS["accent_hover"], self._hover)
            for width, alpha in ((5.0, 26), (3.0, 60), (1.8, 110)):
                ring = QColor(glow)
                ring.setAlpha(int(alpha * self._hover))
                painter.setPen(QPen(ring, width))
                painter.drawPath(path)

        border = mix_color(COLORS["bg_hover"], COLORS["accent_hover"], self._hover)
        painter.setPen(QPen(border, 1.0 + 0.6 * self._hover))
        painter.drawPath(path)
        painter.end()

    def _build(self) -> None:
        height = self._preview_height
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.preview = QLabel()
        self.preview.setFixedSize(self._card_width, height)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet(
            f"background-color: #0C0C0E; border-top-left-radius: {RADIUS}px;"
            f" border-top-right-radius: {RADIUS}px;"
        )
        self._render_preview()

        source = str(self.map_data.get("source") or "workshop")
        badge_text, badge_color = SOURCE_BADGES.get(source, SOURCE_BADGES["workshop"])
        for extra in (self.map_data.get("also_sources") or [])[:1]:
            extra_label = SOURCE_BADGES.get(str(extra), ("", ""))[0]
            if extra_label:
                badge_text = f"{badge_text}·{extra_label}"
        self.source_badge = QLabel(badge_text, self.preview)
        self.source_badge.setStyleSheet(
            f"background-color: {badge_color}; color: #FFFFFF; border-radius: 7px;"
            "padding: 2px 8px; font-size: 9px; font-weight: 700; letter-spacing: 0.6px;"
        )
        self.source_badge.adjustSize()
        self.source_badge.move(8, 8)
        layout.addWidget(self.preview)

        info = QWidget()
        info.setAttribute(Qt.WA_StyledBackground, True)
        info.setStyleSheet("background: transparent;")
        info_layout = QVBoxLayout(info)
        info_layout.setContentsMargins(12, 10, 12, 12)
        info_layout.setSpacing(6)

        name = QLabel(str(self.map_data.get("name") or ""))
        name.setWordWrap(True)
        name.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 13px; font-weight: 600; background: transparent;"
        )
        name.setFixedHeight(36)
        name.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        info_layout.addWidget(name)

        self.downloaded_badge = QLabel(tr("card.downloaded"))
        self.downloaded_badge.setStyleSheet(
            f"color: {COLORS['success']}; font-size: 10px; font-weight: 700; background: transparent;"
        )
        self.downloaded_badge.hide()
        self.downloaded_badge.setParent(self.preview)
        self.downloaded_badge.setStyleSheet("background: #12392D; color: #A0F2CC; border-radius: 7px; padding: 3px 8px; font-size: 10px; font-weight: 700;")
        self.downloaded_badge.adjustSize()
        self.downloaded_badge.move(8, height - self.downloaded_badge.height() - 8)

        author = QLabel(tr("card.author", author=self.map_data.get("author") or "Unknown"))
        author.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 11px; background: transparent;"
        )
        info_layout.addWidget(author)

        rating = float(self.map_data.get("rating") or 0)
        downloads_count = int(self.map_data.get("subscriptions") or 0)
        active_slot = str(self.map_data.get("active_slot") or "")
        if rating > 0 or downloads_count > 0 or active_slot:
            stats = QHBoxLayout()
            stats.setSpacing(14)
            if rating > 0:
                rating_label = QLabel(f"★ {rating:.1f}")
                rating_label.setStyleSheet(
                    f"color: {COLORS['text_secondary']}; font-size: 11px; background: transparent;"
                )
                stats.addWidget(rating_label)
            if downloads_count > 0:
                downloads_label = QLabel(f"↓ {format_count(downloads_count)}")
                downloads_label.setStyleSheet(
                    f"color: {COLORS['text_secondary']}; font-size: 11px; background: transparent;"
                )
                stats.addWidget(downloads_label)
            if active_slot:
                from modules.files.backup import slot_display_name

                badge = QLabel(f"● {slot_display_name(active_slot)}")
                badge.setStyleSheet(f"color: {COLORS['warning']}; font-size: 12px; background: transparent;")
                stats.addWidget(badge)
            stats.addStretch()
            info_layout.addLayout(stats)
        else:
            info_layout.addSpacing(15)

        if self._buttons:
            row = QHBoxLayout()
            row.setSpacing(8)
            for text, kind, callback in self._buttons:
                button = make_button(text, kind)
                button.clicked.connect(lambda _checked=False, cb=callback: cb())
                if kind == "primary":
                    self._primary_button = button
                row.addWidget(button)
            info_layout.addLayout(row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(4)
        self.progress_bar.setValue(0)
        policy = self.progress_bar.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.progress_bar.setSizePolicy(policy)
        self.progress_bar.hide()
        self.progress_bar.setStyleSheet(
            f"QProgressBar {{ background-color: {COLORS['bg_hover']}; border: none; border-radius: 2px; }}"
            f"QProgressBar::chunk {{ background-color: {COLORS['accent']}; border-radius: 2px; }}"
        )
        info_layout.addWidget(self.progress_bar)

        layout.addWidget(info)

    def set_preview(self, preview_path: Path | None) -> None:
        self._preview_path = preview_path
        self._render_preview()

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
        if downloaded and self._primary_button is not None:
            self._primary_button.setEnabled(False)
            self._primary_button.setText(tr("card.in_library"))
        elif not downloaded and self._primary_button is not None:
            self._primary_button.setEnabled(True)
            self._primary_button.setText(tr("card.download"))

    def _render_preview(self) -> None:
        height = self._preview_height
        if self._preview_path and Path(self._preview_path).exists():
            pixmap = QPixmap(str(self._preview_path))
            if not pixmap.isNull():
                self.preview.setPixmap(rounded_pixmap(pixmap, self._card_width, self._preview_height))
                return

        placeholder = QPixmap(self._card_width, height)
        placeholder.fill(QColor("#141418"))
        painter = QPainter(placeholder)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setBrush(QColor(COLORS["bg_hover"]))
        painter.setPen(Qt.NoPen)
        radius = 30
        painter.drawEllipse(self._card_width // 2 - radius, height // 2 - radius, radius * 2, radius * 2)
        painter.setPen(QColor(COLORS["text_primary"]))
        font = QFont()
        font.setPixelSize(30)
        font.setBold(True)
        painter.setFont(font)
        letter = (str(self.map_data.get("name") or "?").strip() or "?")[:1].upper()
        painter.drawText(placeholder.rect(), Qt.AlignCenter, letter)
        painter.end()
        self.preview.setPixmap(placeholder)
