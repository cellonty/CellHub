from __future__ import annotations

import asyncio
import atexit
import hashlib
import json
import logging
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import aiohttp
from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import QApplication, QMessageBox

from config import APP_DATA, BACKUP_DIR, MAPS_DIR
from modules import data_backup, storage, updater
from i18n import DEFAULT_LANGUAGE, get_language, set_language, tr
from modules.api.bakkesplugins import BakkesPluginsSource
from modules.api.lethamyr import LethamyrSource
from modules.download.manager import DownloadManager
from modules.favorites import FavoritesStore
from modules.history import DownloadHistory
from modules.files.backup import SlotManager, MapFileManager, slot_display_name, suggest_slot
from modules.files.game_paths import GamePathFinder
from modules.files.preview_cache import PreviewCache
from modules.files.slot_report import build_slot_report
from modules.process.monitor import ProcessMonitor
from ui.main_window import MainWindow
from ui.widgets.map_details_dialog import MapDetailsDialog
from ui.widgets.update_dialog import UpdateDialog
from ui.widgets.slot_dialog import SlotDialog
from ui.widgets.slot_report_dialog import SlotReportDialog

def sha1_file(path: Path) -> str:
    digest = hashlib.sha1()
    with open(path, "rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def configure_logging() -> None:
    handlers: list[logging.Handler] = []
    candidates = [APP_DATA / "app.log"]

    candidates.append(Path(tempfile.gettempdir()) / "CellHub" / "app.log")
    for path in candidates:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            handlers.append(logging.FileHandler(path, encoding="utf-8"))
            break
        except OSError:
            continue
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=handlers or [logging.NullHandler()],
    )


configure_logging()
logger = logging.getLogger(__name__)

SETTINGS_FILE = APP_DATA / "settings.json"
GAME_START_TIMEOUT = 150
CATALOG_CACHE_TTL = 6 * 3600
MAX_CONCURRENT_DOWNLOADS = 2
SORT_VALUES = ("trending", "new", "rating", "downloads", "name")


class AsyncWorker(QObject):
    progress_signal = Signal(str, str, float)
    transfer_signal = Signal(str, object)
    catalog_progress = Signal(float, int, int)
    previews_ready = Signal()
    library_ready = Signal()
    error_signal = Signal(str, str)
    success_signal = Signal(str)
    maps_loaded_signal = Signal(list)
    details_loaded_signal = Signal(str, object)
    update_checked = Signal(object, bool)
    update_progress = Signal(float, str)
    update_downloaded = Signal(bool, str)

    def __init__(self):
        super().__init__()
        self.loop: asyncio.AbstractEventLoop | None = None
        self._pending: list = []

    def run(self) -> None:
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        queued, self._pending = self._pending, []
        for coroutine in queued:
            self.loop.create_task(coroutine)
        try:
            self.loop.run_forever()
        finally:
            self.loop.close()

    def stop(self) -> None:
        for coroutine in self._pending:
            coroutine.close()
        self._pending.clear()
        if self.loop and self.loop.is_running():

            def shutdown() -> None:
                tasks = [task for task in asyncio.all_tasks(self.loop) if not task.done()]
                for task in tasks:
                    task.cancel()
                if tasks:
                    self.loop.call_later(0.4, self.loop.stop)
                else:
                    self.loop.stop()

            self.loop.call_soon_threadsafe(shutdown)

    def submit(self, coroutine) -> None:
        if self.loop is not None and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(coroutine, self.loop)
        else:
            self._pending.append(coroutine)


