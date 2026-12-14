from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from config import COLORS, resource_path
from i18n import tr


class LoadingScreen(QWidget):
    """Экран запуска: логотип, шкала загрузки каталога и счётчик карт."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("loadingScreen")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"#loadingScreen {{ background-color: {COLORS['bg_main']}; }}")
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addStretch(2)

        logo_row = QVBoxLayout()
        logo_row.setSpacing(18)
        logo_row.setAlignment(Qt.AlignHCenter)

        logo_path = resource_path("assets", "logo.png")
        if logo_path.exists():
            logo = QLabel()
            pixmap = QPixmap(str(logo_path))
            if not pixmap.isNull():
                logo.setPixmap(
                    pixmap.scaled(96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
            logo.setAlignment(Qt.AlignCenter)
            logo.setStyleSheet("background: transparent;")
            logo_row.addWidget(logo)

        title = QLabel("CellHub")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 30px; font-weight: 800;"
            " letter-spacing: 1px; background: transparent;"
        )
        logo_row.addWidget(title)

        self.message = QLabel(tr("loading.title"))
        self.message.setAlignment(Qt.AlignCenter)
        self.message.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 13px; background: transparent;"
        )
        logo_row.addWidget(self.message)

        layout.addLayout(logo_row)
        layout.addSpacing(34)

        bar_holder = QWidget()
        bar_holder.setFixedWidth(420)
        bar_layout = QVBoxLayout(bar_holder)
        bar_layout.setContentsMargins(0, 0, 0, 0)
        bar_layout.setSpacing(8)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.setStyleSheet(
            f"QProgressBar {{ background-color: {COLORS['bg_card']}; border: none; border-radius: 3px; }}"
            f"QProgressBar::chunk {{ background-color: {COLORS['accent']}; border-radius: 3px; }}"
        )
        bar_layout.addWidget(self.progress)

        info_row = QWidget()
        info_layout = QVBoxLayout()

        self.percent_label = QLabel("0%")
        self.percent_label.setAlignment(Qt.AlignCenter)
        self.percent_label.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 12px; font-weight: 600;"
            " background: transparent;"
        )
        info_layout.addWidget(self.percent_label)

        self.count_label = QLabel("")
        self.count_label.setAlignment(Qt.AlignCenter)
        self.count_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 11px; background: transparent;"
        )
        info_layout.addWidget(self.count_label)
        info_row.setLayout(info_layout)
        bar_layout.addWidget(info_row)

        holder_row = QWidget()
        holder_layout = QVBoxLayout(holder_row)
        holder_layout.setContentsMargins(0, 0, 0, 0)
        holder_layout.setAlignment(Qt.AlignHCenter)
        holder_layout.addWidget(bar_holder)
        layout.addWidget(holder_row)

        layout.addStretch(3)

        self.skip_btn = QPushButton(tr("loading.skip"))
        self.skip_btn.setCursor(Qt.PointingHandCursor)
        self.skip_btn.setFixedHeight(30)
        self.skip_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; color: {COLORS['text_secondary']};"
            f" font-size: 11px; }}"
            f"QPushButton:hover {{ color: {COLORS['accent_hover']}; }}"
        )
        skip_holder = QWidget()
        skip_layout = QVBoxLayout(skip_holder)
        skip_layout.setContentsMargins(0, 0, 0, 22)
        skip_layout.setAlignment(Qt.AlignHCenter)
        skip_layout.addWidget(self.skip_btn)
        layout.addWidget(skip_holder)

    def set_progress(self, percent: float, loaded: int = 0, estimate: int = 0) -> None:
        value = int(max(0, min(100, percent)))
        self.progress.setValue(value)
        self.percent_label.setText(f"{value}%")
        if estimate > 0:
            self.count_label.setText(tr("loading.count", loaded=loaded, total=estimate))
        elif loaded:
            self.count_label.setText(tr("loading.loaded", loaded=loaded))

    def set_message(self, text: str) -> None:
        self.message.setText(text)
