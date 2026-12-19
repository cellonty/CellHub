"""PySide6 user interface for the CellHub setup wizard."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QPoint, QRectF, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPixmap, QRadialGradient
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

try:
    from .setup_core import (
        APP_NAME,
        APP_VERSION,
        APP_EXE,
        InstallError,
        Log,
        default_install_dir,
        is_target_writable,
        launch_elevated,
        license_text,
        looks_like_cellhub_install,
        payload_root,
        perform_install,
        previous_desktop_shortcut,
        previous_install_dir,
        validate_target,
    )
except ImportError:
    from setup_core import (  # type: ignore
        APP_NAME,
        APP_VERSION,
        APP_EXE,
        InstallError,
        Log,
        default_install_dir,
        is_target_writable,
        launch_elevated,
        license_text,
        looks_like_cellhub_install,
        payload_root,
        perform_install,
        previous_desktop_shortcut,
        previous_install_dir,
        validate_target,
    )

PALETTE = {
    "bg_main": "#0E1015",
    "bg_sidebar": "#12151C",
    "bg_card": "#181C24",
    "bg_card_alt": "#141820",
    "bg_hover": "#222836",
    "accent": "#3472E0",
    "accent_hover": "#4A85EE",
    "accent_pressed": "#2A5FC2",
    "link": "#7DADFF",
    "text_primary": "#F2F5FB",
    "text_secondary": "#9BA5B7",
    "text_muted": "#7B8699",
    "success": "#3DD68C",
    "error": "#FF6B81",
    "warning": "#F5B94A",
    "border": "#252B36",
    "border_strong": "#343D4E",
}

STRINGS = {
    "en": {
        "window_title": "CellHub Setup",
        "setup_title": "Install CellHub",
        "brand_subtitle": "Rocket League map manager",
        "steps": ["Language", "License", "Folder", "Install", "Done"],
        "language_title": "Choose setup language",
        "language_subtitle": "Select the language used by the setup wizard.",
        "lang_ru": "Русский", "lang_ru_sub": "Russian", "lang_en": "English", "lang_en_sub": "Английский",
        "license_title": "License agreement",
        "license_subtitle": "Please read the important information before continuing.",
        "license_intro": "Please read the following License Agreement. You must accept its terms before continuing.",
        "accept": "I accept the terms of the License Agreement",
        "decline": "I do not accept the terms of the License Agreement",
        "folder_title": "Choose install folder",
        "folder_subtitle": "Where should CellHub be installed?",
        "folder_label": "Installation folder",
        "browse": "Browse...",
        "desktop_shortcut": "Create a desktop shortcut",
        "folder_hint": "Installed for the current user only — no administrator rights required.",
        "existing_hint": "Existing installation found — it will be updated and your settings will be kept.",
        "space_hint": "Free disk space: {free}",
        "folder_error_not_empty": "This folder already contains other files and is not a CellHub installation. Choose another folder.",
        "folder_error_file": "The selected path is a file, not a folder.",
        "folder_error_invalid": "Choose a valid installation folder.",
        "folder_error_no_access": "This folder is not writable. Choose another folder or allow administrator rights.",
        "elevation_title": "Administrator rights required",
        "elevation_text": "The selected folder is protected by Windows. CellHub will restart the installer with administrator rights.",
        "progress_title": "Installing CellHub",
        "progress_subtitle": "Please wait while CellHub is being installed.",
        "progress_preparing": "Preparing...",
        "progress_copying": "Copying application files...",
        "progress_finalizing": "Finishing installation...",
        "progress_shortcuts": "Creating shortcuts...",
        "progress_done": "Finishing...",
        "error_title": "Installation failed",
        "error_running": "CellHub is currently running. Close it and try again.",
        "error_space": "Not enough free disk space.",
        "error_generic": "Could not install CellHub: {error}",
        "error_payload": "Installation files are missing or damaged. Download the installer again.",
        "error_shortcut": "Could not create shortcuts: {error}",
        "retry": "Retry",
        "finish_title": "CellHub is installed",
        "finish_subtitle": "The installation completed successfully.",
        "finish_path": "Installed to: {path}",
        "run_app": "Launch CellHub",
        "finish": "Finish",
        "next": "Next",
        "back": "Back",
        "install": "Install",
        "cancel": "Cancel",
        "close": "Close",
        "uninstall_title": "Uninstall CellHub",
        "uninstall_question": "Remove CellHub and its shortcuts?\n\nYour maps, favorites, history and settings will be kept.",
        "uninstall_yes": "Uninstall",
        "uninstall_no": "Cancel",
        "uninstall_done": "CellHub has been removed.",
        "ok": "OK",
    },
    "ru": {
        "window_title": "Установка CellHub",
        "setup_title": "Установка CellHub",
        "brand_subtitle": "Менеджер карт Rocket League",
        "steps": ["Язык", "Лицензия", "Папка", "Установка", "Готово"],
        "language_title": "Выберите язык установки",
        "language_subtitle": "Выберите язык, на котором будет работать мастер установки.",
        "lang_ru": "Русский", "lang_ru_sub": "Russian", "lang_en": "English", "lang_en_sub": "Английский",
        "license_title": "Лицензионное соглашение",
        "license_subtitle": "Пожалуйста, прочтите важную информацию перед продолжением.",
        "license_intro": "Пожалуйста, прочтите следующее Лицензионное Соглашение. Вы должны принять его условия перед тем, как продолжить.",
        "accept": "Я принимаю условия соглашения",
        "decline": "Я не принимаю условия соглашения",
        "folder_title": "Выбор папки установки",
        "folder_subtitle": "Куда установить CellHub?",
        "folder_label": "Папка установки",
        "browse": "Обзор...",
        "desktop_shortcut": "Создать ярлык на рабочем столе",
        "folder_hint": "Установка для текущего пользователя — права администратора не требуются.",
        "existing_hint": "Найдена существующая установка — она будет обновлена, настройки сохранятся.",
        "space_hint": "Свободно на диске: {free}",
        "folder_error_not_empty": "В папке уже есть другие файлы, и это не установка CellHub. Выберите другую папку.",
        "folder_error_file": "Выбранный путь — файл, а не папка.",
        "folder_error_invalid": "Выберите корректную папку установки.",
        "folder_error_no_access": "Нет доступа для записи в эту папку. Выберите другую папку или разрешите права администратора.",
        "elevation_title": "Требуются права администратора",
        "elevation_text": "Выбранная папка защищена Windows. Установщик будет перезапущен с правами администратора.",
        "progress_title": "Устанавливаем CellHub",
        "progress_subtitle": "Пожалуйста, подождите, идёт установка CellHub.",
        "progress_preparing": "Подготовка...",
        "progress_copying": "Копирование файлов приложения...",
        "progress_finalizing": "Завершение установки...",
        "progress_shortcuts": "Создание ярлыков...",
        "progress_done": "Готово...",
        "error_title": "Ошибка установки",
        "error_running": "CellHub сейчас запущен. Закройте его и повторите установку.",
        "error_space": "Недостаточно свободного места на диске.",
        "error_generic": "Не удалось установить CellHub: {error}",
        "error_payload": "Файлы установки отсутствуют или повреждены. Скачайте установщик заново.",
        "error_shortcut": "Не удалось создать ярлыки: {error}",
        "retry": "Повторить",
        "finish_title": "CellHub установлен",
        "finish_subtitle": "Установка успешно завершена.",
        "finish_path": "Установлен в: {path}",
        "run_app": "Запустить CellHub",
        "finish": "Готово",
        "next": "Далее",
        "back": "Назад",
        "install": "Установить",
        "cancel": "Отмена",
        "close": "Закрыть",
        "uninstall_title": "Удаление CellHub",
        "uninstall_question": "Удалить CellHub и ярлыки?\n\nКарты, избранное, история и настройки сохранятся.",
        "uninstall_yes": "Удалить",
        "uninstall_no": "Отмена",
        "uninstall_done": "CellHub удалён.",
        "ok": "OK",
    },
}


def build_qss() -> str:
    c = PALETTE
    resource_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    check_icon = (resource_root / "assets" / "icons" / "check_white.png").as_posix()
    return f"""