class AppController(QObject):
    def __init__(self, window: MainWindow, worker: AsyncWorker, thread: QThread):
        super().__init__()
        self.window = window
        self.worker = worker
        self.thread = thread
        self.slots = SlotManager(None, BACKUP_DIR)
        self.map_manager = MapFileManager(MAPS_DIR, self.slots)
        self.download_manager = DownloadManager()
        self.process_monitor = ProcessMonitor()
        self.preview_cache = PreviewCache(APP_DATA / "previews")
        self.game_path: Path | None = None
        self._catalog: list[dict] = []
        self._catalog_loaded = False
        self._catalog_loading = False
        self._last_publish = 0.0
        self._published_once = False
        self._download_limit: asyncio.Semaphore | None = None
        self._query = ""
        self._sort_by = "trending"
        self._pending_query = ""
        self._details_dialog: MapDetailsDialog | None = None
        self.favorites = FavoritesStore(APP_DATA / "favorites.json")
        self.history = DownloadHistory(APP_DATA / "history.json")
        self._filter_source = "all"
        self._filter_favorites = False
        self._filter_library = False
        self._update_info: dict | None = None
        self._update_dialog: UpdateDialog | None = None
        self._update_checking = False

        self.window.workshop_tab.set_preview_lookup(
            lambda item: self.preview_cache.display_path(item.get("preview_url") or "")
        )

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(500)
        self._search_timer.timeout.connect(self._on_timer_search)

        self._connect_signals()
        self._initialize()

    def _connect_signals(self) -> None:
        self.worker.progress_signal.connect(self._on_download_progress)
        self.worker.error_signal.connect(self._on_error)
        self.worker.success_signal.connect(self._on_download_success)
        self.worker.maps_loaded_signal.connect(self._on_maps_loaded)
        self.worker.details_loaded_signal.connect(self._on_details_loaded)
        self.window.workshop_tab.download_requested.connect(self._on_download_requested)
        self.window.workshop_tab.details_requested.connect(self._on_details_requested)
        self.window.topbar.search_changed.connect(self._on_search_changed)
        self.window.topbar.sort_changed.connect(self._on_sort_changed)
        self.window.topbar.play_requested.connect(self._on_play_requested)
        self.window.library_tab.activate_requested.connect(self._on_activate_requested)
        self.window.library_tab.delete_requested.connect(self._on_delete_requested)
        self.window.library_tab.restore_requested.connect(self._on_restore_requested)
        self.window.library_tab.import_requested.connect(self._on_import_requested)
        self.window.library_tab.details_requested.connect(self._on_library_details_requested)
        self.window.settings_tab.saved.connect(self._on_settings_saved)
        self.window.downloads_tab.cancel_requested.connect(self._on_download_cancelled)
        self.window.downloads_tab.clear_requested.connect(self._on_downloads_cleared)
        self.worker.transfer_signal.connect(self._on_download_transfer)
        self.worker.library_ready.connect(self._refresh_library)
        self.worker.update_checked.connect(self._on_update_checked)
        self.worker.update_progress.connect(self._on_update_progress)
        self.worker.update_downloaded.connect(self._on_update_downloaded)
        self.window.workshop_tab.favorite_toggled.connect(self._on_favorite_toggled)
        self.window.workshop_tab.source_changed.connect(self._on_source_filter_changed)
        self.window.workshop_tab.favorites_only_changed.connect(self._on_favorites_filter_changed)
        self.window.workshop_tab.in_library_only_changed.connect(self._on_library_filter_changed)
        self.window.history_tab.redownload_requested.connect(self._on_download_requested)
        self.window.history_tab.clear_requested.connect(self._on_history_cleared)
        self.window.settings_tab.check_updates_requested.connect(self._on_check_updates_clicked)
        self.window.sidebar.update_requested.connect(self._on_update_badge_clicked)
        self.window.library_tab.check_slots_requested.connect(self._on_check_slots)
        self.window.settings_tab.export_requested.connect(self._on_export_data)
        self.window.settings_tab.import_requested.connect(self._on_import_data)
        self.window.settings_tab.clear_cache_requested.connect(self._on_clear_cache)
        self._install_shortcuts()

    def _install_shortcuts(self) -> None:
        from PySide6.QtGui import QKeySequence, QShortcut

        self._shortcuts = []
        mapping = {
            "Ctrl+F": self._focus_search,
            "Ctrl+1": self.window.show_workshop_tab,
            "Ctrl+2": self.window.show_library_tab,
            "Ctrl+3": self.window.show_downloads_tab,
            "Ctrl+4": self.window.show_history_tab,
            "Ctrl+5": self.window.show_help_tab,
            "Ctrl+6": self.window.show_settings_tab,
            "F5": self._on_random_map,
        }
        for keys, callback in mapping.items():
            shortcut = QShortcut(QKeySequence(keys), self.window)
            shortcut.activated.connect(callback)
            self._shortcuts.append(shortcut)

    def _focus_search(self) -> None:
        self.window.show_workshop_tab()
        self.window.topbar.search_input.setFocus()
        self.window.topbar.search_input.selectAll()

    def _on_random_map(self) -> None:
        items = self._filtered()
        if not items:
            self.window.topbar.set_status(tr("status.no_maps"), "warning")
            return
        item = random.choice(items)
        self.window.topbar.set_status(tr("status.random_map", name=str(item.get("name") or "")), "success")
        self._on_details_requested(str(item.get("uid")))

    def _on_check_slots(self) -> None:
        report = build_slot_report(self.map_manager)
        dialog = SlotReportDialog(report, self.window)
        dialog.exec()

    def _on_export_data(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        default = str(Path.home() / f"CellHub-backup-{datetime.now().strftime('%Y%m%d')}.json")
        path, _ = QFileDialog.getSaveFileName(
            self.window, tr("backup.export.title"), default, tr("backup.filter") + " (*.json)"
        )
        if not path:
            return
        payload = data_backup.build_export(
            list(self.favorites.all()),
            self.history.entries(),
            self.map_manager.get_all_maps(),
            storage.load_settings(SETTINGS_FILE),
        )
        if data_backup.export_to_file(path, payload):
            QMessageBox.information(
                self.window,
                tr("backup.export.title"),
                tr("backup.export.done", count=len(payload["favorites"]), file=Path(path).name),
            )
        else:
            QMessageBox.critical(self.window, tr("error.title"), tr("backup.export.failed"))

    def _on_import_data(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        path, _ = QFileDialog.getOpenFileName(
            self.window, tr("backup.import.title"), str(Path.home()), tr("backup.filter") + " (*.json)"
        )
        if not path:
            return
        data, reason = data_backup.parse_import(path)
        if data is None:
            QMessageBox.warning(self.window, tr("backup.import.title"), tr("backup.import.invalid", reason=reason))
            return
        answer = QMessageBox.question(
            self.window,
            tr("backup.import.title"),
            tr("backup.import.question", favorites=len(data["favorites"]), history=len(data["history"])),
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        merged_favorites = data_backup.merge_favorites(self.favorites.all(), data["favorites"])
        for uid in sorted(merged_favorites - self.favorites.all()):
            self.favorites.toggle(uid)
        merged_history = data_backup.merge_history(self.history.entries(), data["history"])
        self.history._entries = merged_history
        self.history._save()
        self.window.workshop_tab.set_favorites(self.favorites.all())
        if self._catalog_loaded:
            self._apply_filter()
        self._refresh_history()
        QMessageBox.information(self.window, tr("backup.import.title"), tr("backup.import.done"))

    def _on_clear_cache(self) -> None:
        answer = QMessageBox.question(
            self.window,
            tr("settings.clear_cache.title"),
            tr("settings.clear_cache.question"),
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        cache_file = APP_DATA / "catalog_cache.json"
        removed = False
        try:
            if cache_file.exists():
                cache_file.unlink()
                removed = True
        except OSError:
            pass
        QMessageBox.information(
            self.window,
            tr("settings.clear_cache.title"),
            tr("settings.clear_cache.done") if removed else tr("settings.clear_cache.nothing"),
        )

    def _initialize(self) -> None:
        startup_settings = storage.load_settings(SETTINGS_FILE)
        saved_sort = str(startup_settings.get("sort_by") or "trending")
        if saved_sort in SORT_VALUES:
            self._sort_by = saved_sort
            combo = self.window.topbar.sort_combo
            combo.blockSignals(True)
            combo.setCurrentIndex(SORT_VALUES.index(saved_sort))
            combo.blockSignals(False)
        stored = str(startup_settings.get("game_path") or "")
        if stored and GamePathFinder.validate_game_path(stored):
            self._set_game_root(Path(stored))
            self.window.settings_tab.set_game_path(stored)
            logger.info("Using saved game path: %s", stored)
        else:
            found = GamePathFinder.find_epic_games_path()
            if found:
                self._set_game_root(found)
                self.window.settings_tab.set_game_path(str(found))
                logger.info("Game path found: %s", found)
                self._persist_setting("game_path", str(found))

        issues = self.map_manager.reconcile_slots()
        for issue in issues:
            logger.warning(
                "Slot %s of %s: %s", issue.get("slot"), issue.get("name"), issue.get("state")
            )
        self.map_manager.rebuild_index()
        self._refresh_library()
        if issues:
            self.window.topbar.set_status(
                tr("status.slots_changed", count=len(issues)), "warning"
            )
        self._repair_library_previews()
        self._refresh_protection_status()
        if self.game_path and self.process_monitor.is_rocket_league_running():
            if self.slots.customized_slots():
                self._start_process_monitoring()
                self._watch_game_process()
        self.window.workshop_tab.set_favorites(self.favorites.all())
        self._refresh_history()
        self.check_updates()
        self._run_search()

    @staticmethod
    def _persist_setting(key: str, value) -> None:
        settings = storage.load_settings(SETTINGS_FILE)
        if settings.get(key) == value:
            return
        settings[key] = value
        storage.save_settings(SETTINGS_FILE, settings)

    def _set_game_root(self, path: Path | None) -> None:
        self.game_path = path
        self.slots.game_root = path

    def _refresh_protection_status(self) -> None:
        running = self.process_monitor.is_rocket_league_running()
        self.window.topbar.set_play_state(running)
        active = self.map_manager.active_owners()
        if not active:
            self.window.topbar.set_status(tr("status.original"), "success")
        elif len(active) == 1:
            self.window.topbar.set_status(tr("status.custom"), "warning")
        else:
            self.window.topbar.set_status(tr("status.custom_count", count=len(active)), "warning")

    def _on_maps_loaded(self, maps: list) -> None:
        self.window.workshop_tab.set_maps(maps)

    def _run_search(self, query: str = "", sort_by: str = "trending", force_reload: bool = False) -> None:
        self._query = query
        self._sort_by = sort_by
        if not query and not force_reload:
            settings = storage.load_settings(SETTINGS_FILE)
            settings["last_query"] = query
            settings["sort_by"] = sort_by
            storage.save_settings(SETTINGS_FILE, settings)
        self.window.workshop_tab.set_loading(True)

        if self._catalog_loaded and not force_reload:
            self._apply_filter()
            if query and len(self._filtered()) < 5:
                self._remote_search(query)
            return

        if self._catalog_loading:
            return
        self._catalog_loading = True
        self._reload_catalog(query, sort_by)

    def _remote_search(self, query: str) -> None:
        async def run() -> None:
            try:
                async with BakkesPluginsSource() as source:
                    extra = await source.search_maps(query=query, limit=30)
            except Exception as exc:
                logger.warning("Remote search failed: %s", exc)
                return
            if not extra:
                return
            known = {str(item.get("id")) for item in self._catalog}
            added = [item for item in extra if str(item.get("id")) not in known]
            if not added:
                return
            self._catalog.extend(added)
            self.worker.maps_loaded_signal.emit(list(self._filtered()))

        self.worker.submit(run())

    def _catalog_cache_path(self) -> Path:
        return APP_DATA / "catalog_cache.json"

    def _load_catalog_cache(self) -> dict | None:
        path = self._catalog_cache_path()
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict) or not data.get("bakkes") and not data.get("leth"):
            return None
        return data

    def _save_catalog_cache(self, bakkes_items: list[dict], leth_items: list[dict]) -> None:
        payload = {
            "saved_at": datetime.now().isoformat(),
            "bakkes": bakkes_items,
            "leth": leth_items,
        }
        try:
            path = self._catalog_cache_path()
            temp = path.with_suffix(".tmp")
            temp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            os.replace(temp, path)
        except OSError as exc:
            logger.debug("Catalog cache save failed: %s", exc)

    @staticmethod
    def _merge_by_id(cached: list[dict], fresh: list[dict]) -> list[dict]:
        merged = {str(item.get("id")): item for item in cached if item.get("id")}
        merged.update({str(item.get("id")): item for item in fresh if item.get("id")})
        return list(merged.values())

    def _reload_catalog(self, query: str, sort_by: str) -> None:
        self._published_once = False
        state: dict[str, list[dict]] = {"bakkes": [], "leth": []}
        cached = self._load_catalog_cache() or {}
        pages: dict[str, tuple[int, int]] = {"bakkes": (0, 1), "leth": (0, 1)}
        totals: dict[str, int | None] = {"bakkes": None, "leth": None}
        per_page = {"bakkes": 24, "leth": 16}

        def report_progress(
            name: str, page: int, total: int, total_items: int | None = None
        ) -> None:
            pages[name] = (page, max(total, page))
            if total_items:
                totals[name] = total_items
            loaded = len(state["bakkes"]) + len(state["leth"])
            estimate = sum(
                totals[key] or pages[key][1] * per_page[key] for key in pages
            )
            percent = min(99.0, loaded / max(1, estimate) * 100.0)
            self.worker.catalog_progress.emit(percent, loaded, estimate)

        def publish(force: bool = False) -> None:
            if not force and self._published_once:
                return
            now = time.monotonic()
            if not force and now - self._last_publish < 1.0:
                return
            self._published_once = True
            merged: list[dict] = []
            index_by_name: dict[str, int] = {}
            for bucket in (state["bakkes"], state["leth"]):
                for item in bucket:
                    key = self._normalize_name(item.get("name") or "")
                    if not key:
                        continue
                    if key in index_by_name:
                        entry = merged[index_by_name[key]]
                        sources = entry.setdefault("also_sources", [])
                        if item.get("source") not in sources and item.get("source") != entry.get("source"):
                            sources.append(item.get("source"))
                        continue
                    index_by_name[key] = len(merged)
                    entry = dict(item)
                    entry["uid"] = f"{entry.get('source')}-{entry.get('id')}"
                    merged.append(entry)
            if not merged:
                return
            self._last_publish = now
            self._catalog = merged
            self._catalog_loaded = True
            self.worker.maps_loaded_signal.emit(list(self._filtered()))

        if cached.get("bakkes") or cached.get("leth"):
            state["bakkes"] = list(cached.get("bakkes") or [])
            state["leth"] = list(cached.get("leth") or [])
            totals["bakkes"] = totals["bakkes"] or len(state["bakkes"])
            totals["leth"] = totals["leth"] or len(state["leth"])
            self._published_once = True
            publish(force=True)
            self.worker.catalog_progress.emit(
                100.0,
                len(state["bakkes"]) + len(state["leth"]),
                len(state["bakkes"]) + len(state["leth"]),
            )
            try:
                age = datetime.now() - datetime.fromisoformat(str(cached.get("saved_at") or ""))
                fresh = age.total_seconds() < CATALOG_CACHE_TTL
            except ValueError:
                fresh = False
            if fresh:
                logger.info("Using cached catalog, %s maps", len(self._catalog))
                return

        async def load() -> None:
            async def bakkes() -> None:
                try:
                    async with BakkesPluginsSource() as source:
                        state["bakkes"] = await source.fetch_catalog(
                            limit=600,
                            progress_callback=lambda items, page, total, total_items=None: _publish_bucket(
                                "bakkes", items, page, total, total_items
                            ),
                        )
                except Exception as exc:
                    logger.warning("bakkesplugins catalog failed: %s", exc)
                publish()

            async def lethamyr() -> None:
                try:
                    async with LethamyrSource() as source:
                        state["leth"] = await source.fetch_catalog(
                            limit=400,
                            progress_callback=lambda items, page, total, total_items=None: _publish_bucket(
                                "leth", items, page, total, total_items
                            ),
                        )
                except Exception as exc:
                    logger.warning("lethamyr catalog failed: %s", exc)
                publish()

            def _publish_bucket(
                name: str, items: list[dict], page: int, total: int, total_items=None
            ) -> None:
                state[name] = items
                report_progress(name, page, total, total_items)
                publish()

            try:
                await asyncio.gather(bakkes(), lethamyr())
            finally:
                self._catalog_loading = False
            state["bakkes"] = self._merge_by_id(list(cached.get("bakkes") or []), state["bakkes"])
            state["leth"] = self._merge_by_id(list(cached.get("leth") or []), state["leth"])
            self._save_catalog_cache(state["bakkes"], state["leth"])
            publish(force=True)
            self.worker.catalog_progress.emit(100.0, len(self._catalog), len(self._catalog))

            visible = [str(item.get("preview_url") or "") for item in self._filtered()]
            rest = [str(item.get("preview_url") or "") for item in self._catalog]
            urls = visible + rest
            missing = any(url and not self.preview_cache.thumb_path(url).exists() for url in urls)
            if missing:
                await self.preview_cache.warm(
                    urls,
                    on_progress=lambda done, total: self.worker.previews_ready.emit(),
                    step=8,
                )

        self.worker.submit(load())

    def _filtered(self) -> list[dict]:
        query = self._normalize_name(self._query)
        items = self._catalog
        if query:
            items = [
                item
                for item in items
                if query in self._normalize_name(str(item.get("name") or ""))
                or query in self._normalize_name(str(item.get("author") or ""))
            ]
        if self._filter_source != "all":
            source = self._filter_source
            items = [
                item
                for item in items
                if str(item.get("source")) == source
                or source in (item.get("also_sources") or [])
            ]
        if self._filter_favorites:
            favorites = self.favorites.all()
            items = [item for item in items if str(item.get("uid")) in favorites]
        if self._filter_library:
            installed = self.map_manager.installed_names()
            items = [
                item
                for item in items
                if self._normalize_name(str(item.get("name") or "")) in installed
            ]
        return self._sorted(items)

    def _sorted(self, items: list[dict]) -> list[dict]:
        if self._sort_by == "name":
            return sorted(items, key=lambda item: str(item.get("name") or "").lower())
        if self._sort_by == "rating":
            return sorted(
                items,
                key=lambda item: (
                    float(item.get("rating") or 0),
                    int(item.get("subscriptions") or 0),
                ),
                reverse=True,
            )
        if self._sort_by == "downloads":
            return sorted(
                items, key=lambda item: int(item.get("subscriptions") or 0), reverse=True
            )
        if self._sort_by == "new":
            return list(items)
        return sorted(
            items,
            key=lambda item: (
                float(item.get("rating") or 0),
                int(item.get("subscriptions") or 0),
            ),
            reverse=True,
        )

    def _apply_filter(self) -> None:
        self.window.workshop_tab.set_maps(self._filtered())

    @staticmethod
    def _normalize_name(value: str) -> str:
        return re.sub(r"[^\w]+", "", (value or "").lower())

    def _on_search_changed(self, text: str) -> None:
        self._pending_query = text
        self._search_timer.start()

    def _on_timer_search(self) -> None:
        self._run_search(self._pending_query, self._sort_by)

    def _on_sort_changed(self, _sort_text: str) -> None:
        index = self.window.topbar.sort_combo.currentIndex()
        sort_by = SORT_VALUES[index] if 0 <= index < len(SORT_VALUES) else "trending"
        settings = storage.load_settings(SETTINGS_FILE)
        settings["sort_by"] = sort_by
        storage.save_settings(SETTINGS_FILE, settings)
        self._run_search(self._query, sort_by)

    def _on_source_filter_changed(self, source: str) -> None:
        self._filter_source = source if source in ("bakkesplugins", "lethamyr") else "all"
        if self._catalog_loaded:
            self._apply_filter()

    def _on_favorites_filter_changed(self, only: bool) -> None:
        self._filter_favorites = bool(only)
        if self._catalog_loaded:
            self._apply_filter()

    def _on_library_filter_changed(self, only: bool) -> None:
        self._filter_library = bool(only)
        if self._catalog_loaded:
            self._apply_filter()

    def _on_favorite_toggled(self, uid: str) -> None:
        state = self.favorites.toggle(uid)
        self.window.workshop_tab.set_favorites(self.favorites.all())
        dialog = self._details_dialog
        if dialog is not None and dialog.uid == uid:
            dialog.set_favorite(state)
        if self._filter_favorites and self._catalog_loaded:
            self._apply_filter()

    def _on_download_requested(self, uid: str, name: str) -> None:
        uid = str(uid)
        map_data = self.window.workshop_tab.get_map(uid) or {}
        item_id = str(map_data.get("id") or uid)
        if self.download_manager.is_downloading(uid):
            return
        if not self.download_manager.add_download(uid, name):
            return
        self.download_manager.set_active(uid)
        self.window.workshop_tab.update_download_state(uid, 0, "queued")

        self._refresh_downloads_bar()

        async def download() -> None:
            def progress(value: float, status: str, downloaded: int = 0, total: int = 0) -> None:
                self.worker.progress_signal.emit(uid, status, value)
                if downloaded or total:
                    self.worker.transfer_signal.emit(
                        uid,
                        {"downloaded": downloaded, "total": total, "progress": value},
                    )

            def cancelled() -> bool:
                return self.download_manager.is_cancelled(uid)

            if self._download_limit is None:
                self._download_limit = asyncio.Semaphore(MAX_CONCURRENT_DOWNLOADS)
            async with self._download_limit:
                try:
                    logger.info("Download started: %s (%s)", name, item_id)
                    self.worker.progress_signal.emit(uid, "preparing", 0.0)
                    files = None
                    info: dict = {}
                    map_dir = MAPS_DIR / item_id
                    source_error = ""
                    try:
                        files, source_error, info = await self._download_direct(
                            map_data, item_id, name, progress, cancelled
                        )
                    except Exception as exc:
                        logger.warning("Direct download failed: %s", exc)
                        source_error = str(exc)

                    if files is None and not cancelled():
                        try:
                            files, _, info, found_dir = await self._download_by_name(
                                name, progress, cancelled
                            )
                            if found_dir is not None:
                                map_dir = found_dir
                        except Exception as exc:
                            logger.warning("Name-match download failed: %s", exc)

                    if cancelled():
                        self.download_manager.update_progress(uid, 0.0, "cancelled")
                        self.worker.progress_signal.emit(uid, "cancelled", 0.0)
                        return

                    if files is None:
                        self.download_manager.update_progress(uid, 0.0, "error")
                        self.window.workshop_tab.update_download_state(uid, 0, "error")
                        message = source_error or tr("error.not_found_anywhere", name=name)
                        self.worker.error_signal.emit(uid, message)
                        return

                    await self._save_downloaded_map(map_dir, info, map_data, name)
                    self.worker.success_signal.emit(uid)
                except Exception as exc:
                    logger.exception("Download crashed: %s", exc)
                    self.download_manager.update_progress(uid, 0.0, "error", error=str(exc))
                    self.window.workshop_tab.update_download_state(uid, 0, "error")
                    self.worker.error_signal.emit(uid, tr("error.download_failed", name=name))
                finally:
                    self.download_manager.set_inactive(uid)

        self.worker.submit(download())

    async def _download_direct(self, map_data: dict, item_id: str, name: str, progress, cancelled):
        source = str(map_data.get("source") or "")
        if source == "bakkesplugins":
            async with BakkesPluginsSource() as client:
                info = await client.get_map_info(item_id)
                if not info:
                    return None, tr("error.source_busy", name=name), {}
                if not info.get("versions"):
                    return None, tr("error.no_version", name=name), {}
                latest = client.latest_version(info)
                if not latest:
                    return None, tr("error.no_version", name=name), {}
                files = await client.download_map_zip(
                    latest["download_url"], MAPS_DIR / item_id, progress, cancelled
                )
                return files, "", info
        if source == "lethamyr":
            async with LethamyrSource() as client:
                files = await client.download_map(
                    f"https://lethamyr.com/maps/{item_id}/download",
                    MAPS_DIR / item_id,
                    progress,
                    cancelled,
                )
                try:
                    info = await client.get_map_info(item_id)
                except Exception:
                    info = {}
                return files, "", info or {}
        return None, "", {}

    async def _download_by_name(self, name: str, progress, cancelled):
        for source_class in (BakkesPluginsSource, LethamyrSource):
            if cancelled():
                return None, "", {}, None
            try:
                async with source_class() as client:
                    found = await client.find_map_by_name(name)
                    if not found:
                        continue
                    found_id = str(found["id"])
                    info: dict = {}
                    if isinstance(client, BakkesPluginsSource):
                        info = await client.get_map_info(found_id) or {}
                        if not info.get("versions"):
                            continue
                        latest = client.latest_version(info)
                        if not latest:
                            continue
                        files = await client.download_map_zip(
                            latest["download_url"], MAPS_DIR / found_id, progress, cancelled
                        )
                    else:
                        files = await client.download_map(
                            f"https://lethamyr.com/maps/{found_id}/download",
                            MAPS_DIR / found_id,
                            progress,
                            cancelled,
                        )
                        try:
                            info = await client.get_map_info(found_id) or {}
                        except Exception:
                            info = {}
                    if files:
                        return files, "", info, MAPS_DIR / found_id
            except Exception as exc:
                logger.warning("Name match via %s failed: %s", source_class.__name__, exc)
        return None, "", {}, None

    async def _save_downloaded_map(
        self, map_dir: Path, info_data: dict, map_data: dict, name: str
    ) -> None:
        map_dir = Path(map_dir)
        map_dir.mkdir(parents=True, exist_ok=True)

        info = dict(info_data or {})
        info.update(
            {
                "id": map_dir.name,
                "name": info.get("name") or name,
                "author": info.get("author") or map_data.get("author") or "Unknown",
                "downloaded_at": datetime.now().isoformat(),
            }
        )
        preview_url = str(map_data.get("preview_url") or info.get("preview_url") or "")
        if preview_url:
            try:
                async with aiohttp.ClientSession() as session:
                    cached = await self.preview_cache.fetch(session, preview_url)
                if cached is not None:
                    shutil.copy2(cached, map_dir / "preview.jpg")
            except Exception as exc:
                logger.debug("Preview copy failed: %s", exc)
        self.map_manager.save_map_info(map_dir.name, info)

    def _on_details_requested(self, uid: str) -> None:
        map_data = self.window.workshop_tab.get_map(uid)
        if map_data is None:
            return
        item_id = str(map_data.get("id") or uid)
        preview_path = None
        preview_url = str(map_data.get("preview_url") or "")
        if preview_url:
            preview_path = self.preview_cache.local_path(preview_url) or self.preview_cache.display_path(preview_url)

        dialog = MapDetailsDialog(map_data, preview_path, self.window)
        dialog.download_requested.connect(self._on_download_requested)
        dialog.favorite_toggled.connect(self._on_favorite_toggled)
        dialog.set_favorite(self.favorites.is_favorite(uid))
        installed = self.map_manager.installed_names()
        if self._normalize_name(str(map_data.get("name") or "")) in installed:
            dialog.set_downloaded()
        if self._details_dialog is not None:
            self._details_dialog.close()
        self._details_dialog = dialog
        dialog.finished.connect(lambda: self._clear_details(dialog))
        self.window.show_details(dialog)

        async def load_details() -> None:
            details = await self._fetch_details(map_data, item_id)
            if details is None:
                details = {
                    "id": item_id,
                    "name": map_data.get("name"),
                    "author": map_data.get("author"),
                    "rating": float(map_data.get("rating") or 0),
                    "subscriptions": int(map_data.get("subscriptions") or 0),
                }
            gallery: list[Path] = []
            if preview_path is not None:
                gallery.append(preview_path)
            cover_url = preview_url or str(details.get("preview_url") or "")
            if cover_url:
                try:
                    async with aiohttp.ClientSession() as session:
                        cached = await self.preview_cache.fetch(session, cover_url)
                    if cached is not None:
                        gallery = [cached]
                except Exception as exc:
                    logger.debug("Details preview fetch failed: %s", exc)
            details["gallery_paths"] = gallery
            self.worker.details_loaded_signal.emit(uid, details)

        self.worker.submit(load_details())

    async def _fetch_details(self, map_data: dict, item_id: str) -> dict | None:
        source = str(map_data.get("source") or "bakkesplugins")
        card_rating = float(map_data.get("rating") or 0)
        card_subs = int(map_data.get("subscriptions") or 0)
        try:
            if source == "bakkesplugins":
                async with BakkesPluginsSource() as client:
                    info = await client.get_map_info(item_id)
                    if not info:
                        return None
                    latest = client.latest_version(info) or {}
                    return {
                        "id": item_id,
                        "name": info.get("name"),
                        "author": info.get("author"),
                        "author_url": info.get("author_url", ""),
                        "rating": float(info.get("rating") or card_rating),
                        "ratings_count": int(info.get("ratings_count") or 0),
                        "preview_url": info.get("preview_url") or map_data.get("preview_url") or "",
                        "file_size": latest.get("file_size", ""),
                        "posted": info.get("created", ""),
                        "updated": latest.get("release_date") or info.get("updated", ""),
                        "subscribers": card_subs,
                        "favorites": 0,
                        "visitors": 0,
                        "tags": [],
                        "description_html": self._escape_description(info.get("description")),
                        "url": info.get("url"),
                    }
            if source == "lethamyr":
                async with LethamyrSource() as client:
                    info = await client.get_map_info(item_id)
                    if not info:
                        return None
                    description = self._escape_description(info.get("description"))
                    settings = self._escape_description(info.get("recommended_settings"))
                    if settings:
                        description += f"<br><br><b>Recommended settings:</b> {settings}"
                    return {
                        "id": item_id,
                        "name": info.get("name"),
                        "author": info.get("author"),
                        "author_url": "",
                        "rating": card_rating,
                        "ratings_count": 0,
                        "preview_url": (info.get("preview_url") or "").strip()
                        or str(map_data.get("preview_url") or ""),
                        "file_size": "",
                        "posted": "",
                        "updated": "",
                        "subscribers": card_subs,
                        "favorites": 0,
                        "visitors": int(map_data.get("views") or 0),
                        "tags": [],
                        "description_html": description,
                        "url": info.get("url"),
                    }
            return None
        except Exception as exc:
            logger.warning("Details fetch failed: %s", exc)
            return None

    @staticmethod
    def _escape_description(value: str | None) -> str:
        import html as html_module

        return html_module.escape(value or "").replace("\n", "<br>")

    def _clear_details(self, dialog: MapDetailsDialog) -> None:
        if self._details_dialog is dialog:
            self._details_dialog = None
        dialog.deleteLater()

    def _on_details_loaded(self, uid: str, details: dict) -> None:
        dialog = self._details_dialog
        if dialog is None or dialog.uid != uid:
            return
        dialog.populate(details)
        gallery = details.get("gallery_paths") or []
        if gallery:
            dialog.set_gallery(gallery)

    def _on_play_requested(self) -> None:
        if self.process_monitor.is_rocket_league_running():
            QMessageBox.information(
                self.window, tr("game.already_running.title"), tr("game.already_running.text")
            )
            self.window.topbar.set_play_state(True)
            return
        if not self.game_path:
            QMessageBox.warning(self.window, tr("error.title"), tr("error.path_not_set"))
            return
        ok, message = GamePathFinder.launch_game(self.game_path)
        if not ok:
            QMessageBox.critical(self.window, tr("error.launch"), message)
            return
        logger.info("Game launched: %s", message)
        self.window.topbar.set_play_state(True)
        self._start_process_monitoring()
        self._watch_game_process()

    def _watch_game_process(self) -> None:
        state = {"seen_running": False, "deadline": time.monotonic() + GAME_START_TIMEOUT}

        def check() -> None:
            running = self.process_monitor.is_rocket_league_running()
            if running:
                state["seen_running"] = True
                self.window.topbar.set_play_state(True)
                QTimer.singleShot(2000, check)
                return

            if not state["seen_running"]:
                if time.monotonic() < state["deadline"]:
                    QTimer.singleShot(1000, check)
                    return
                logger.info("Game did not start within %s s, files left untouched", GAME_START_TIMEOUT)
                self.window.topbar.set_play_state(False)
                return

            self.window.topbar.set_play_state(False)
            if self._auto_restore_enabled() and self.slots.customized_slots():
                restored = self.map_manager.deactivate_all()
                if restored:
                    logger.info("Game closed, %s original slot(s) restored", restored)
            self._refresh_protection_status()
            self._refresh_library()

        QTimer.singleShot(1500, check)

    def _on_activate_requested(self, item_id: str) -> None:
        if not self.game_path:
            QMessageBox.warning(self.window, tr("error.title"), tr("error.no_game_path"))
            return

        available = self.slots.available_slots()
        if not available:
            QMessageBox.warning(self.window, tr("error.title"), tr("slots.none"))
            return

        info = self.map_manager.load_map_info(item_id)
        map_name = str(info.get("name") or item_id)
        files = self.map_manager.map_files(item_id)
        if not files:
            QMessageBox.critical(self.window, tr("error.title"), tr("error.activate_failed"))
            return

        owners = self.map_manager.active_owners()
        states: dict[str, dict] = {}
        for slot, owner_name in owners.items():
            states[slot] = {"label": tr("slots.custom", name=owner_name), "tone": "warn"}
        for slot in available:
            if slot in states:
                continue
            if self.slots.is_customized(slot):
                states[slot] = {"label": tr("slots.modified"), "tone": "muted"}

        last_slot = str(info.get("last_slot") or "")
        if last_slot and last_slot in available:
            suggested = last_slot
        else:
            suggested = suggest_slot(map_name + " " + files[0].stem, available)
        dialog = SlotDialog(map_name, available, states, suggested, self.window)

        def install(slot: str) -> None:
            occupant = self.map_manager.slot_owner(slot)
            if occupant is not None and str(occupant.get("id")) != str(item_id):
                answer = QMessageBox.question(
                    self.window,
                    tr("slots.replace.title"),
                    tr(
                        "slots.replace.text",
                        slot=slot_display_name(slot),
                        old=occupant.get("name") or occupant.get("id"),
                        new=map_name,
                    ),
                    QMessageBox.Yes | QMessageBox.No,
                )
                if answer != QMessageBox.Yes:
                    return
            if self.process_monitor.is_rocket_league_running():
                answer = QMessageBox.question(
                    self.window,
                    tr("game.running.title"),
                    tr("game.running.text"),
                    QMessageBox.Yes | QMessageBox.No,
                )
                if answer != QMessageBox.Yes:
                    return
            if self.map_manager.activate_map(item_id, slot):
                logger.info("Map %s installed into %s", item_id, slot)
                self._refresh_library()
                self._refresh_protection_status()
                self._start_process_monitoring()
                QMessageBox.information(
                    self.window,
                    tr("download.success.title"),
                    tr("slots.success", name=map_name, slot=slot_display_name(slot)),
                )
                return
            QMessageBox.critical(self.window, tr("error.title"), tr("error.activate_failed"))

        dialog.slot_selected.connect(install)
        dialog.exec()

    def _on_delete_requested(self, item_id: str) -> None:
        info = self.map_manager.load_map_info(item_id)
        if self.map_manager.delete_map(item_id):
            self.history.add(
                {
                    "uid": f"library-{item_id}",
                    "id": item_id,
                    "name": str(info.get("name") or item_id),
                    "author": str(info.get("author") or ""),
                    "source": "library",
                    "status": "deleted",
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                }
            )
            self._refresh_library()
            self._refresh_history()
            return
        QMessageBox.critical(self.window, tr("error.title"), tr("error.delete_failed"))

    def _on_restore_requested(self) -> None:
        if not self.game_path:
            QMessageBox.warning(self.window, tr("error.title"), tr("error.no_game_path"))
            return
        restored = self.map_manager.deactivate_all()
        if restored:
            logger.info("Restored %s slot(s) manually", restored)
            self._refresh_protection_status()
            self._refresh_library()
            return
        QMessageBox.warning(self.window, tr("error.title"), tr("library.restore.failed"))

    def _on_import_requested(self, file_path: str) -> None:
        source = Path(file_path)
        if not source.exists() or source.suffix.lower() not in {".upk", ".udk"}:
            QMessageBox.warning(self.window, tr("error.title"), tr("error.import_type"))
            return
        item_id = f"local_{int(datetime.now().timestamp())}"
        target_dir = MAPS_DIR / item_id
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target_dir / source.name)
        except OSError as exc:
            QMessageBox.critical(self.window, tr("error.title"), tr("error.import_failed", error=exc))
            return
        for suffix in (".jpg", ".jpeg", ".png"):
            candidate = source.with_suffix(suffix)
            if candidate.exists():
                try:
                    shutil.copy2(candidate, target_dir / "preview.jpg")
                except OSError:
                    pass
                break
        self.map_manager.save_map_info(
            item_id,
            {
                "id": item_id,
                "name": source.stem,
                "author": "Local file",
                "source": str(source),
                "imported_at": datetime.now().isoformat(),
            },
        )
        self._refresh_library()

    def _on_settings_saved(self) -> None:
        path_text = self.window.settings_tab.get_game_path()
        if path_text and GamePathFinder.validate_game_path(path_text):
            self._set_game_root(Path(path_text))
            self._refresh_protection_status()
        self._persist_setting("auto_start", self.window.settings_tab.get_auto_start())
        self._persist_setting("auto_restore", self.window.settings_tab.get_auto_restore())
        self._sync_auto_start(bool(storage.load_settings(SETTINGS_FILE).get("auto_start", False)))
        self._offer_restart()

    @staticmethod
    def _startup_shortcut_path() -> Path:
        if os.name == "nt":
            base = Path(os.environ.get("APPDATA") or Path.home())
            return base / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "CellHub.lnk"
        return APP_DATA / "autostart"

    def _sync_auto_start(self, enabled: bool) -> None:
        shortcut = self._startup_shortcut_path()
        try:
            if enabled and getattr(sys, "frozen", False) and os.name == "nt":
                shortcut.parent.mkdir(parents=True, exist_ok=True)
                target = str(Path(sys.executable))
                workdir = str(Path(sys.executable).parent)
                script = (
                    "$shell = New-Object -ComObject WScript.Shell; "
                    f"$s = $shell.CreateShortcut('{shortcut}'); "
                    f"$s.TargetPath = '{target}'; "
                    f"$s.WorkingDirectory = '{workdir}'; "
                    f"$s.IconLocation = '{target},0'; $s.Save()"
                )
                subprocess.run(
                    ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-Command", script],
                    capture_output=True,
                    timeout=15,
                    check=False,
                )
            elif not enabled:
                shortcut.unlink(missing_ok=True)
        except OSError as exc:
            logger.warning("Could not update auto-start shortcut: %s", exc)

    def _offer_restart(self) -> None:
        box = QMessageBox(self.window)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle(tr("settings.restart.title"))
        box.setText(tr("settings.restart.text"))
        restart_btn = box.addButton(tr("settings.restart.now"), QMessageBox.AcceptRole)
        box.addButton(tr("settings.restart.later"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is restart_btn:
            restart_application()

    def _start_process_monitoring(self) -> None:
        async def monitor() -> None:
            logger.info("Waiting for RocketLeague.exe to start and then close")
            exited = await self.process_monitor.wait_for_game(GAME_START_TIMEOUT)
            if not exited:
                logger.info("Game never started, files left untouched")
                return
            logger.info("Game closed")
            if not self._auto_restore_enabled():
                logger.info("Auto restore is off, installed maps stay in place")
                return
            restored = self.map_manager.deactivate_all()
            if restored:
                logger.info("%s slot(s) restored automatically", restored)
            else:
                logger.warning("Could not restore the original files automatically")

        self.worker.submit(monitor())

    def _auto_restore_enabled(self) -> bool:
        return bool(storage.load_settings(SETTINGS_FILE).get("auto_restore", False))

    def restore_on_shutdown(self) -> None:
        if not self.game_path:
            return
        if not self._auto_restore_enabled():
            return
        if not self.slots.customized_slots():
            return
        restored = self.map_manager.deactivate_all()
        if restored:
            logger.info("%s slot(s) restored on application exit", restored)
        else:
            logger.warning("Could not restore the original files on exit")

    def _repair_library_previews(self) -> None:
        broken = [
            entry
            for entry in self.map_manager.get_all_maps()
            if "/og/" in str(entry.get("preview_url") or "")
        ]
        if not broken:
            return

        async def run() -> None:
            repaired = 0
            try:
                async with aiohttp.ClientSession() as session, BakkesPluginsSource() as source:
                    for entry in broken:
                        item_id = str(entry.get("id"))
                        info = await source.get_map_info(item_id)
                        cover = str((info or {}).get("preview_url") or "")
                        if not cover or "/og/" in cover:
                            continue
                        cached = await self.preview_cache.fetch(session, cover)
                        if cached is None:
                            continue
                        shutil.copy2(cached, MAPS_DIR / item_id / "preview.jpg")
                        entry["preview_url"] = cover
                        self.map_manager.save_map_info(item_id, entry)
                        repaired += 1
            except Exception as exc:
                logger.warning("Preview repair failed: %s", exc)
            if repaired:
                logger.info("Repaired %s library cover(s)", repaired)
                self.worker.library_ready.emit()

        self.worker.submit(run())

    def _on_library_details_requested(self, item_id: str) -> None:
        info = self.map_manager.load_map_info(item_id)
        if not info:
            return
        preview = MAPS_DIR / item_id / "preview.jpg"
        map_data = {
            "id": item_id,
            "uid": f"library-{item_id}",
            "name": str(info.get("name") or item_id),
            "author": str(info.get("author") or ""),
            "source": "library",
            "url": str(info.get("url") or ""),
        }
        dialog = MapDetailsDialog(map_data, preview if preview.exists() else None, self.window)
        dialog.set_favorite_visible(False)
        if self._details_dialog is not None:
            self._details_dialog.close()
        self._details_dialog = dialog
        dialog.finished.connect(lambda: self._clear_details(dialog))
        dialog.populate(
            {
                "id": item_id,
                "name": map_data["name"],
                "author": map_data["author"],
                "author_url": str(info.get("author_url") or ""),
                "rating": float(info.get("rating") or 0),
                "ratings_count": int(info.get("ratings_count") or 0),
                "file_size": str(info.get("file_size") or ""),
                "posted": "",
                "updated": str(info.get("downloaded_at") or "")[:10],
                "subscribers": int(info.get("downloads") or 0),
                "tags": [],
                "description_html": self._escape_description(info.get("description")),
                "url": map_data["url"],
            }
        )
        dialog.set_downloaded()
        self.window.show_details(dialog)

    def _refresh_library(self) -> None:
        active = self.map_manager.active_slots_by_map()
        maps = []
        for info in self.map_manager.get_all_maps():
            entry = dict(info)
            slot = active.get(str(entry.get("id")))
            if slot:
                entry["active_slot"] = slot
            else:
                entry.pop("active_slot", None)
            maps.append(entry)
        self.window.library_tab.set_maps(maps, MAPS_DIR)
        self.window.workshop_tab.set_downloaded_names(self.map_manager.installed_names())
        if self._filter_library and self._catalog_loaded:
            self._apply_filter()

    def _refresh_history(self) -> None:
        self.window.history_tab.set_entries(self.history.entries())

    def _on_history_cleared(self) -> None:
        self.history.clear()
        self._refresh_history()

    def _record_history(self, uid: str, status: str, error: str = "") -> None:
        map_data = self.window.workshop_tab.get_map(uid) or {}
        record = self.download_manager.get_download(uid) or {}
        entry = {
            "uid": str(uid),
            "id": str(map_data.get("id") or ""),
            "name": str(map_data.get("name") or record.get("name") or uid),
            "author": str(map_data.get("author") or ""),
            "source": str(map_data.get("source") or ""),
            "status": status,
            "error": error,
            "timestamp": datetime.now().isoformat(timespec="seconds"),
        }
        self.history.add(entry)
        self._refresh_history()

    def _refresh_downloads_bar(self) -> None:
        items = self.download_manager.get_all_downloads()
        self.window.downloads_tab.update_downloads(items)
        self.window.update_downloads_dock(items)

    def _on_download_progress(self, item_id: str, status: str, progress: float) -> None:
        self.download_manager.update_progress(item_id, progress, status)
        self.window.workshop_tab.update_download_state(item_id, progress, status)
        self._refresh_downloads_bar()

    def _on_download_transfer(self, item_id: str, payload: dict) -> None:
        self.download_manager.update_transfer(
            item_id,
            int(payload.get("downloaded") or 0),
            int(payload.get("total") or 0),
            payload.get("progress"),
        )
        self._refresh_downloads_bar()

    def _on_download_cancelled(self, item_id: str) -> None:
        record = self.download_manager.get_download(item_id)
        if record is None:
            return
        status = str(record.get("status") or "")
        if status in ("completed", "cancelled", "error"):
            self.download_manager.remove_download(item_id)
            self.window.workshop_tab.update_download_state(item_id, 0, "restored")
        else:
            self.download_manager.cancel(item_id)
            self.window.workshop_tab.update_download_state(item_id, 0, "restored")
        self._refresh_downloads_bar()

    def _on_downloads_cleared(self) -> None:
        self.download_manager.clear_finished()
        self._refresh_downloads_bar()

    def _on_download_success(self, item_id: str) -> None:
        self.download_manager.update_progress(item_id, 100.0, "completed")
        self.window.workshop_tab.update_download_state(item_id, 100, "completed")
        self._refresh_downloads_bar()
        self._refresh_library()
        self._record_history(item_id, "completed")

    def _on_error(self, uid: str, message: str) -> None:
        self._record_history(uid, "failed", message)
        QMessageBox.critical(self.window, tr("error.title"), message)

    def _on_check_updates_clicked(self) -> None:
        self.check_updates(manual=True)

    def _on_update_badge_clicked(self) -> None:
        if self._update_info is not None:
            self._show_update_dialog()
        else:
            self.check_updates(manual=True)

    def check_updates(self, manual: bool = False) -> None:
        if self._update_checking:
            return
        self._update_checking = True
        if manual:
            self.window.settings_tab.set_checking_updates(True)

        async def run() -> None:
            release = await updater.fetch_latest_release()
            self.worker.update_checked.emit(release, manual)

        self.worker.submit(run())

    def _on_update_checked(self, release: dict | None, manual: bool) -> None:
        self._update_checking = False
        self.window.settings_tab.set_checking_updates(False)
        current = storage.APP_VERSION
        if release is None:
            self.window.settings_tab.set_update_status(tr("update.failed"), "error")
            if manual:
                QMessageBox.warning(
                    self.window, tr("update.title"), tr("update.failed")
                )
            return
        latest = str(release.get("version") or "")
        if not latest or not updater.is_newer(latest, current):
            self._update_info = None
            self.window.sidebar.set_update_available(False)
            message = tr("update.up_to_date", version=current)
            self.window.settings_tab.set_update_status(message, "success")
            if manual:
                QMessageBox.information(self.window, tr("update.title"), message)
            return
        self._update_info = release
        self.window.sidebar.set_update_available(True)
        self.window.settings_tab.set_update_status(
            tr("update.available", version=latest), "accent"
        )
        if manual:
            self._show_update_dialog()

    def _show_update_dialog(self) -> None:
        if self._update_info is None:
            return
        if self._update_dialog is None:
            dialog = UpdateDialog(self.window)
            dialog.install_requested.connect(self._start_update)
            dialog.finished.connect(self._on_update_dialog_closed)
            self._update_dialog = dialog
        self._update_dialog.set_release(self._update_info, storage.APP_VERSION)
        self._update_dialog.show()
        self._update_dialog.raise_()
        self._update_dialog.activateWindow()

    def _on_update_dialog_closed(self, *_args) -> None:
        if self._update_dialog is not None:
            self._update_dialog.deleteLater()
            self._update_dialog = None

    def _start_update(self) -> None:
        info = self._update_info
        dialog = self._update_dialog
        if info is None or dialog is None:
            return
        if not dialog.install_btn.isEnabled():
            return
        url = str(info.get("asset_url") or "")
        asset_name = str(info.get("asset_name") or "")
        if not url or not asset_name.lower().endswith(".exe"):
            dialog.set_error(tr("update.no_asset"))
            return
        sha256 = str(info.get("asset_sha256") or "")
        if not updater.normalize_sha256(sha256):
            dialog.set_error(tr("update.checksum_missing"))
            return
        install_dir = updater.install_directory()
        if install_dir is None or not Path(sys.executable).is_file():
            dialog.set_error(tr("update.install_only"))
            return
        version = re.sub(r"[^0-9A-Za-z._-]+", "_", str(info.get("version") or "update")).strip("._") or "update"
        safe_name = Path(asset_name).name
        target = updater.updates_directory() / version / safe_name
        expected_size = int(info.get("asset_size") or 0)
        dialog.install_btn.setEnabled(False)
        dialog.set_progress(0.0, tr("update.downloading", percent=0))

        async def run() -> None:
            def progress(percent: float, done: int, total: int) -> None:
                self.worker.update_progress.emit(
                    percent, tr("update.downloading", percent=int(percent))
                )

            ok, error = await updater.download_asset(
                url,
                target,
                sha256,
                expected_size,
                progress_callback=progress,
            )
            if not ok:
                self.worker.update_downloaded.emit(False, error)
                return
            self.worker.update_progress.emit(100.0, tr("update.verifying"))
            verified, error = await asyncio.to_thread(
                updater.preflight_installer, target, install_dir, sha256, expected_size
            )
            if not verified:
                self.worker.update_downloaded.emit(False, error)
                return
            self.worker.update_downloaded.emit(True, str(target))

        self.worker.submit(run())

    def _on_update_progress(self, percent: float, text: str) -> None:
        if self._update_dialog is not None:
            self._update_dialog.set_progress(percent, text)

    @staticmethod
    def _update_error_text(code: str) -> str:
        mapping = {
            "checksum_missing": "update.checksum_missing",
            "checksum": "update.checksum_failed",
            "size": "update.size_failed",
            "invalid": "update.invalid_installer",
            "missing": "update.invalid_installer",
            "space": "update.no_space",
        }
        key = mapping.get(code)
        return tr(key) if key else tr("update.download_failed")

    def _on_update_downloaded(self, ok: bool, payload: str) -> None:
        dialog = self._update_dialog
        if not ok:
            if dialog is not None:
                dialog.set_error(self._update_error_text(payload))
            return
        install_dir = updater.install_directory()
        if install_dir is None:
            if dialog is not None:
                dialog.set_error(tr("update.install_only"))
            return
        info = self._update_info or {}
        version = re.sub(r"[^0-9A-Za-z._-]+", "_", str(info.get("version") or "update")).strip("._") or "update"
        started = updater.launch_installer(
            Path(payload),
            install_dir,
            Path(sys.executable).resolve(),
            title_text=tr("update.updating.title"),
            subtitle_text=tr("update.updating.subtitle"),
            error_title=tr("update.failed.title"),
            error_subtitle=tr("update.failed.subtitle"),
            log_path=updater.updates_directory() / f"install-{version}.log",
            parent_pid=os.getpid(),
            language_code="russian" if str(get_language()).lower().startswith("ru") else "english",
        )
        if not started:
            if dialog is not None:
                dialog.set_error(tr("update.install_failed"))
            return
        if dialog is not None:
            dialog.set_installing(tr("update.starting"))
        QTimer.singleShot(500, QApplication.instance().quit)


def restart_application() -> None:
    import os

    os.execv(sys.executable, [sys.executable] + sys.argv[1:])


def load_settings() -> dict:
    return storage.load_settings(SETTINGS_FILE)


def save_language(code: str) -> None:
    settings = load_settings()
    settings["language"] = code
    if not storage.save_settings(SETTINGS_FILE, settings):
        logger.warning("Could not persist language: %s", code)


def main() -> None:
    for action in storage.migrate(APP_DATA, SETTINGS_FILE):
        logger.info("Storage migration: %s", action)

    settings = load_settings()
    set_language(str(settings.get("language") or DEFAULT_LANGUAGE))

    app = QApplication(sys.argv)

    if not storage.acquire_instance_lock(APP_DATA):
        logger.info("Another CellHub instance is running")
        QMessageBox.information(None, tr("app.title"), tr("error.already_running"))
        return
    atexit.register(storage.release_instance_lock, APP_DATA)

    thread = QThread()
    worker = AsyncWorker()
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    thread.start()

    window = MainWindow(settings=settings)
    worker.catalog_progress.connect(window.set_loading_progress)
    worker.previews_ready.connect(window.workshop_tab.refresh_previews)
    controller = AppController(window, worker, thread)

    def apply_language() -> None:
        chosen = window.settings_tab.get_language()
        if chosen == get_language():
            return
        save_language(chosen)
        QMessageBox.information(
            window, tr("language.changed.title"), tr("language.changed.text")
        )
        controller.restore_on_shutdown()
        restart_application()

    window.settings_tab.saved.connect(apply_language)

    window.show()
    app.aboutToQuit.connect(controller.restore_on_shutdown)
    app.aboutToQuit.connect(worker.stop, Qt.ConnectionType.DirectConnection)
    exit_code = app.exec()
    thread.quit()
    if not thread.wait(3000):
        logger.warning("Worker thread did not stop in time, terminating")
        thread.terminate()
        thread.wait(2000)
    storage.release_instance_lock(APP_DATA)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
