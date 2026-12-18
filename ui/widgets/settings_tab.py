from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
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
from modules import storage
from modules.files.game_paths import GamePathFinder
from ui.theme import DEFAULT_THEME, THEME_DARK, THEME_LIGHT, apply_theme, normalize_theme

SETTINGS_PATH = APP_DATA / "settings.json"


def build_settings_styles() -> str:
    c = COLORS
    return f"""
#settingsPage {{
    background-color: {c['bg_main']};
}}
#settingsCard {{
    background-color: {c['bg_card']};
    border: 1px solid {c['border']};
    border-radius: 14px;
}}
#cardTitle {{
    color: {c['text_primary']};
    font-size: 15px;
    font-weight: 700;
}}
#cardHint {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#aboutVersion {{
    color: {c['text_muted']};
    font-size: 11px;
    font-weight: 600;
}}
#themeSwitch {{
    background-color: {c['bg_input']};
    border: 1px solid {c['border']};
    border-radius: 10px;
}}
QPushButton#themeOption {{
    background-color: transparent;
    color: {c['text_secondary']};
    border: none;
    border-radius: 8px;
    padding: 7px 18px;
    font-size: 12px;
    font-weight: 650;
}}
QPushButton#themeOption:hover {{ color: {c['text_primary']}; }}
QPushButton#themeOption:checked {{
    background-color: {c['bg_card']};
    color: {c['text_primary']};
    border: 1px solid {c['border_strong']};
}}
#fieldLabel {{
    color: {c['text_primary']};
    font-size: 13px;
    font-weight: 600;
}}
#pageFooter {{
    background-color: {c['bg_sidebar']};
    border-top: 1px solid {c['border']};
}}
"""


