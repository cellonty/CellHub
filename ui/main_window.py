from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from config import resource_path
from i18n import tr
from ui.styles import build_styles
from ui.animations import reveal_page
from ui.widgets.downloads_tab import DownloadsTab
from ui.widgets.help_tab import HelpTab
from ui.widgets.history_tab import HistoryTab
from ui.widgets.library_tab import LibraryTab
from ui.widgets.loading_screen import LoadingScreen
from ui.widgets.settings_tab import SettingsTab
from ui.widgets.sidebar import Sidebar
from ui.widgets.topbar import TopBar
from ui.widgets.workshop_tab import WorkshopTab

PAGE_META = {
    "workshop": ("nav.workshop", "workshop.subtitle", True, True, True, True),
    "library": ("nav.library", "library.subtitle", False, False, True, True),
    "history": ("nav.history", "history.subtitle", False, False, False, False),
    "downloads": ("nav.downloads", "downloads.subtitle", False, False, False, False),
    "help": ("nav.help", "help.subtitle", False, False, False, False),
    "settings": ("nav.settings", "settings.subtitle", False, False, False, False),
}


class MainWindow(QMainWindow):
    def __init__(self, settings: dict | None = None):
        super().__init__()
        settings = settings or {}
        self.setWindowTitle(tr("app.title"))
        icon_path = resource_path("assets", "logo.ico")
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.resize(1400, 900)
        self.setStyleSheet(build_styles())

        self.sidebar = Sidebar()
        self.topbar = TopBar()
        self.workshop_tab = WorkshopTab()
        self.library_tab = LibraryTab()
        self.history_tab = HistoryTab()
        self.downloads_tab = DownloadsTab()
        self.help_tab = HelpTab()
        self.settings_tab = SettingsTab()

        self._pages = {
            self.workshop_tab: (self.sidebar.workshop_btn, "workshop"),
            self.library_tab: (self.sidebar.library_btn, "library"),
            self.history_tab: (self.sidebar.history_btn, "history"),
            self.downloads_tab: (None, "downloads"),
            self.help_tab: (self.sidebar.help_btn, "help"),
            self.settings_tab: (self.sidebar.settings_btn, "settings"),
        }

        self.stacked = QStackedWidget()
        self.stacked.addWidget(self.workshop_tab)
        self.stacked.addWidget(self.library_tab)
        self.stacked.addWidget(self.history_tab)
        self.stacked.addWidget(self.downloads_tab)
        self.stacked.addWidget(self.help_tab)
        self.stacked.addWidget(self.settings_tab)

        self.loading_screen = LoadingScreen()
        self.content_stack = QStackedWidget()
        self.content_stack.addWidget(self.loading_screen)
        self.content_stack.addWidget(self.stacked)
        self.content_stack.setCurrentWidget(self.loading_screen)
        self.loading_screen.skip_btn.clicked.connect(self.finish_loading)

        self.downloads_button = QPushButton(tr("nav.downloads"))
        self.downloads_button.setObjectName("downloadsDock")
        self.downloads_button.setCursor(Qt.PointingHandCursor)
        self.downloads_button.setMinimumHeight(38)
        self.downloads_button.setIcon(QIcon(str(resource_path("assets", "icons", "download_gray.png"))))
        self.downloads_button.setIconSize(QSize(18, 18))
        self.downloads_button.setText(tr("downloads.dock.empty"))
        self.downloads_button.setToolTip(tr("downloads.dock.hint"))

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        right.addWidget(self.topbar)
        right.addWidget(self.content_stack, 1)
        right.addWidget(self.downloads_button)
        right_widget = QWidget()
        right_widget.setLayout(right)

        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.sidebar)
        layout.addWidget(right_widget)
        central = QWidget()
        central.setLayout(layout)
        self.setCentralWidget(central)

        self.sidebar.workshop_btn.clicked.connect(self.show_workshop_tab)
        self.sidebar.library_btn.clicked.connect(self.show_library_tab)
        self.sidebar.history_btn.clicked.connect(self.show_history_tab)
        self.sidebar.help_btn.clicked.connect(self.show_help_tab)
        self.sidebar.settings_btn.clicked.connect(self.show_settings_tab)
        self.downloads_button.clicked.connect(self.show_downloads_tab)
        self.show_workshop_tab()

        if settings.get("game_path"):
            self.settings_tab.set_game_path(settings["game_path"])
        self.settings_tab.set_auto_restore(bool(settings.get("auto_restore", False)))
        self.settings_tab.set_auto_start(bool(settings.get("auto_start", False)))
        self.settings_tab.set_language(str(settings.get("language") or "en"))

    def set_loading_progress(self, percent: float, loaded: int = 0, estimate: int = 0) -> None:
        self.loading_screen.set_progress(percent, loaded, estimate)
        if percent >= 100:
            self.finish_loading()

    def finish_loading(self) -> None:
        if self.content_stack.currentWidget() is self.loading_screen:
            self.content_stack.setCurrentWidget(self.stacked)

    def _switch_to(self, widget, button) -> None:
        page_key = None
        for candidate, (candidate_button, key) in self._pages.items():
            if candidate is widget:
                page_key = key
                button = candidate_button
                break
        if page_key is not None:
            title_key, subtitle_key, show_search, show_sort, show_status, show_play = PAGE_META[page_key]
            self.topbar.set_page(tr(title_key), tr(subtitle_key))
            self.topbar.search_input.setVisible(show_search)
            self.topbar.sort_combo.setVisible(show_sort)
            self.topbar.status_badge.setVisible(show_status)
            self.topbar.play_btn.setVisible(show_play)
        if button is not None:
            self.sidebar.set_active(button)
        else:
            self.sidebar.clear_active()
        if self.stacked.currentWidget() is widget:
            return
        self.stacked.setCurrentWidget(widget)
        self.stacked.currentWidget().setFocus()

    def show_workshop_tab(self) -> None:
        self._switch_to(self.workshop_tab, self.sidebar.workshop_btn)

    def show_library_tab(self) -> None:
        self._switch_to(self.library_tab, self.sidebar.library_btn)

    def show_history_tab(self) -> None:
        self._switch_to(self.history_tab, self.sidebar.history_btn)

    def show_downloads_tab(self) -> None:
        self._switch_to(self.downloads_tab, None)

    def update_downloads_dock(self, items: list[dict]) -> None:
        active = [item for item in items if str(item.get("status")) in {
            "queued", "preparing", "downloading", "extracting"
        }]
        if not items:
            self.downloads_button.setText(tr("downloads.dock.empty"))
            self.downloads_button.setToolTip(tr("downloads.dock.hint"))
            self.downloads_button.setProperty("active", False)
        elif active:
            primary = active[0]
            name = str(primary.get("name") or "")
            progress = int(float(primary.get("progress") or 0))
            self.downloads_button.setText(
                tr("downloads.dock.active", name=name, percent=progress, count=len(active))
            )
            self.downloads_button.setToolTip(tr("downloads.dock.hint"))
            self.downloads_button.setProperty("active", True)
        else:
            self.downloads_button.setText(tr("downloads.dock.done", count=len(items)))
            self.downloads_button.setToolTip(tr("downloads.dock.hint"))
            self.downloads_button.setProperty("active", False)
        self.downloads_button.style().unpolish(self.downloads_button)
        self.downloads_button.style().polish(self.downloads_button)

    def show_help_tab(self) -> None:
        self._switch_to(self.help_tab, self.sidebar.help_btn)

    def show_settings_tab(self) -> None:
        self._switch_to(self.settings_tab, self.sidebar.settings_btn)

    def show_details(self, dialog) -> None:
        previous = self.stacked.currentWidget()
        if not isinstance(previous, type(dialog)):
            self._details_previous = previous
        dialog.setWindowFlags(Qt.Widget)
        dialog.setParent(self.stacked)
        self.stacked.addWidget(dialog)
        self.stacked.setCurrentWidget(dialog)
        reveal_page(dialog, duration=180)
        dialog.finished.connect(lambda *_: self.close_details(dialog))

    def close_details(self, dialog) -> None:
        previous = getattr(self, "_details_previous", None)
        if self.stacked.currentWidget() is dialog:
            self.stacked.setCurrentWidget(previous or self.workshop_tab)
        self.stacked.removeWidget(dialog)
        dialog.deleteLater()
