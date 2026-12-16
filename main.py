from __future__ import annotations

import asyncio
import atexit
import hashlib
import json
import logging
import os
import re
import shutil
import socket
import sys
import time
from datetime import datetime
from pathlib import Path

import aiohttp
from PySide6.QtCore import QObject, QThread, QTimer, Signal
from PySide6.QtWidgets import QApplication, QMessageBox

from config import APP_DATA, BACKUP_DIR, MAPS_DIR
from modules import storage
from i18n import DEFAULT_LANGUAGE, get_language, set_language, tr
from modules.api.bakkesplugins import BakkesPluginsSource
from modules.api.lethamyr import LethamyrSource
from modules.download.manager import DownloadManager
from modules.files.backup import SlotManager, MapFileManager, slot_display_name, suggest_slot
from modules.files.game_paths import GamePathFinder
from modules.files.preview_cache import PreviewCache
from modules.process.monitor import ProcessMonitor
from ui.main_window import MainWindow
from modules.room import (
    ROOM_PORT,
    RoomClient,
    RoomServer,
    build_manifest,
    discover_host,
    generate_code,
    normalize_code,
)
from ui.widgets.map_details_dialog import MapDetailsDialog
from ui.widgets.room_dialog import RoomDialog
from ui.widgets.slot_dialog import SlotDialog

