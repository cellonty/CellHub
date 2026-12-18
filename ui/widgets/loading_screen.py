from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPixmap, QRadialGradient
from PySide6.QtWidgets import QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from config import COLORS, resource_path
from i18n import tr


def build_loading_styles() -> str:
    c = COLORS
    return f"""
#loadingTitle {{
    color: {c['text_primary']};
    font-size: 34px;
    font-weight: 800;
    letter-spacing: 0.5px;
}}
#loadingMessage {{
    color: {c['text_secondary']};
    font-size: 13px;
}}
#loadingPercent {{
    color: {c['text_primary']};
    font-size: 13px;
    font-weight: 700;
}}
#loadingCount {{
    color: {c['text_muted']};
    font-size: 12px;
}}
QProgressBar#loadingProgress {{
    background-color: {c['bg_card']};
    border: 1px solid {c['border']};
    border-radius: 5px;
    height: 8px;
}}
QProgressBar#loadingProgress::chunk {{
    background-color: {c['accent']};
    border-radius: 4px;
}}
QPushButton#skipButton {{
    background-color: transparent;
    color: {c['text_secondary']};
    border: 1px solid {c['border']};
    border-radius: 9px;
    padding: 7px 18px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#skipButton:hover {{
    color: {c['text_primary']};
    border-color: {c['accent']};
}}
"""


class LoadingScreen(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("loadingScreen")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._build()
        self.refresh_theme()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addStretch(2)

        logo_row = QVBoxLayout()
        logo_row.setSpacing(14)
        logo_row.setAlignment(Qt.AlignHCenter)

        logo_path = resource_path("assets", "logo.png")
        if logo_path.exists():
            logo = QLabel()
            pixmap = QPixmap(str(logo_path))
            if not pixmap.isNull():
                logo.setPixmap(
                    pixmap.scaled(104, 104, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
            logo.setAlignment(Qt.AlignCenter)
            logo.setStyleSheet("background: transparent;")
            logo_row.addWidget(logo)

        title = QLabel("CellHub")
        title.setObjectName("loadingTitle")
        title.setAlignment(Qt.AlignCenter)
        logo_row.addWidget(title)

        self.message = QLabel(tr("loading.title"))
        self.message.setObjectName("loadingMessage")
        self.message.setAlignment(Qt.AlignCenter)
        logo_row.addWidget(self.message)

        layout.addLayout(logo_row)
        layout.addSpacing(36)

        self.progress = QProgressBar()
        self.progress.setObjectName("loadingProgress")
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedSize(380, 8)

        self.percent_label = QLabel("0%")
        self.percent_label.setObjectName("loadingPercent")
        self.percent_label.setAlignment(Qt.AlignCenter)

        self.count_label = QLabel("")
        self.count_label.setObjectName("loadingCount")
        self.count_label.setAlignment(Qt.AlignCenter)

        holder = QWidget()
        holder_layout = QVBoxLayout(holder)
        holder_layout.setContentsMargins(0, 0, 0, 0)
        holder_layout.setSpacing(10)
        holder_layout.setAlignment(Qt.AlignHCenter)
        holder_layout.addWidget(self.progress)
        holder_layout.addWidget(self.percent_label)
        holder_layout.addWidget(self.count_label)
        layout.addWidget(holder)

        layout.addStretch(3)

        self.skip_btn = QPushButton(tr("loading.skip"))
        self.skip_btn.setObjectName("skipButton")
        self.skip_btn.setCursor(Qt.PointingHandCursor)
        self.skip_btn.setMinimumHeight(34)
        skip_holder = QWidget()
        skip_layout = QVBoxLayout(skip_holder)
        skip_layout.setContentsMargins(0, 0, 0, 26)
        skip_layout.setAlignment(Qt.AlignHCenter)
        skip_layout.addWidget(self.skip_btn)
        layout.addWidget(skip_holder)

    def refresh_theme(self) -> None:
        self.setStyleSheet(build_loading_styles())
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(COLORS["bg_main"]))
        glow = QColor(COLORS["accent"])
        glow.setAlpha(36)
        transparent = QColor(glow)
        transparent.setAlpha(0)
        gradient = QRadialGradient(
            QPointF(self.width() / 2, self.height() * 0.32),
            max(self.width(), self.height()) * 0.62,
        )
        gradient.setColorAt(0.0, glow)
        gradient.setColorAt(1.0, transparent)
        painter.fillRect(self.rect(), gradient)
        painter.end()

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
