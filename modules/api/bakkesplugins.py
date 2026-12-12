from __future__ import annotations

import asyncio
import logging
import re
import time
import zipfile
from io import BytesIO
from pathlib import Path
from urllib.parse import quote

import aiohttp
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

SITE = "https://bakkesplugins.com"
CDN = "https://cdn.bakkesplugins.com/"
MAP_ID_RE = re.compile(r"/maps/(\d+)")

_INFO_CACHE: dict[str, tuple[float, dict]] = {}
_CACHE_TTL = 3600.0


class BakkesPluginsSource:
    def __init__(self):
        self._session: aiohttp.ClientSession | None = None

    async def __aenter__(self) -> "BakkesPluginsSource":
        self._session = aiohttp.ClientSession(
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
                ),
                "Accept-Language": "en;q=0.9",
            }
        )
        return self

    async def __aexit__(self, *args) -> None:
        if self._session:
            await self._session.close()
            self._session = None

    async def _get_text(self, url: str, attempts: int = 3) -> str | None:
        if self._session is None:
            raise RuntimeError("BakkesPluginsSource must be used as an async context manager")
        for delay in (0, 2, 5)[:attempts]:
            if delay:
                await asyncio.sleep(delay)
            try:
                async with self._session.get(
                    url, timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    if response.status == 200:
                        return await response.text()
                    if response.status != 429:
                        logger.warning("bakkesplugins HTTP %s for %s", response.status, url)
                        return None
            except (aiohttp.ClientError, TimeoutError) as exc:
                logger.warning("bakkesplugins request failed: %s", exc)
                return None
        return None

    async def search_maps(self, query: str = "", limit: int = 30) -> list[dict]:
        url = f"{SITE}/maps"
        if query:
            url += "?search=" + quote(query)
        return await self._collect(url, limit)

    async def fetch_catalog(
        self, limit: int = 600, max_pages: int = 40, progress_callback=None
    ) -> list[dict]:
        results: list[dict] = []
        seen: set[str] = set()
        empty_streak = 0
        for page in range(1, max_pages + 1):
            url = f"{SITE}/maps" if page == 1 else f"{SITE}/maps?page={page}"
            batch = await self._collect(url, 16)
            fresh = [item for item in batch if item["id"] not in seen]
            if not fresh:
                # одна неудачная страница (429) не должна обрывать весь каталог:
                # пробуем ещё раз с паузой, сдаёмся только после нескольких пустых подряд
                empty_streak += 1
                if empty_streak >= 3:
                    break
                await asyncio.sleep(2.0 * empty_streak)
                continue
            empty_streak = 0
            for item in fresh:
                seen.add(item["id"])
                results.append(item)
            if progress_callback:
                progress_callback(list(results))
            if len(results) >= limit:
                break
        return results[:limit]

    async def _collect(self, url: str, limit: int) -> list[dict]:
        html = await self._get_text(url)
        if not html:
            return []
        soup = BeautifulSoup(html, "html.parser")
        results: list[dict] = []
        seen: set[str] = set()

        for anchor in soup.select('a[href^="/maps/"]'):
            match = MAP_ID_RE.search(anchor.get("href") or "")
            if not match:
                continue
            map_id = match.group(1)
            if map_id in seen:
                continue
            seen.add(map_id)

            title_node = anchor.find("h2")
            if title_node is None:
                continue
            title = title_node.get_text(strip=True)
            if not title:
                continue

            author = "Unknown"
            rating = 0.0
            for author_node in anchor.select("span[title]"):
                title_attr = (author_node.get("title") or "").strip()
                rating_match = re.fullmatch(r"([\d.]+) out of ([\d.]+)", title_attr)
                if rating_match:
                    rating = float(rating_match.group(1))
                    continue
                if title_attr and author == "Unknown":
                    author = title_attr

            image = anchor.find("img", src=True)
            preview = ""
            if image is not None:
                preview = (image.get("src") or "").strip()
                if preview.startswith("/"):
                    preview = SITE + preview

            version = ""
            for span in anchor.find_all("span"):
                text = span.get_text(strip=True)
                if re.fullmatch(r"v[\w.]+", text):
                    version = text.lstrip("v")
                    break

            card_text = anchor.get_text(" ", strip=True)
            downloads = self._parse_count(re.search(r"([\d.,]+[KM]?)\s*downloads", card_text))
            views = self._parse_count(re.search(r"([\d.,]+[KM]?)\s*views", card_text))

            results.append(
                {
                    "id": map_id,
                    "name": title,
                    "author": author,
                    "preview_url": preview,
                    "rating": rating,
                    "subscriptions": downloads,
                    "views": views,
                    "version": version,
                    "source": "bakkesplugins",
                    "url": f"{SITE}/maps/{map_id}",
                }
            )
            if len(results) >= limit:
                break
        return results

    @staticmethod
    def _parse_count(match) -> int:
        if not match:
            return 0
        raw = match.group(1).replace(",", "")
        try:
            if raw.endswith("K"):
                return int(float(raw[:-1]) * 1000)
            if raw.endswith("M"):
                return int(float(raw[:-1]) * 1_000_000)
            return int(float(raw))
        except ValueError:
            return 0

    async def get_map_info(self, map_id: str) -> dict | None:
        cached = _INFO_CACHE.get(str(map_id))
        if cached is not None and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]

        details_html = await self._get_text(f"{SITE}/maps/{map_id}", attempts=2)
        if not details_html:
            return None
        versions_html = await self._get_text(f"{SITE}/maps/{map_id}?tab=versions", attempts=2)
        info = self._parse_details(details_html, map_id)
        if not info:
            return None
        info["versions"] = self._parse_versions(versions_html) if versions_html else []
        _INFO_CACHE[str(map_id)] = (time.monotonic(), info)
        return info

    @staticmethod
    def _parse_details(html: str, map_id: str) -> dict | None:
        soup = BeautifulSoup(html, "html.parser")

        def meta(prop: str | None = None, name: str | None = None) -> str:
            tag = soup.find("meta", property=prop) if prop else soup.find("meta", attrs={"name": name})
            return (tag.get("content") or "").strip() if tag is not None else ""

        title = meta(prop="og:title")
        if not title and soup.title is not None:
            title = soup.title.get_text(strip=True).replace(" - BakkesPlugins", "")
        if not title:
            return None

        description = ""
        block = soup.select_one("div.markdown-body")
        if block is not None:
            description = block.get_text("\n", strip=True)

        info: dict = {
            "id": str(map_id),
            "name": title,
            "author": meta(name="author") or "Unknown",
            "preview_url": meta(prop="og:image"),
            "description": description,
            "url": f"{SITE}/maps/{map_id}",
            "source": "bakkesplugins",
        }
        for label, key in (
            ("Created", "created"),
            ("Last Updated", "updated"),
            ("Views", "views"),
            ("Downloads", "downloads"),
            ("File Size", "file_size"),
        ):
            node = soup.find("dt", string=label)
            if node is not None:
                value = node.find_next_sibling("dd")
                if value is not None:
                    info[key] = value.get_text(strip=True)
        return info

    @staticmethod
    def _parse_versions(html: str) -> list[dict]:
        soup = BeautifulSoup(html, "html.parser")
        versions: list[dict] = []
        for article in soup.select("article"):
            link = article.select_one('a[href*="cdn.bakkesplugins.com"]')
            if link is None:
                continue
            href = link.get("href") or ""
            if not href.lower().endswith(".zip"):
                continue
            texts = [t.strip() for t in article.stripped_strings]
            version = ""
            release_date = ""
            file_size = ""
            is_latest = any(text == "Latest" for text in texts)
            for text in texts:
                if re.fullmatch(r"v[\w.]+", text) and not version:
                    version = text.lstrip("v")
                elif re.search(r"[A-Z][a-z]{2} \d{1,2}, \d{4}", text) and not release_date:
                    release_date = text
                elif re.fullmatch(r"[\d.]+\s*(KB|MB|GB)", text) and not file_size:
                    file_size = text
            versions.append(
                {
                    "version": version or "unknown",
                    "download_url": href,
                    "release_date": release_date,
                    "file_size": file_size,
                    "is_latest": is_latest,
                }
            )
        return versions

    def latest_version(self, info: dict) -> dict | None:
        versions = info.get("versions") or []
        if not versions:
            return None
        for version in versions:
            if version.get("is_latest"):
                return version
        return versions[0]

    async def find_map_by_name(self, name: str) -> dict | None:
        if not name:
            return None
        candidates = await self.search_maps(query=name, limit=10)
        if not candidates:
            return None
        normalized = self._normalize(name)
        for candidate in candidates:
            if self._normalize(candidate["name"]) == normalized:
                return candidate
        for candidate in candidates:
            other = self._normalize(candidate["name"])
            if normalized in other or other in normalized:
                return candidate
        return None

    @staticmethod
    def _normalize(value: str) -> str:
        return re.sub(r"[^\w]+", "", value.lower())

    async def download_map_zip(
        self, download_url: str, output_dir: Path, progress_callback=None, cancel_check=None
    ) -> list[Path] | None:
        if self._session is None:
            raise RuntimeError("BakkesPluginsSource must be used as an async context manager")
        if not download_url.startswith(CDN):
            logger.warning("Blocked non-CDN download url: %s", download_url)
            return None
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        payload = BytesIO()
        try:
            async with self._session.get(
                download_url, timeout=aiohttp.ClientTimeout(total=600)
            ) as response:
                if response.status != 200:
                    logger.warning("CDN returned HTTP %s", response.status)
                    return None
                total = int(response.headers.get("content-length", 0))
                downloaded = 0
                last_report = 0.0
                async for chunk in response.content.iter_chunked(65536):
                    if cancel_check is not None and cancel_check():
                        return None
                    payload.write(chunk)
                    downloaded += len(chunk)
                    now = asyncio.get_event_loop().time()
                    if progress_callback and total and now - last_report >= 0.2:
                        last_report = now
                        progress_callback(
                            downloaded / total * 95.0,
                            "downloading",
                            downloaded,
                            total,
                        )
        except (aiohttp.ClientError, TimeoutError) as exc:
            logger.warning("CDN download failed: %s", exc)
            return None

        if progress_callback:
            progress_callback(96.0, "extracting", 0, 0)
        try:
            await asyncio.to_thread(self._extract, payload, output_dir)
        except (zipfile.BadZipFile, OSError):
            logger.warning("Downloaded file is not a valid zip")
            return None

        entries = list(output_dir.iterdir())
        if len(entries) == 1 and entries[0].is_dir():
            wrapper = entries[0]
            for item in list(wrapper.iterdir()):
                item.rename(output_dir / item.name)
            wrapper.rmdir()

        if progress_callback:
            progress_callback(100.0, "completed", 0, 0)

        files = sorted(output_dir.rglob("*.upk")) + sorted(output_dir.rglob("*.udk"))
        return files or None

    @staticmethod
    def _extract(payload: BytesIO, output_dir: Path) -> None:
        with zipfile.ZipFile(payload) as archive:
            archive.extractall(output_dir)