def sha1_file(path: Path) -> str:
    digest = hashlib.sha1()
    with open(path, "rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def configure_logging() -> None:
    handlers: list[logging.Handler] = []
    candidates = [APP_DATA / "app.log"]
    import tempfile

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
MAX_CONCURRENT_DOWNLOADS = 2
SORT_KEYS = ("popular", "new", "rating", "downloads")
SORT_VALUES = ("trending", "new", "rating", "downloads")


class AsyncWorker(QObject):
    progress_signal = Signal(str, str, float)
    transfer_signal = Signal(str, object)
    downloads_changed = Signal(list)
    catalog_progress = Signal(float, int, int)
    previews_ready = Signal()
    library_ready = Signal()
    room_ready = Signal(str)
    room_found = Signal(dict)
    room_error = Signal(str)
    room_progress = Signal(str)
    room_installed = Signal(int)
    room_players = Signal(dict)
    room_address = Signal(str)
    error_signal = Signal(str, str)
    success_signal = Signal(str)
    maps_loaded_signal = Signal(list)
    details_loaded_signal = Signal(str, object)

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
                for task in asyncio.all_tasks(self.loop):
                    task.cancel()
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
        self._room_dialog: RoomDialog | None = None
        self._room_server: RoomServer | None = None
        self._room_address: tuple[str, int] | None = None
        self._room_manifest: dict = {}
        self._room_entries_list: list[dict] = []
        self._room_code = ""
        self._room_address_hint = ""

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
        self.window.downloads_bar.cancel_requested.connect(self._on_download_cancelled)
        self.window.downloads_bar.clear_requested.connect(self._on_downloads_cleared)
        self.worker.transfer_signal.connect(self._on_download_transfer)
        self.worker.library_ready.connect(self._refresh_library)
        self.worker.room_ready.connect(self._on_room_ready)
        self.worker.room_found.connect(self._on_room_found)
        self.worker.room_error.connect(self._on_room_error)
        self.worker.room_progress.connect(self._on_room_progress)
        self.worker.room_installed.connect(self._on_room_installed)
        self.worker.room_players.connect(self._on_room_players)
        self.worker.room_address.connect(self._on_room_address)
        self.window.topbar.room_requested.connect(self._on_room_requested)

    def _initialize(self) -> None:
        found = GamePathFinder.find_epic_games_path()
        if found:
            self._set_game_root(found)
            self.window.settings_tab.set_game_path(str(found))
            logger.info("Game path found: %s", found)
            self._persist_setting("game_path", str(found))

        self.map_manager.rebuild_index()
        self._refresh_library()
        self._repair_library_previews()
        self._refresh_protection_status()
        if self.game_path and self.process_monitor.is_rocket_league_running():
            if self.slots.customized_slots():
                self._start_process_monitoring()
                self._watch_game_process()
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
                35.0,
                len(state["bakkes"]) + len(state["leth"]),
                len(state["bakkes"]) + len(state["leth"]),
            )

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
        items = self._catalog if not query else [
            item
            for item in self._catalog
            if query in self._normalize_name(str(item.get("name") or ""))
            or query in self._normalize_name(str(item.get("author") or ""))
        ]
        return self._sorted(items)

    def _sorted(self, items: list[dict]) -> list[dict]:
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

    def _on_sort_changed(self, sort_text: str) -> None:
        index = self.window.topbar.sort_combo.currentIndex()
        sort_by = SORT_VALUES[index] if 0 <= index < len(SORT_VALUES) else "trending"
        self._run_search(self._query, sort_by)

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
        if self._details_dialog is not None:
            self._details_dialog.close()
        self._details_dialog = dialog
        dialog.finished.connect(lambda: self._clear_details(dialog))
        dialog.open()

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
        if self.map_manager.delete_map(item_id):
            self._refresh_library()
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
        if self.window.settings_tab.get_language() != get_language():
            self.window.settings_tab.set_language(get_language())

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

    def _on_room_requested(self) -> None:
        if self._room_dialog is None:
            dialog = RoomDialog(self.window)
            dialog.create_requested.connect(self._on_room_create)
            dialog.join_requested.connect(self._on_room_join)
            dialog.join_address_requested.connect(self._on_room_join_address)
            dialog.install_requested.connect(self._on_room_install)
            dialog.finished.connect(self._on_room_closed)
            self._room_dialog = dialog
        entries = self._room_entries()
        self._room_entries_list = entries
        self._room_dialog.set_host_maps(entries, self.slots.available_slots())
        self._room_dialog.show()
        self._room_dialog.raise_()

    def _on_room_closed(self, *_args) -> None:
        server = self._room_server
        self._room_server = None
        if server is not None:
            async def stop() -> None:
                await server.stop()

            self.worker.submit(stop())

    def _room_entries(self) -> list[dict]:
        entries = []
        for info in self.map_manager.get_all_maps():
            item_id = str(info.get("id") or "")
            files = []
            for path in self.map_manager.map_files(item_id):
                try:
                    files.append((path.name, path.stat().st_size, sha1_file(path)))
                except OSError:
                    continue
            if not files:
                continue
            preview = MAPS_DIR / item_id / "preview.jpg"
            entries.append(
                {
                    "id": item_id,
                    "name": str(info.get("name") or item_id),
                    "author": str(info.get("author") or ""),
                    "slot": str(info.get("active_slot") or ""),
                    "files": files,
                    "preview": preview.name if preview.exists() else "",
                }
            )
        return entries

    def _on_room_create(self) -> None:
        by_id = {str(item.get("id")): item for item in self._room_entries_list}
        selection = self._room_dialog.host_selection() if self._room_dialog else []
        entries = []
        for item_id, slot in selection:
            item = by_id.get(item_id)
            if item is None:
                continue
            chosen = dict(item)
            if slot:
                chosen["slot"] = slot
            entries.append(chosen)
        if not entries:
            self._on_room_error(tr("room.pick_maps"))
            return
        manifest = build_manifest(entries)
        for entry, item in zip(manifest["maps"], entries, strict=True):
            entry["preview"] = item.get("preview", "")
        code = generate_code()
        server = RoomServer(
            code,
            manifest,
            MAPS_DIR,
            ready_callback=lambda ready: self.worker.room_players.emit(dict(ready)),
        )
        self._room_server = server

        async def start() -> None:
            try:
                await server.start()
            except OSError as exc:
                logger.warning("Room start failed: %s", exc)
                self.worker.room_error.emit(str(exc))
                return
            self.worker.room_ready.emit(code)
            self.worker.room_address.emit(f"{server.address}:{server.port}")

        self.worker.submit(start())

    def _on_room_join(self, code: str) -> None:
        dialog = self._room_dialog
        if dialog is not None:
            dialog.set_join_status(tr("room.searching"))

        async def connect() -> None:
            found = await discover_host(normalize_code(code))
            if found is None:
                self.worker.room_error.emit(tr("room.not_found"))
                return
            await self._open_room(found)

        self.worker.submit(connect())

    def _on_room_join_address(self, address: str) -> None:
        host, _, port = address.partition(":")
        host = host.strip()
        if not host:
            return
        try:
            port_number = int(port) if port.strip() else ROOM_PORT
        except ValueError:
            port_number = ROOM_PORT
        if self._room_dialog is not None:
            self._room_dialog.set_join_status(tr("room.searching"))

        async def connect() -> None:
            await self._open_room((host, port_number))

        self.worker.submit(connect())

    async def _open_room(self, address: tuple[str, int]) -> None:
        async with RoomClient(*address) as client:
            room = await client.fetch_room()
        if not room:
            self.worker.room_error.emit(tr("room.not_found"))
            return
        self._room_address = address
        self.worker.room_found.emit(room)

    def _on_room_install(self) -> None:
        address = self._room_address
        manifest = self._room_manifest
        maps = list((manifest or {}).get("maps") or [])
        if not address or not maps:
            return
        overrides = dict(self._room_dialog.join_selection()) if self._room_dialog else {}
        maps = [entry for entry in maps if str(entry.get("id")) in overrides]
        for entry in maps:
            slot = overrides.get(str(entry.get("id")))
            if slot:
                entry["slot"] = slot
        if not maps:
            return
        dialog = self._room_dialog
        if dialog is not None:
            dialog.set_installing(tr("room.installing", current=0, total=len(maps)))

        async def install() -> None:
            installed = 0
            used_slots: set[str] = set()
            for index, entry in enumerate(maps, start=1):
                self.worker.room_progress.emit(
                    tr("room.installing", current=index, total=len(maps))
                )
                map_dir = MAPS_DIR / str(entry.get("id"))
                ok = True
                async with RoomClient(*address) as client:
                    for file_info in entry.get("files") or []:
                        target = map_dir / str(file_info.get("name"))
                        if not await client.download_file(
                            str(entry.get("id")), str(file_info.get("name")), target
                        ):
                            ok = False
                            break
                    if ok and entry.get("preview"):
                        await client.download_file(
                            str(entry.get("id")),
                            str(entry["preview"]),
                            map_dir / "preview.jpg",
                        )
                if not ok:
                    self.worker.room_error.emit(tr("room.install_failed", name=entry.get("name")))
                    continue
                self.map_manager.save_map_info(
                    str(entry.get("id")),
                    {
                        "id": str(entry.get("id")),
                        "name": entry.get("name"),
                        "author": entry.get("author") or "Unknown",
                        "downloaded_at": datetime.now().isoformat(),
                    },
                )
                slot = str(entry.get("slot") or "")
                available = [s for s in self.slots.available_slots() if s not in used_slots]
                if not slot or slot in used_slots:
                    slot = suggest_slot(str(entry.get("name") or ""), available) or ""
                if slot:
                    self.map_manager.activate_map(str(entry.get("id")), slot)
                    used_slots.add(slot)
                installed += 1
            self.worker.room_installed.emit(installed)

            if address and installed:
                async with RoomClient(*address) as client:
                    await client.send_ready(socket.gethostname(), "ready")

        self.worker.submit(install())

    def _on_room_ready(self, code: str) -> None:
        self._room_code = code
        if self._room_dialog is not None and self._room_address_hint:
            self._room_dialog.set_host_code(code, self._room_address_hint)

    def _on_room_address(self, address: str) -> None:
        self._room_address_hint = address
        if self._room_dialog is not None and self._room_code:
            self._room_dialog.set_host_code(self._room_code, address)

    def _on_room_players(self, players: dict) -> None:
        if self._room_dialog is not None:
            self._room_dialog.set_players(players)

    def _on_room_error(self, message: str) -> None:
        if self._room_dialog is None:
            return
        offer_address = message == tr("room.not_found")
        self._room_dialog.set_join_status(message, offer_address=offer_address)
        self._room_dialog.set_host_error(message)

    def _on_room_found(self, room: dict) -> None:
        self._room_manifest = room.get("manifest") or {}
        maps = list(self._room_manifest.get("maps") or [])
        owners = self.map_manager.active_owners()
        for entry in maps:
            slot = str(entry.get("slot") or "")
            entry["slot_display"] = slot_display_name(slot) if slot else ""
            entry["occupied"] = bool(slot) and slot in owners
        if self._room_dialog is None:
            return
        self._room_dialog.set_join_status(tr("room.found", count=len(maps)))
        self._room_dialog.set_room_maps(maps, self.slots.available_slots())

    def _on_room_progress(self, text: str) -> None:
        if self._room_dialog is not None:
            self._room_dialog.set_join_status(text)

    def _on_room_installed(self, count: int) -> None:
        self._refresh_library()
        self._refresh_protection_status()
        if self._room_dialog is not None:
            self._room_dialog.set_join_status(tr("room.installed", count=count))
            self._room_dialog.reset_install()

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
        dialog.open()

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

    def _refresh_downloads_bar(self) -> None:
        self.window.downloads_bar.update_downloads(self.download_manager.get_all_downloads())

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

    def _on_error(self, error_type: str, message: str) -> None:
        QMessageBox.critical(self.window, tr("error.title"), message)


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
    app.aboutToQuit.connect(worker.stop)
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