class SettingsTab(QWidget):
    saved = Signal()
    theme_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("settingsPage")
        self._theme = DEFAULT_THEME
        self._build()
        self.refresh_theme()

    def _card(self, title_text: str, hint_text: str = "") -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("settingsCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        title = QLabel(title_text)
        title.setObjectName("cardTitle")
        layout.addWidget(title)
        if hint_text:
            hint = QLabel(hint_text)
            hint.setObjectName("cardHint")
            hint.setWordWrap(True)
            layout.addWidget(hint)
        return card, layout

    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)

        page = QWidget()
        page.setStyleSheet("background: transparent;")
        self.page_layout = QVBoxLayout(page)
        self.page_layout.setContentsMargins(28, 22, 28, 22)
        self.page_layout.setSpacing(16)
        scroll.setWidget(page)
        outer.addWidget(scroll, 1)

        appearance, layout = self._card(tr("settings.appearance"), tr("settings.theme.hint"))
        theme_row = QHBoxLayout()
        theme_row.setSpacing(12)
        theme_label = QLabel(tr("settings.theme"))
        theme_label.setObjectName("fieldLabel")
        theme_row.addWidget(theme_label)
        theme_row.addStretch()

        self.theme_switch = QWidget()
        self.theme_switch.setObjectName("themeSwitch")
        switch_layout = QHBoxLayout(self.theme_switch)
        switch_layout.setContentsMargins(4, 4, 4, 4)
        switch_layout.setSpacing(4)
        self.dark_btn = QPushButton(tr("settings.theme.dark"))
        self.dark_btn.setObjectName("themeOption")
        self.dark_btn.setCheckable(True)
        self.dark_btn.setCursor(Qt.PointingHandCursor)
        self.dark_btn.clicked.connect(lambda: self._select_theme(THEME_DARK))
        self.light_btn = QPushButton(tr("settings.theme.light"))
        self.light_btn.setObjectName("themeOption")
        self.light_btn.setCheckable(True)
        self.light_btn.setCursor(Qt.PointingHandCursor)
        self.light_btn.clicked.connect(lambda: self._select_theme(THEME_LIGHT))
        switch_layout.addWidget(self.dark_btn)
        switch_layout.addWidget(self.light_btn)
        theme_row.addWidget(self.theme_switch)
        layout.addLayout(theme_row)

        language_row = QHBoxLayout()
        language_row.setSpacing(12)
        language_label = QLabel(tr("settings.language"))
        language_label.setObjectName("fieldLabel")
        language_row.addWidget(language_label)
        language_row.addStretch()
        self.language_combo = QComboBox()
        self.language_combo.setMinimumHeight(36)
        self.language_combo.setMinimumWidth(220)
        for code in LANGUAGES:
            self.language_combo.addItem(LANGUAGE_NAMES[code], code)
        language_row.addWidget(self.language_combo)
        layout.addLayout(language_row)
        language_hint = QLabel(tr("settings.language.hint"))
        language_hint.setObjectName("cardHint")
        language_hint.setWordWrap(True)
        layout.addWidget(language_hint)
        self.page_layout.addWidget(appearance)

        folder, layout = self._card(tr("settings.game_folder"), tr("settings.folder_hint"))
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
        self.browse_btn.setObjectName("secondaryBtn")
        self.browse_btn.setMinimumHeight(36)
        self.browse_btn.clicked.connect(self.browse)
        path_row.addWidget(self.browse_btn)
        layout.addLayout(path_row)
        self.page_layout.addWidget(folder)

        restore, layout = self._card(tr("settings.restore"), tr("settings.auto_restore_hint"))
        self.auto_restore_check = QCheckBox(tr("settings.auto_restore"))
        layout.addWidget(self.auto_restore_check)
        self.page_layout.addWidget(restore)

        data, layout = self._card(tr("settings.data_folder"), tr("settings.data_hint"))
        data_row = QHBoxLayout()
        data_row.setSpacing(10)
        self.data_path_input = QLineEdit(str(APP_DATA))
        self.data_path_input.setReadOnly(True)
        self.data_path_input.setMinimumHeight(36)
        data_row.addWidget(self.data_path_input, 1)
        self.open_data_btn = QPushButton(tr("settings.open_folder"))
        self.open_data_btn.setObjectName("secondaryBtn")
        self.open_data_btn.setMinimumHeight(36)
        self.open_data_btn.clicked.connect(self.open_data_folder)
        data_row.addWidget(self.open_data_btn)
        layout.addLayout(data_row)
        self.page_layout.addWidget(data)

        about, layout = self._card(tr("settings.about"))
        title = QLabel(tr("settings.sources"))
        title.setObjectName("fieldLabel")
        layout.addWidget(title)
        sources = QLabel(tr("settings.sources.text"))
        sources.setObjectName("cardHint")
        sources.setWordWrap(True)
        layout.addWidget(sources)
        about_text = QLabel(tr("settings.about.text"))
        about_text.setObjectName("cardHint")
        about_text.setWordWrap(True)
        layout.addWidget(about_text)
        self.version_label = QLabel(tr("settings.version", version=storage.APP_VERSION))
        self.version_label.setObjectName("aboutVersion")
        layout.addWidget(self.version_label)
        self.page_layout.addWidget(about)

        self.page_layout.addStretch()

        footer = QWidget()
        footer.setObjectName("pageFooter")
        bottom = QHBoxLayout(footer)
        bottom.setContentsMargins(28, 12, 28, 12)
        bottom.addStretch()
        self.save_btn = QPushButton(tr("settings.save"))
        self.save_btn.setMinimumHeight(38)
        self.save_btn.setMinimumWidth(160)
        self.save_btn.clicked.connect(self.save)
        bottom.addWidget(self.save_btn)
        outer.addWidget(footer)

        self._sync_theme_buttons()

    def refresh_theme(self) -> None:
        self.setStyleSheet(build_settings_styles())

    def _sync_theme_buttons(self) -> None:
        self.dark_btn.setChecked(self._theme == THEME_DARK)
        self.light_btn.setChecked(self._theme == THEME_LIGHT)

    def _select_theme(self, name: str) -> None:
        chosen = normalize_theme(name)
        apply_theme(chosen)
        self._theme = chosen
        self._sync_theme_buttons()
        settings = storage.load_settings(SETTINGS_PATH)
        settings["theme"] = chosen
        storage.save_settings(SETTINGS_PATH, settings)
        self.theme_changed.emit(chosen)

    def set_theme(self, name: str) -> None:
        self._theme = normalize_theme(name)
        self._sync_theme_buttons()

    def get_theme(self) -> str:
        return self._theme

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
        settings = storage.load_settings(SETTINGS_PATH)
        settings["game_path"] = self.get_game_path()
        settings["language"] = self.get_language()
        settings["auto_restore"] = self.get_auto_restore()
        settings["theme"] = self._theme
        if not storage.save_settings(SETTINGS_PATH, settings):
            reason = storage.LAST_WRITE_ERROR or str(SETTINGS_PATH)
            QMessageBox.critical(
                self, tr("error.title"), tr("settings.save_failed", error=reason)
            )
            return
        self.saved.emit()
