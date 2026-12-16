from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from config import APP_DATA, COLORS
from i18n import LANGUAGE_NAMES, LANGUAGES, tr
from modules.files.game_paths import GamePathFinder


def section_title(text: str) -> QLabel:
    label = QLabel(text)
    label.setStyleSheet(f"color: {COLORS['text_primary']}; font-size: 14px; font-weight: 600;")
    return label


def hint(text: str) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 11px;")
    return label


def divider() -> QFrame:
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet(f"background-color: {COLORS['bg_card']}; border: none;")
    return line


class SettingsTab(QWidget):
    saved = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._build()

    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(18)
        scroll.setWidget(page)
        outer.addWidget(scroll, 1)

        layout.addWidget(section_title(tr("settings.game_folder")))
        path_row = QHBoxLayout()
        path_row.setSpacing(10)

        self.game_path_input = QLineEdit()
        self.game_path_input.setReadOnly(True)
        self.game_path_input.setMinimumHeight(36)
        self.game_path_input.setPlaceholderText(tr("settings.path.placeholder"))
        path_row.addWidget(self.game_path_input, 1)

        self.detect_btn = QPushButton(tr("settings.detect"))
        self.detect_btn.setMinimumHeight(36)
        self.detect_btn.clicked.connect(self.auto_detect)
        path_row.addWidget(self.detect_btn)

        self.browse_btn = QPushButton(tr("settings.browse"))
        self.browse_btn.setMinimumHeight(36)
        self.browse_btn.setObjectName("secondaryBtn")
        self.browse_btn.clicked.connect(self.browse)
        path_row.addWidget(self.browse_btn)
        layout.addLayout(path_row)
        layout.addWidget(hint(tr("settings.folder_hint")))

        layout.addWidget(divider())

        layout.addWidget(section_title(tr("settings.restore")))
        self.auto_restore_check = QCheckBox(tr("settings.auto_restore"))
        self.auto_restore_check.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 12px;"
        )
        layout.addWidget(self.auto_restore_check)
        layout.addWidget(hint(tr("settings.auto_restore_hint")))

        layout.addWidget(divider())

        layout.addWidget(section_title(tr("settings.data_folder")))
        data_row = QHBoxLayout()
        data_row.setSpacing(10)
        self.data_path_input = QLineEdit(str(APP_DATA))
        self.data_path_input.setReadOnly(True)
        self.data_path_input.setMinimumHeight(36)
        data_row.addWidget(self.data_path_input, 1)
        self.open_data_btn = QPushButton(tr("settings.open_folder"))
        self.open_data_btn.setMinimumHeight(36)
        self.open_data_btn.setObjectName("secondaryBtn")
        self.open_data_btn.clicked.connect(self.open_data_folder)
        data_row.addWidget(self.open_data_btn)
        layout.addLayout(data_row)
        layout.addWidget(hint(tr("settings.data_hint")))

        layout.addWidget(divider())

        layout.addWidget(section_title(tr("settings.language")))
        self.language_combo = QComboBox()
        self.language_combo.setMinimumHeight(36)
        self.language_combo.setMinimumWidth(220)
        for code in LANGUAGES:
            self.language_combo.addItem(LANGUAGE_NAMES[code], code)
        layout.addWidget(self.language_combo)
        layout.addWidget(hint(tr("settings.language.hint")))

        layout.addWidget(divider())

        layout.addWidget(section_title(tr("settings.sources")))
        layout.addWidget(hint(tr("settings.sources.text")))

        layout.addWidget(divider())

        layout.addWidget(section_title(tr("settings.about")))
        layout.addWidget(hint(tr("settings.about.text")))

        layout.addStretch()

        bottom = QHBoxLayout()
        bottom.addStretch()
        self.save_btn = QPushButton(tr("settings.save"))
        self.save_btn.setMinimumHeight(36)
        self.save_btn.setMinimumWidth(150)
        self.save_btn.clicked.connect(self.save)
        bottom.addWidget(self.save_btn)
        layout.addLayout(bottom)

    def open_data_folder(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(APP_DATA)))

    def auto_detect(self) -> None:
        found = GamePathFinder.find_epic_games_path()
        if found and GamePathFinder.validate_game_path(found):
            self.set_game_path(str(found))
            return
        QMessageBox.warning(self, tr("settings.not_found.title"), tr("settings.not_found.text"))

    def browse(self) -> None:
        selected = QFileDialog.getExistingDirectory(self, tr("settings.game_folder"), str(Path.home()))
        if not selected:
            return
        if GamePathFinder.validate_game_path(selected):
            self.set_game_path(selected)
            return
        QMessageBox.warning(self, tr("settings.invalid.title"), tr("settings.invalid.text"))

    def set_auto_restore(self, enabled: bool) -> None:
        self.auto_restore_check.setChecked(bool(enabled))

    def get_auto_restore(self) -> bool:
        return self.auto_restore_check.isChecked()

    def set_game_path(self, path: str) -> None:
        self.game_path_input.setText(str(path))

    def get_game_path(self) -> str:
        return self.game_path_input.text().strip()

    def set_language(self, code: str) -> None:
        index = self.language_combo.findData(code)
        if index >= 0:
            self.language_combo.setCurrentIndex(index)

    def get_language(self) -> str:
        return str(self.language_combo.currentData() or LANGUAGES[0])

    def save(self) -> None:
        from modules import storage

        settings_path = APP_DATA / "settings.json"
        settings = storage.load_settings(settings_path)
        settings["game_path"] = self.get_game_path()
        settings["language"] = self.get_language()
        settings["auto_restore"] = self.get_auto_restore()
        if not storage.save_settings(settings_path, settings):
            reason = storage.LAST_WRITE_ERROR or str(settings_path)
            QMessageBox.critical(
                self, tr("error.title"), tr("settings.save_failed", error=reason)
            )
            return
        self.saved.emit()
        QMessageBox.information(self, tr("settings.saved.title"), tr("settings.saved.text"))