* {{
    font-family: "Segoe UI";
    color: {c['text_primary']};
}}
#installerRoot {{
    background-color: {c['bg_main']};
    border: 1px solid {c['border']};
    border-radius: 14px;
}}
#rightPanel {{
    background-color: {c['bg_main']};
    border-top-right-radius: 14px;
    border-bottom-right-radius: 14px;
}}
#brandPanel {{
    background: transparent;
    border: none;
}}
#brandTitle {{
    color: {c['text_primary']};
    font-size: 25px;
    font-weight: 800;
    letter-spacing: 0.2px;
}}
#brandSubtitle {{
    color: {c['text_secondary']};
    font-size: 11px;
}}
#versionChip {{
    color: {c['link']};
    font-size: 11px;
    font-weight: 600;
    background-color: rgba(52, 114, 224, 0.14);
    border: 1px solid rgba(125, 173, 255, 0.35);
    border-radius: 10px;
    padding: 5px 12px;
}}
#stepLabel {{
    color: {c['text_muted']};
    font-size: 12px;
    font-weight: 600;
    padding: 8px 10px;
    border-radius: 8px;
}}
#stepLabel[state="active"] {{
    color: {c['text_primary']};
    background-color: rgba(52, 114, 224, 0.18);
    border-left: 3px solid {c['accent']};
}}
#stepLabel[state="done"] {{
    color: {c['link']};
}}
#brandFooter {{
    color: {c['text_muted']};
    font-size: 10px;
}}
#titleBar {{
    background: transparent;
}}
#titleBarText {{
    color: {c['text_muted']};
    font-size: 11px;
    font-weight: 600;
}}
QPushButton#titleBtn {{
    background: transparent;
    border: none;
    color: {c['text_secondary']};
    font-size: 15px;
    font-weight: 600;
    min-width: 32px;
    max-width: 32px;
    min-height: 30px;
    max-height: 30px;
    border-radius: 8px;
    padding: 0;
}}
QPushButton#titleBtn:hover {{
    background-color: {c['bg_hover']};
    color: {c['text_primary']};
}}
QPushButton#titleClose:hover {{
    background-color: {c['error']};
    color: #FFFFFF;
}}
#pageTitle {{
    color: {c['text_primary']};
    font-size: 23px;
    font-weight: 800;
}}
#pageSubtitle {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#bodyText {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#hintText {{
    color: {c['text_muted']};
    font-size: 11px;
}}
#accentHint {{
    color: {c['link']};
    font-size: 11px;
    font-weight: 600;
}}
#errorText {{
    color: {c['error']};
    font-size: 12px;
    font-weight: 600;
}}
#langCard {{
    background-color: {c['bg_card']};
    border: 1px solid {c['border']};
    border-radius: 14px;
}}
#langCard:hover {{
    background-color: {c['bg_hover']};
    border-color: {c['border_strong']};
}}
#langCard[selected="true"] {{
    background-color: rgba(52, 114, 224, 0.16);
    border: 1px solid {c['accent_hover']};
}}
#langCardTitle {{
    color: {c['text_primary']};
    font-size: 17px;
    font-weight: 750;
}}
#langCardSub {{
    color: {c['text_secondary']};
    font-size: 11px;
}}
QPlainTextEdit#licenseText {{
    background-color: {c['bg_card']};
    border: 1px solid {c['border']};
    border-radius: 10px;
    color: {c['text_secondary']};
    font-family: "Segoe UI";
    font-size: 12px;
    padding: 12px;
    selection-background-color: {c['accent']};
}}
QLineEdit {{
    background-color: {c['bg_card']};
    border: 1px solid {c['border']};
    border-radius: 9px;
    color: {c['text_primary']};
    padding: 9px 12px;
    font-size: 12px;
    selection-background-color: {c['accent']};
}}
QLineEdit:focus {{
    border-color: {c['accent_hover']};
}}
QRadioButton, QCheckBox {{
    color: {c['text_primary']};
    font-size: 12px;
    spacing: 8px;
}}
QRadioButton::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 9px;
    border: 1px solid {c['border_strong']};
    background-color: {c['bg_card']};
}}
QRadioButton::indicator:hover {{
    border-color: {c['accent_hover']};
}}
QRadioButton::indicator:checked {{
    background-color: {c['bg_main']};
    border: 5px solid {c['accent_hover']};
    width: 6px;
    height: 6px;
    border-radius: 8px;
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid {c['border_strong']};
    background-color: {c['bg_card']};
}}
QCheckBox::indicator:hover {{
    border-color: {c['accent_hover']};
}}
QCheckBox::indicator:checked {{
    background-color: {c['accent_hover']};
    border-color: {c['accent_hover']};
    image: url("{check_icon}");
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 4px 2px 4px 2px;
}}
QScrollBar::handle:vertical {{
    background-color: {c['border_strong']};
    border-radius: 3px;
    min-height: 28px;
}}
QScrollBar::handle:vertical:hover {{
    background-color: {c['text_muted']};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QProgressBar#installProgress {{
    background-color: {c['bg_hover']};
    border: none;
    border-radius: 5px;
    height: 10px;
}}
QProgressBar#installProgress::chunk {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 {c['accent']}, stop:1 {c['accent_hover']});
    border-radius: 5px;
}}
#progressPercent {{
    color: {c['link']};
    font-size: 34px;
    font-weight: 800;
}}
#finishIcon {{
    background-color: rgba(61, 214, 140, 0.14);
    border: 1px solid rgba(61, 214, 140, 0.55);
    border-radius: 36px;
}}
#finishTitle {{
    color: {c['text_primary']};
    font-size: 24px;
    font-weight: 800;
}}
QPushButton#primaryButton {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {c['accent_hover']}, stop:1 {c['accent']});
    color: {c['text_primary']};
    border: none;
    border-radius: 10px;
    padding: 10px 24px;
    min-width: 122px;
    font-size: 13px;
    font-weight: 700;
}}
QPushButton#primaryButton:hover {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #8FBBFF, stop:1 {c['accent_hover']});
}}
QPushButton#primaryButton:pressed {{
    background: {c['accent_pressed']};
}}
QPushButton#primaryButton:disabled {{
    background: {c['bg_hover']};
    color: {c['text_muted']};
}}
QPushButton#secondaryButton {{
    background-color: {c['bg_card']};
    color: {c['text_primary']};
    border: 1px solid {c['border_strong']};
    border-radius: 10px;
    padding: 9px 20px;
    min-width: 96px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#secondaryButton:hover {{
    background-color: {c['bg_hover']};
    border-color: {c['accent_hover']};
}}
QPushButton#secondaryButton:disabled {{
    color: {c['text_muted']};
}}
QPushButton#browseButton {{
    background-color: {c['bg_card']};
    color: {c['text_primary']};
    border: 1px solid {c['border_strong']};
    border-radius: 9px;
    padding: 9px 16px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#browseButton:hover {{
    background-color: {c['bg_hover']};
    border-color: {c['accent_hover']};
}}
#footerBar {{
    background-color: {c['bg_sidebar']};
    border-top: 1px solid {c['border']};
    border-bottom-right-radius: 14px;
}}
QDialog#uninstallDialog {{
    background-color: {c['bg_main']};
    border: 1px solid {c['border_strong']};
    border-radius: 14px;
}}
"""


def tr(lang: str, key: str, **kwargs) -> str:
    text = STRINGS.get(lang, STRINGS["en"]).get(key, key)
    return text.format(**kwargs) if kwargs else text


def format_bytes(value: int) -> str:
    size = float(value or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} GB"


class LanguageCard(QFrame):
    clicked = Signal(str)

    def __init__(self, code: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.code = code
        self.setObjectName("langCard")
        self.setProperty("selected", False)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(190, 96)
        self.setFocusPolicy(Qt.StrongFocus)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(3)
        self.title = QLabel("")
        self.title.setObjectName("langCardTitle")
        layout.addWidget(self.title)
        self.subtitle = QLabel("")
        self.subtitle.setObjectName("langCardSub")
        layout.addWidget(self.subtitle)
        layout.addStretch()

    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", bool(selected))
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.code)
        super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.clicked.emit(self.code)
        super().keyPressEvent(event)


class BrandPanel(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("brandPanel")
        self.setFixedWidth(230)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.steps: list[QLabel] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 30, 22, 20)
        layout.setSpacing(0)
        logo = QLabel()
        logo.setAlignment(Qt.AlignCenter)
        logo_path = Path(__file__).resolve().parent.parent / "assets" / "logo.png"
        if not logo_path.exists():
            logo_path = Path(getattr(sys, "_MEIPASS", "")) / "assets" / "logo.png"
        pixmap = QPixmap(str(logo_path))
        if not pixmap.isNull():
            logo.setPixmap(pixmap.scaled(128, 128, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        layout.addWidget(logo, 0, Qt.AlignHCenter)
        layout.addSpacing(10)
        title = QLabel("CellHub")
        title.setObjectName("brandTitle")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        self.subtitle = QLabel("")
        self.subtitle.setObjectName("brandSubtitle")
        self.subtitle.setAlignment(Qt.AlignCenter)
        self.subtitle.setWordWrap(True)
        layout.addWidget(self.subtitle)
        layout.addSpacing(12)
        self.version = QLabel(f"v{APP_VERSION}")
        self.version.setObjectName("versionChip")
        layout.addWidget(self.version, 0, Qt.AlignHCenter)
        layout.addSpacing(26)
        for _ in range(5):
            label = QLabel("")
            label.setObjectName("stepLabel")
            label.setProperty("state", "pending")
            layout.addWidget(label)
            layout.addSpacing(4)
            self.steps.append(label)
        layout.addStretch()
        footer = QLabel("github.com/cellonty/CellHub")
        footer.setObjectName("brandFooter")
        footer.setAlignment(Qt.AlignCenter)
        layout.addWidget(footer)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        width, height = self.width(), self.height()
        path = QPainterPath()
        path.moveTo(14, 0)
        path.lineTo(width, 0)
        path.lineTo(width, height)
        path.lineTo(14, height)
        path.quadTo(0, height, 0, height - 14)
        path.lineTo(0, 14)
        path.quadTo(0, 0, 14, 0)
        path.closeSubpath()
        painter.setClipPath(path)
        gradient = QLinearGradient(0, 0, 0, height)
        gradient.setColorAt(0.0, QColor("#172033"))
        gradient.setColorAt(0.55, QColor("#101725"))
        gradient.setColorAt(1.0, QColor("#0B0D12"))
        painter.fillRect(self.rect(), gradient)
        glow = QRadialGradient(115.0, 90.0, 180.0)
        glow.setColorAt(0.0, QColor(52, 114, 224, 70))
        glow.setColorAt(1.0, QColor(52, 114, 224, 0))
        painter.fillRect(self.rect(), glow)
        painter.setPen(QColor(125, 173, 255, 24))
        for y in range(30, height, 30):
            for x in range(18, width, 30):
                painter.drawPoint(x, y)
        painter.setPen(QColor(125, 173, 255, 40))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QRectF(33.0, 34.0, 164.0, 164.0))
        painter.drawEllipse(QRectF(15.0, 16.0, 200.0, 200.0))
        painter.end()

    def set_language(self, lang: str) -> None:
        self.subtitle.setText(tr(lang, "brand_subtitle"))

    def set_step(self, index: int) -> None:
        prefixes = {"done": "✓", "active": "●", "pending": "○"}
        for i, label in enumerate(self.steps):
            if i < index:
                state = "done"
            elif i == index:
                state = "active"
            else:
                state = "pending"
            label.setProperty("state", state)
            label.style().unpolish(label)
            label.style().polish(label)
            names = getattr(self, "_step_names", [])
            if i < len(names):
                label.setText(f"  {prefixes[state]}  {names[i]}")

    def set_step_labels(self, labels: list[str]) -> None:
        self._step_names = list(labels)
        for index, label in enumerate(self.steps):
            if index < len(self._step_names):
                label.setText(f"  ○  {self._step_names[index]}")


class TitleBar(QWidget):
    def __init__(self, window: "InstallerWindow"):
        super().__init__(window)
        self._window = window
        self._drag_offset: QPoint | None = None
        self.setObjectName("titleBar")
        self.setFixedHeight(42)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(30, 0, 10, 0)
        title = QLabel(f"CellHub Setup {APP_VERSION}")
        title.setObjectName("titleBarText")
        layout.addWidget(title)
        layout.addStretch()
        min_btn = QPushButton("–")
        min_btn.setObjectName("titleBtn")
        min_btn.setCursor(Qt.PointingHandCursor)
        min_btn.clicked.connect(window.showMinimized)
        layout.addWidget(min_btn)
        close_btn = QPushButton("×")
        close_btn.setObjectName("titleClose")
        close_btn.setProperty("class", "titleBtn")
        close_btn.setStyleSheet("QPushButton#titleClose { background: transparent; border: none; color: #9BA5B7; font-size: 18px; font-weight: 600; min-width: 32px; max-width: 32px; min-height: 30px; max-height: 30px; border-radius: 8px; padding: 0; } QPushButton#titleClose:hover { background-color: #FF6B81; color: #FFFFFF; }")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(window.request_close)
        layout.addWidget(close_btn)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self._window.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            self._window.move(event.globalPosition().toPoint() - self._drag_offset)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_offset = None
        super().mouseReleaseEvent(event)


class InstallWorker(QThread):
    progress = Signal(int, str)
    finished_install = Signal(bool, str, str)

    def __init__(self, target: Path, desktop: bool, language: str, log: Log):
        super().__init__()
        self.target = target
        self.desktop = desktop
        self.language = language
        self.log = log

    def run(self) -> None:
        try:
            uninstaller = Path(sys.executable) if getattr(sys, "frozen", False) else None
            info = perform_install(
                payload_root(),
                self.target,
                self.desktop,
                self.language,
                self.log,
                progress=lambda percent, text="": self.progress.emit(percent, text),
                uninstaller_source=uninstaller,
            )
            self.finished_install.emit(True, "", json.dumps(info))
        except InstallError as exc:
            self.log.write(f"install failed code={exc.code} detail={exc.detail}")
            self.finished_install.emit(False, exc.code, exc.detail)
        except Exception as exc:  # pragma: no cover - defensive
            self.log.write(f"install crashed: {exc}")
            self.finished_install.emit(False, "generic", str(exc))


class InstallerWindow(QWidget):
    def __init__(self, language: str = "en", opts: dict | None = None, log: Log | None = None):
        super().__init__()
        self.opts = opts or {}
        self.log = log or Log(self.opts.get("log"))
        self.setWindowTitle(tr(language, "window_title"))
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowSystemMenuHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(830, 570)
        self._drag_offset: QPoint | None = None
        self._language = language if language in ("ru", "en") else "en"
        self._page = 0
        self._installing = False
        self._installed = False
        self._worker: InstallWorker | None = None
        self._error_key = ""
        self._build()
        self.retranslate()
        self._initialize_defaults()
        self._set_page(0)
        if self.opts.get("autoinstall") and self.opts.get("dir"):
            self._target_override = Path(str(self.opts["dir"]))
            QTimer.singleShot(180, self._auto_install)

    # ---------- construction ----------
    def _build(self) -> None:
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        root = QFrame()
        root.setObjectName("installerRoot")
        outer.addWidget(root)
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        self.brand = BrandPanel()
        root_layout.addWidget(self.brand)

        right = QWidget()
        right.setObjectName("rightPanel")
        right.setAttribute(Qt.WA_StyledBackground, True)
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)
        right_layout.addWidget(TitleBar(self))

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(32, 4, 32, 10)
        content_layout.setSpacing(4)
        self.page_title = QLabel("")
        self.page_title.setObjectName("pageTitle")
        content_layout.addWidget(self.page_title)
        self.page_subtitle = QLabel("")
        self.page_subtitle.setObjectName("pageSubtitle")
        self.page_subtitle.setWordWrap(True)
        content_layout.addWidget(self.page_subtitle)
        content_layout.addSpacing(8)
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_language_page())
        self.stack.addWidget(self._build_license_page())
        self.stack.addWidget(self._build_folder_page())
        self.stack.addWidget(self._build_progress_page())
        self.stack.addWidget(self._build_finish_page())
        content_layout.addWidget(self.stack, 1)
        right_layout.addWidget(content, 1)

        footer = QFrame()
        footer.setObjectName("footerBar")
        footer.setAttribute(Qt.WA_StyledBackground, True)
        buttons = QHBoxLayout(footer)
        buttons.setContentsMargins(32, 13, 32, 15)
        buttons.setSpacing(10)
        self.back_btn = QPushButton("")
        self.back_btn.setObjectName("secondaryButton")
        self.back_btn.setCursor(Qt.PointingHandCursor)
        self.back_btn.clicked.connect(self.go_back)
        buttons.addWidget(self.back_btn)
        buttons.addStretch()
        self.cancel_btn = QPushButton("")
        self.cancel_btn.setObjectName("secondaryButton")
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.clicked.connect(self.request_close)
        buttons.addWidget(self.cancel_btn)
        self.next_btn = QPushButton("")
        self.next_btn.setObjectName("primaryButton")
        self.next_btn.setCursor(Qt.PointingHandCursor)
        self.next_btn.clicked.connect(self.go_next)
        buttons.addWidget(self.next_btn)
        right_layout.addWidget(footer)
        root_layout.addWidget(right, 1)

    def _build_language_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(12)
        cards = QHBoxLayout()
        cards.setSpacing(14)
        self.lang_cards: dict[str, LanguageCard] = {}
        for code in ("ru", "en"):
            card = LanguageCard(code)
            card.setFixedHeight(112)
            card.clicked.connect(self._select_language)
            self.lang_cards[code] = card
            cards.addWidget(card, 1)
        layout.addLayout(cards)
        layout.addStretch()
        self.lang_note = QLabel("")
        self.lang_note.setObjectName("hintText")
        self.lang_note.setWordWrap(True)
        layout.addWidget(self.lang_note)
        return page

    def _build_license_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(8)
        self.license_intro = QLabel("")
        self.license_intro.setObjectName("bodyText")
        self.license_intro.setWordWrap(True)
        layout.addWidget(self.license_intro)
        self.license_text = QPlainTextEdit()
        self.license_text.setObjectName("licenseText")
        self.license_text.setReadOnly(True)
        self.license_text.setPlainText(license_text())
        layout.addWidget(self.license_text, 1)
        self.accept_radio = QRadioButton("")
        self.decline_radio = QRadioButton("")
        self.license_group = QButtonGroup(self)
        self.license_group.addButton(self.accept_radio)
        self.license_group.addButton(self.decline_radio)
        self.accept_radio.toggled.connect(self._update_next_state)
        self.decline_radio.toggled.connect(self._update_next_state)
        layout.addWidget(self.accept_radio)
        layout.addWidget(self.decline_radio)
        return page

    def _build_folder_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(10)
        self.folder_label = QLabel("")
        self.folder_label.setObjectName("bodyText")
        layout.addWidget(self.folder_label)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.dir_edit = QLineEdit()
        self.dir_edit.textChanged.connect(self._update_folder_info)
        row.addWidget(self.dir_edit, 1)
        self.browse_btn = QPushButton("")
        self.browse_btn.setObjectName("browseButton")
        self.browse_btn.setCursor(Qt.PointingHandCursor)
        self.browse_btn.clicked.connect(self._browse)
        row.addWidget(self.browse_btn)
        layout.addLayout(row)
        self.desktop_check = QCheckBox("")
        self.desktop_check.setCursor(Qt.PointingHandCursor)
        layout.addSpacing(2)
        layout.addWidget(self.desktop_check)
        self.existing_hint = QLabel("")
        self.existing_hint.setObjectName("accentHint")
        self.existing_hint.setWordWrap(True)
        layout.addWidget(self.existing_hint)
        self.space_hint = QLabel("")
        self.space_hint.setObjectName("hintText")
        layout.addWidget(self.space_hint)
        self.folder_hint = QLabel("")
        self.folder_hint.setObjectName("hintText")
        self.folder_hint.setWordWrap(True)
        layout.addWidget(self.folder_hint)
        self.folder_error = QLabel("")
        self.folder_error.setObjectName("errorText")
        self.folder_error.setWordWrap(True)
        layout.addWidget(self.folder_error)
        layout.addStretch()
        return page

    def _build_progress_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 22, 0, 0)
        layout.setSpacing(8)
        self.progress_percent = QLabel("0%")
        self.progress_percent.setObjectName("progressPercent")
        layout.addWidget(self.progress_percent)
        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("installProgress")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(10)
        layout.addWidget(self.progress_bar)
        layout.addSpacing(6)
        self.progress_detail = QLabel("")
        self.progress_detail.setObjectName("bodyText")
        self.progress_detail.setWordWrap(True)
        layout.addWidget(self.progress_detail)
        self.progress_error = QLabel("")
        self.progress_error.setObjectName("errorText")
        self.progress_error.setWordWrap(True)
        self.progress_error.hide()
        layout.addWidget(self.progress_error)
        layout.addStretch()
        return page

    def _build_finish_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        icon = QLabel()
        icon.setObjectName("finishIcon")
        icon.setFixedSize(72, 72)
        icon.setAlignment(Qt.AlignCenter)
        check = Path(__file__).resolve().parent.parent / "assets" / "icons" / "check_green.png"
        if not check.exists():
            check = Path(getattr(sys, "_MEIPASS", "")) / "assets" / "icons" / "check_green.png"
        pixmap = QPixmap(str(check))
        if not pixmap.isNull():
            icon.setPixmap(pixmap.scaled(34, 34, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        layout.addWidget(icon, 0, Qt.AlignHCenter)
        layout.addSpacing(8)
        self.finish_title = QLabel("")
        self.finish_title.setObjectName("finishTitle")
        self.finish_title.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.finish_title)
        self.finish_subtitle = QLabel("")
        self.finish_subtitle.setObjectName("bodyText")
        self.finish_subtitle.setAlignment(Qt.AlignCenter)
        self.finish_subtitle.setWordWrap(True)
        layout.addWidget(self.finish_subtitle)
        self.finish_path = QLabel("")
        self.finish_path.setObjectName("hintText")
        self.finish_path.setAlignment(Qt.AlignCenter)
        self.finish_path.setWordWrap(True)
        layout.addWidget(self.finish_path)
        layout.addSpacing(8)
        self.run_check = QCheckBox("")
        self.run_check.setChecked(True)
        self.run_check.setCursor(Qt.PointingHandCursor)
        layout.addWidget(self.run_check, 0, Qt.AlignHCenter)
        return page

    # ---------- state ----------
    def _initialize_defaults(self) -> None:
        if not self.dir_edit.text().strip():
            existing = previous_install_dir() or default_install_dir()
            if self.opts.get("dir"):
                existing = Path(str(self.opts["dir"]))
            self.dir_edit.setText(str(existing))
            self.dir_edit.setCursorPosition(0)
        self.desktop_check.setChecked(
            previous_desktop_shortcut() if self.opts.get("desktop") is None else bool(self.opts.get("desktop"))
        )
        self._update_folder_info()

    def _select_language(self, code: str) -> None:
        if code not in ("ru", "en") or code == self._language:
            return
        self._language = code
        self.retranslate()

    def retranslate(self) -> None:
        lang = self._language
        self.setWindowTitle(tr(lang, "window_title"))
        self.brand.set_language(lang)
        self.brand.set_step_labels(tr(lang, "steps"))
        for code, card in self.lang_cards.items():
            card.title.setText(tr(lang, f"lang_{code}"))
            card.subtitle.setText(tr(lang, f"lang_{code}_sub"))
            card.set_selected(code == lang)
        self.lang_note.setText("")
        self.license_intro.setText(tr(lang, "license_intro"))
        self.accept_radio.setText(tr(lang, "accept"))
        self.decline_radio.setText(tr(lang, "decline"))
        self.folder_label.setText(tr(lang, "folder_label"))
        self.browse_btn.setText(tr(lang, "browse"))
        self.desktop_check.setText(tr(lang, "desktop_shortcut"))
        self.folder_hint.setText(tr(lang, "folder_hint"))
        self.finish_title.setText(tr(lang, "finish_title"))
        self.finish_subtitle.setText(tr(lang, "finish_subtitle"))
        self.run_check.setText(tr(lang, "run_app"))
        self._update_folder_info()
        self._retranslate_page()

    def _retranslate_page(self) -> None:
        lang = self._language
        titles = [
            ("language_title", "language_subtitle"),
            ("license_title", "license_subtitle"),
            ("folder_title", "folder_subtitle"),
            ("progress_title", "progress_subtitle"),
            ("finish_title", "finish_subtitle"),
        ]
        if self._page == 4:
            self.page_title.setText("")
            self.page_subtitle.setText("")
        else:
            tkey, skey = titles[self._page]
            self.page_title.setText(tr(lang, tkey))
            self.page_subtitle.setText(tr(lang, skey))
        if self._page == 0:
            self.next_btn.setText(tr(lang, "install") if False else tr(lang, "next"))
            self.back_btn.setVisible(False)
            self.cancel_btn.setText(tr(lang, "cancel"))
            self.next_btn.setVisible(True)
            self.next_btn.setEnabled(True)
        elif self._page == 1:
            self.next_btn.setText(tr(lang, "next"))
            self.next_btn.setEnabled(self.accept_radio.isChecked())
            self.back_btn.setVisible(True)
            self.back_btn.setText(tr(lang, "back"))
            self.cancel_btn.setText(tr(lang, "cancel"))
            self.next_btn.setVisible(True)
        elif self._page == 2:
            self.next_btn.setText(tr(lang, "install"))
            self.next_btn.setEnabled(True)
            self.back_btn.setVisible(True)
            self.back_btn.setText(tr(lang, "back"))
            self.cancel_btn.setText(tr(lang, "cancel"))
            self.next_btn.setVisible(True)
        elif self._page == 3:
            self.cancel_btn.setText(tr(lang, "cancel"))
            if self._installing:
                self.back_btn.setVisible(False)
                self.cancel_btn.setVisible(False)
                self.next_btn.setVisible(False)
            elif self._error_key:
                self.back_btn.setVisible(True)
                self.back_btn.setText(tr(lang, "back"))
                self.back_btn.setEnabled(True)
                self.cancel_btn.setVisible(True)
                self.cancel_btn.setEnabled(True)
                self.next_btn.setVisible(True)
                self.next_btn.setText(tr(lang, "retry"))
                self.next_btn.setEnabled(True)
            else:
                self.back_btn.setVisible(False)
                self.cancel_btn.setVisible(False)
                self.next_btn.setVisible(False)
        else:
            self.next_btn.setText(tr(lang, "finish"))
            self.next_btn.setVisible(True)
            self.next_btn.setEnabled(True)
            self.back_btn.setVisible(False)
            self.cancel_btn.setVisible(False)
        self.brand.set_step(self._page)

    def _set_page(self, index: int) -> None:
        self._page = index
        self.stack.setCurrentIndex(index)
        if index == 2:
            self._update_folder_info()
        if index == 3:
            self.progress_error.hide()
            self.progress_detail.setText(tr(self._language, "progress_preparing"))
        self._retranslate_page()

    def _update_next_state(self) -> None:
        if self._page == 1:
            self.next_btn.setEnabled(self.accept_radio.isChecked())

    def _update_folder_info(self) -> None:
        if not hasattr(self, "space_hint"):
            return
        lang = self._language
        target_text = self.dir_edit.text().strip() if hasattr(self, "dir_edit") else ""
        if not target_text:
            return
        target = Path(os.path.expandvars(target_text)).expanduser()
        status = validate_target(target)
        if status == "folder_not_empty":
            self.existing_hint.setText("")
            self.existing_hint.hide()
            self.folder_error.setText(tr(lang, "folder_error_not_empty"))
            self.folder_error.show()
        elif status == "folder_file":
            self.existing_hint.setText("")
            self.existing_hint.hide()
            self.folder_error.setText(tr(lang, "folder_error_file"))
            self.folder_error.show()
        elif status == "folder_invalid":
            self.existing_hint.setText("")
            self.existing_hint.hide()
            self.folder_error.setText(tr(lang, "folder_error_invalid"))
            self.folder_error.show()
        else:
            self.folder_error.setText("")
            self.folder_error.hide()
            existing = target.exists() and looks_like_cellhub_install(target)
            self.existing_hint.setText(tr(lang, "existing_hint") if existing else "")
            self.existing_hint.setVisible(existing)
            self.space_hint.setText("")
            try:
                probe = target
                while not probe.exists() and probe != probe.parent:
                    probe = probe.parent
                usage = shutil.disk_usage(probe)
                self.space_hint.setText(tr(lang, "space_hint", free=format_bytes(usage.free)))
                self.space_hint.show()
            except OSError:
                self.space_hint.hide()

    def _browse(self) -> None:
        start = self.dir_edit.text().strip() or str(default_install_dir())
        parent = Path(start)
        while not parent.exists() and parent != parent.parent:
            parent = parent.parent
        chosen = QFileDialog.getExistingDirectory(self, tr(self._language, "folder_label"), str(parent))
        if chosen:
            self.dir_edit.setText(str(Path(chosen) / APP_NAME) if Path(chosen).name.lower() != "cellhub" else str(Path(chosen)))
            self.dir_edit.setCursorPosition(0)
            self._update_folder_info()

    def _current_target(self) -> Path:
        return Path(os.path.expandvars(self.dir_edit.text().strip())).expanduser()

    # ---------- navigation ----------
    def go_next(self) -> None:
        if self._installing:
            return
        if self._page == 0:
            self._set_page(1)
        elif self._page == 1:
            if not self.accept_radio.isChecked():
                return
            self._set_page(2)
        elif self._page == 2:
            self._start_install()
        elif self._page == 3:
            if self._error_key:
                self._error_key = ""
                self.progress_error.hide()
                self._start_install()
        elif self._page == 4:
            self._finish_and_close()

    def go_back(self) -> None:
        if self._installing:
            return
        if self._page in (1, 2):
            self._set_page(self._page - 1)
        elif self._page == 3 and self._error_key:
            self._error_key = ""
            self.progress_error.hide()
            self._set_page(2)

    def request_close(self) -> None:
        if self._installing:
            return
        self.close()

    def _auto_install(self) -> None:
        target = Path(str(self.opts.get("dir") or self.dir_edit.text()))
        self.dir_edit.setText(str(target))
        self._update_folder_info()
        self._set_page(3)
        self._begin_worker(target)

    def _start_install(self) -> None:
        target = self._current_target()
        status = validate_target(target)
        if status == "folder_not_empty":
            self.folder_error.setText(tr(self._language, "folder_error_not_empty"))
            self.folder_error.show()
            return
        if status == "folder_file":
            self.folder_error.setText(tr(self._language, "folder_error_file"))
            self.folder_error.show()
            return
        if status == "folder_invalid":
            self.folder_error.setText(tr(self._language, "folder_error_invalid"))
            self.folder_error.show()
            return
        if not is_target_writable(target):
            if getattr(sys, "frozen", False) and os.name == "nt":
                answer = QMessageBox.warning(
                    self,
                    tr(self._language, "elevation_title"),
                    tr(self._language, "elevation_text"),
                    QMessageBox.Ok | QMessageBox.Cancel,
                )
                if answer == QMessageBox.Ok:
                    args = [
                        f"/DIR={target}",
                        f"/LANG={'russian' if self._language == 'ru' else 'english'}",
                        f"/DESKTOP={'1' if self.desktop_check.isChecked() else '0'}",
                        "/AUTOINSTALL",
                    ]
                    if launch_elevated(args):
                        QApplication.instance().quit()
                        return
            self.folder_error.setText(tr(self._language, "folder_error_no_access"))
            self.folder_error.show()
            return
        self._set_page(3)
        self._begin_worker(target)

    def _begin_worker(self, target: Path) -> None:
        self._installing = True
        self._error_key = ""
        self.next_btn.setVisible(False)
        self.back_btn.setVisible(False)
        self.cancel_btn.setVisible(False)
        self.progress_bar.setValue(0)
        self.progress_percent.setText("0%")
        self.progress_detail.setText(tr(self._language, "progress_preparing"))
        self.progress_error.hide()
        self._worker = InstallWorker(target, self.desktop_check.isChecked(), self._language, self.log)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_install.connect(self._on_finished)
        self._worker.start()

    def _on_progress(self, percent: int, key: str) -> None:
        self.progress_bar.setValue(max(0, min(100, percent)))
        self.progress_percent.setText(f"{max(0, min(100, percent))}%")
        lang = self._language
        text = tr(lang, f"progress_{key}") if tr(lang, f"progress_{key}") != f"progress_{key}" else tr(lang, "progress_copying")
        self.progress_detail.setText(text)

    def _on_finished(self, ok: bool, code: str, detail: str) -> None:
        self._installing = False
        if ok:
            self._installed = True
            self.progress_bar.setValue(100)
            self.progress_percent.setText("100%")
            self._set_page(4)
            self.finish_path.setText(tr(self._language, "finish_path", path=self._current_target()))
            return
        self._error_key = code or "generic"
        lang = self._language
        if code == "running":
            text = tr(lang, "error_running")
        elif code == "space":
            text = tr(lang, "error_space")
        elif code in ("payload_missing",):
            text = tr(lang, "error_payload")
        elif code in ("shortcut_failed",):
            text = tr(lang, "error_shortcut", error=detail)
        elif code in ("folder_not_empty", "folder_file", "folder_invalid"):
            text = tr(lang, f"folder_error_{code.replace('folder_', '')}")
        else:
            text = tr(lang, "error_generic", error=detail or code)
        self.progress_error.setText(f"{tr(lang, 'error_title')}: {text}")
        self.progress_error.show()
        self._retranslate_page()

    def _finish_and_close(self) -> None:
        if self.run_check.isChecked():
            exe = self._current_target() / APP_EXE
            if exe.is_file():
                try:
                    subprocess.Popen([str(exe)], cwd=str(exe.parent), close_fds=True)
                except OSError:
                    pass
        self.close()


class UninstallDialog(QDialog):
    def __init__(self, language: str, parent: QWidget | None = None):
        super().__init__(parent)
        self._language = language
        self.setObjectName("uninstallDialog")
        self.setWindowTitle(tr(language, "uninstall_title"))
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(460)
        self.setStyleSheet(build_qss())
        self._drag_offset: QPoint | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 22)
        layout.setSpacing(12)
        title = QLabel(tr(language, "uninstall_title"))
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        text = QLabel(tr(language, "uninstall_question"))
        text.setObjectName("bodyText")
        text.setWordWrap(True)
        layout.addWidget(text)
        buttons = QHBoxLayout()
        buttons.addStretch()
        no_btn = QPushButton(tr(language, "uninstall_no"))
        no_btn.setObjectName("secondaryButton")
        no_btn.clicked.connect(self.reject)
        buttons.addWidget(no_btn)
        yes_btn = QPushButton(tr(language, "uninstall_yes"))
        yes_btn.setObjectName("primaryButton")
        yes_btn.setStyleSheet("QPushButton#primaryButton { background-color: #FF6B81; color: #FFFFFF; } QPushButton#primaryButton:hover { background-color: #FF8798; }")
        yes_btn.clicked.connect(self.accept)
        buttons.addWidget(yes_btn)
        layout.addLayout(buttons)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_offset = None
        super().mouseReleaseEvent(event)
