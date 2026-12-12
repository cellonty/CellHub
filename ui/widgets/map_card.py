from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from config import CARD_WIDTH, COLORS
from i18n import tr
from ui.animations import animate_progress, mix_color

RADIUS = 10
PREVIEW_ASPECT = 16 / 9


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
    ):
        super().__init__(parent)
        self.map_data = map_data
        self._preview_path = preview_path
        self._buttons = buttons or []
        self._primary_button: QPushButton | None = None
        self._hover = 0.0
        self._hover_animation = QPropertyAnimation(self, b"hoverProgress", self)
        self._hover_animation.setDuration(180)
        self._hover_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.setObjectName("mapCard")
        self.setFixedWidth(CARD_WIDTH)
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
            soft = QColor(glow)
            soft.setAlpha(int(70 * self._hover))
            painter.setPen(QPen(soft, 3.0))
            painter.drawPath(path)

        border = mix_color(COLORS["bg_hover"], COLORS["accent_hover"], self._hover)
        painter.setPen(QPen(border, 1.0 + 0.6 * self._hover))
        painter.drawPath(path)
        painter.end()

    def _build(self) -> None:
        height = int(CARD_WIDTH / PREVIEW_ASPECT)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.preview = QLabel()
        self.preview.setFixedSize(CARD_WIDTH, height)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet(
            f"background-color: #0C0C0E; border-top-left-radius: {RADIUS}px;"
            f" border-top-right-radius: {RADIUS}px;"
        )
        self._render_preview()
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

        author = QLabel(tr("card.author", author=self.map_data.get("author") or "Unknown"))
        author.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 11px; background: transparent;"
        )
        info_layout.addWidget(author)

        rating = float(self.map_data.get("rating") or 0)
        downloads_count = int(self.map_data.get("subscriptions") or 0)
        if rating > 0 or downloads_count > 0:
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
            stats.addStretch()
            info_layout.addLayout(stats)

        active_slot = str(self.map_data.get("active_slot") or "")
        if active_slot:
            from modules.files.backup import slot_display_name

            badge = QLabel(f"● {slot_display_name(active_slot)}")
            badge.setStyleSheet(
                f"color: {COLORS['warning']}; font-size: 11px; font-weight: 700;"
                " background: transparent;"
            )
            info_layout.addWidget(badge)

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
        self.progress_bar.hide()
        self.progress_bar.setStyleSheet(
            f"QProgressBar {{ background-color: {COLORS['bg_hover']}; border: none; border-radius: 2px; }}"
            f"QProgressBar::chunk {{ background-color: {COLORS['accent']}; border-radius: 2px; }}"
        )
        info_layout.addWidget(self.progress_bar)

        layout.addWidget(info)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.open_details.emit(str(self.map_data.get("id") or ""))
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

    def _render_preview(self) -> None:
        height = int(CARD_WIDTH / PREVIEW_ASPECT)
        if self._preview_path and Path(self._preview_path).exists():
            pixmap = QPixmap(str(self._preview_path))
            if not pixmap.isNull():
                self.preview.setPixmap(rounded_pixmap(pixmap, CARD_WIDTH, height))
                return
        self.preview.setText(tr("card.no_preview"))
        self.preview.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 11px; background-color: #0C0C0E;"
            f" border-top-left-radius: {RADIUS}px; border-top-right-radius: {RADIUS}px;"
        )
