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

from config import APP_DATA, BACKUP_DIR, COLORS, MAPS_DIR
from i18n import LANGUAGE_NAMES, LANGUAGES, tr
from modules import storage
from modules.files.game_paths import GamePathFinder
from ui.icons import icon, icon_size

SETTINGS_PATH = APP_DATA / "settings.json"


def build_settings_styles() -> str:
    c = COLORS
    return f"""
#settingsPage {{
    background-color: {c['bg_main']};
}}
#settingsCard {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {c['bg_card']}, stop:1 {c['bg_card_alt']});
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
#fieldLabel {{
    color: {c['text_primary']};
    font-size: 13px;
    font-weight: 600;
}}
#updateStatus {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#updateStatus[tone="success"] {{ color: {c['success']}; font-weight: 600; }}
#updateStatus[tone="accent"] {{ color: {c['link']}; font-weight: 600; }}
#updateStatus[tone="error"] {{ color: {c['error']}; font-weight: 600; }}
QPushButton#updateButton {{
    background-color: {c['bg_hover']};
    color: {c['text_primary']};
    border: 1px solid {c['border_strong']};
    border-radius: 9px;
    padding: 8px 16px;
    font-size: 12px;
    font-weight: 650;
}}
QPushButton#updateButton:hover {{
    border-color: {c['accent']};
    color: {c['link']};
}}
QPushButton#updateButton:disabled {{
    color: {c['text_muted']};
}}
#pageFooter {{
    background-color: {c['bg_sidebar']};
    border-top: 1px solid {c['border']};
}}
"""


class SettingsTab(QWidget):
    saved = Signal()
    check_updates_requested = Signal()
    export_requested = Signal()
    import_requested = Signal()
    clear_cache_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("settingsPage")
        self._build()
        self.setStyleSheet(build_settings_styles())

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

        general, layout = self._card(tr("settings.general"))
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
        self.page_layout.addWidget(general)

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
        self.browse_btn.setIcon(icon("folder_gray"))
        self.browse_btn.setIconSize(icon_size(15))
        self.browse_btn.setMinimumHeight(36)
        self.browse_btn.clicked.connect(self.browse)
        path_row.addWidget(self.browse_btn)
        layout.addLayout(path_row)
        self.page_layout.addWidget(folder)

        restore, layout = self._card(tr("settings.restore"), tr("settings.auto_restore_hint"))
        self.auto_restore_check = QCheckBox(tr("settings.auto_restore"))
        layout.addWidget(self.auto_restore_check)
        self.auto_start_check = QCheckBox(tr("settings.auto_start"))
        layout.addWidget(self.auto_start_check)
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
        self.open_data_btn.setIcon(icon("folder_gray"))
        self.open_data_btn.setIconSize(icon_size(15))
        self.open_data_btn.setMinimumHeight(36)
        self.open_data_btn.clicked.connect(self.open_data_folder)
        data_row.addWidget(self.open_data_btn)
        layout.addLayout(data_row)

        shortcuts = QHBoxLayout()
        shortcuts.setSpacing(8)
        for key, target in (
            ("settings.folder.maps", MAPS_DIR),
            ("settings.folder.backups", BACKUP_DIR),
            ("settings.folder.previews", APP_DATA / "previews"),
        ):
            button = QPushButton(tr(key))
            button.setObjectName("secondaryBtn")
            button.setMinimumHeight(32)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(
                lambda _checked=False, path=target: QDesktopServices.openUrl(
                    QUrl.fromLocalFile(str(path))
                )
            )
            shortcuts.addWidget(button)
        shortcuts.addStretch()
        layout.addLayout(shortcuts)

        backup_row = QHBoxLayout()
        backup_row.setSpacing(8)
        self.export_btn = QPushButton(tr("backup.export.button"))
        self.export_btn.setObjectName("secondaryBtn")
        self.export_btn.setMinimumHeight(34)
        self.export_btn.setCursor(Qt.PointingHandCursor)
        self.export_btn.clicked.connect(self.export_requested.emit)
        backup_row.addWidget(self.export_btn)
        self.import_btn = QPushButton(tr("backup.import.button"))
        self.import_btn.setObjectName("secondaryBtn")
        self.import_btn.setMinimumHeight(34)
        self.import_btn.setCursor(Qt.PointingHandCursor)
        self.import_btn.clicked.connect(self.import_requested.emit)
        backup_row.addWidget(self.import_btn)
        backup_row.addStretch()
        layout.addLayout(backup_row)

        cache_row = QHBoxLayout()
        self.clear_cache_btn = QPushButton(tr("settings.clear_cache.button"))
        self.clear_cache_btn.setObjectName("secondaryBtn")
        self.clear_cache_btn.setMinimumHeight(34)
        self.clear_cache_btn.setCursor(Qt.PointingHandCursor)
        self.clear_cache_btn.clicked.connect(self.clear_cache_requested.emit)
        cache_row.addWidget(self.clear_cache_btn)
        cache_row.addStretch()
        layout.addLayout(cache_row)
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

        update_row = QHBoxLayout()
        update_row.setSpacing(12)
        self.check_updates_btn = QPushButton(tr("update.check"))
        self.check_updates_btn.setObjectName("updateButton")
        self.check_updates_btn.setIcon(icon("refresh_gray"))
        self.check_updates_btn.setIconSize(icon_size(15))
        self.check_updates_btn.setCursor(Qt.PointingHandCursor)
        self.check_updates_btn.setMinimumHeight(34)
        self.check_updates_btn.clicked.connect(self.check_updates_requested.emit)
        update_row.addWidget(self.check_updates_btn)
        self.update_status_label = QLabel("")
        self.update_status_label.setObjectName("updateStatus")
        update_row.addWidget(self.update_status_label, 1)
        layout.addLayout(update_row)
        self.page_layout.addWidget(about)

        self.page_layout.addStretch()

        footer = QWidget()
        footer.setObjectName("pageFooter")
        bottom = QHBoxLayout(footer)
        bottom.setContentsMargins(28, 12, 28, 12)
        bottom.addStretch()
        self.save_btn = QPushButton(tr("settings.save"))
        self.save_btn.setIcon(icon("check_white"))
        self.save_btn.setIconSize(icon_size(15))
        self.save_btn.setMinimumHeight(38)
        self.save_btn.setMinimumWidth(160)
        self.save_btn.clicked.connect(self.save)
        bottom.addWidget(self.save_btn)
        outer.addWidget(footer)

    def set_update_status(self, text: str, tone: str = "muted") -> None:
        self.update_status_label.setText(text)
        self.update_status_label.setProperty("tone", tone)
        self.update_status_label.style().unpolish(self.update_status_label)
        self.update_status_label.style().polish(self.update_status_label)

    def set_checking_updates(self, checking: bool) -> None:
        self.check_updates_btn.setEnabled(not checking)
        self.check_updates_btn.setText(
            tr("update.checking") if checking else tr("update.check")
        )
        self.check_updates_btn.setIcon(icon("refresh_link" if checking else "refresh_gray"))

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

    def set_auto_start(self, enabled: bool) -> None:
        self.auto_start_check.setChecked(bool(enabled))

    def get_auto_start(self) -> bool:
        return self.auto_start_check.isChecked()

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
        settings["auto_start"] = self.get_auto_start()
        settings.pop("theme", None)
        if not storage.save_settings(SETTINGS_PATH, settings):
            reason = storage.LAST_WRITE_ERROR or str(SETTINGS_PATH)
            QMessageBox.critical(
                self, tr("error.title"), tr("settings.save_failed", error=reason)
            )
            return
        self.saved.emit()
