from __future__ import annotations

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QStackedWidget, QVBoxLayout, QWidget

from config import resource_path
from i18n import tr
from ui.styles import build_styles
from ui.theme import DEFAULT_THEME, apply_theme as apply_theme_palette
from ui.widgets.downloads_bar import DownloadsBar
from ui.widgets.help_tab import HelpTab
from ui.widgets.library_tab import LibraryTab
from ui.widgets.loading_screen import LoadingScreen
from ui.widgets.settings_tab import SettingsTab
from ui.widgets.sidebar import Sidebar
from ui.widgets.topbar import TopBar
from ui.widgets.workshop_tab import WorkshopTab

PAGE_META = {
    "workshop": ("nav.workshop", "workshop.subtitle", True, True, True, True),
    "library": ("nav.library", "library.subtitle", False, False, True, True),
    "help": ("nav.help", "help.subtitle", False, False, False, False),
    "settings": ("nav.settings", "settings.subtitle", False, False, False, False),
}


class MainWindow(QMainWindow):
    def __init__(self, settings: dict | None = None):
        super().__init__()
        settings = settings or {}
        apply_theme_palette(str(settings.get("theme") or DEFAULT_THEME))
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
        self.help_tab = HelpTab()
        self.settings_tab = SettingsTab()

        self._pages = {
            self.workshop_tab: (self.sidebar.workshop_btn, "workshop"),
            self.library_tab: (self.sidebar.library_btn, "library"),
            self.help_tab: (self.sidebar.help_btn, "help"),
            self.settings_tab: (self.sidebar.settings_btn, "settings"),
        }

        self.stacked = QStackedWidget()
        self.stacked.addWidget(self.workshop_tab)
        self.stacked.addWidget(self.library_tab)
        self.stacked.addWidget(self.help_tab)
        self.stacked.addWidget(self.settings_tab)

        self.loading_screen = LoadingScreen()
        self.content_stack = QStackedWidget()
        self.content_stack.addWidget(self.loading_screen)
        self.content_stack.addWidget(self.stacked)
        self.content_stack.setCurrentWidget(self.loading_screen)
        self.loading_screen.skip_btn.clicked.connect(self.finish_loading)

        self.downloads_bar = DownloadsBar()

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        right.addWidget(self.topbar)
        right.addWidget(self.content_stack, 1)
        right.addWidget(self.downloads_bar)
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
        self.sidebar.help_btn.clicked.connect(self.show_help_tab)
        self.sidebar.settings_btn.clicked.connect(self.show_settings_tab)
        self.settings_tab.theme_changed.connect(self.apply_theme)
        self.show_workshop_tab()

        if settings.get("game_path"):
            self.settings_tab.set_game_path(settings["game_path"])
        self.settings_tab.set_auto_restore(bool(settings.get("auto_restore", False)))
        self.settings_tab.set_language(str(settings.get("language") or "en"))
        self.settings_tab.set_theme(str(settings.get("theme") or DEFAULT_THEME))

    def apply_theme(self, name: str) -> None:
        apply_theme_palette(name)
        self.setStyleSheet(build_styles())
        for widget in self._theme_widgets():
            refresh = getattr(widget, "refresh_theme", None)
            if refresh is not None:
                refresh()

    def _theme_widgets(self) -> tuple:
        return (
            self.sidebar,
            self.topbar,
            self.workshop_tab,
            self.library_tab,
            self.help_tab,
            self.settings_tab,
            self.downloads_bar,
            self.loading_screen,
        )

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
        self.sidebar.set_active(button)
        if self.stacked.currentWidget() is widget:
            return
        self.stacked.setCurrentWidget(widget)

    def show_workshop_tab(self) -> None:
        self._switch_to(self.workshop_tab, self.sidebar.workshop_btn)

    def show_library_tab(self) -> None:
        self._switch_to(self.library_tab, self.sidebar.library_btn)

    def show_help_tab(self) -> None:
        self._switch_to(self.help_tab, self.sidebar.help_btn)

    def show_settings_tab(self) -> None:
        self._switch_to(self.settings_tab, self.sidebar.settings_btn)
