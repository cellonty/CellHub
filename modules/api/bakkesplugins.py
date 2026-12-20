from __future__ import annotations

import asyncio
import logging
import re
import time
import zipfile
from io import BytesIO
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit

import aiohttp
from bs4 import BeautifulSoup

from modules.files.archive import MAX_ARCHIVE_DOWNLOAD, safe_extract_zip

logger = logging.getLogger(__name__)

SITE = "https://modifyapp.com"
MAPS_URL = f"{SITE}/rocket-league/maps"
MAP_PATH_RE = re.compile(r"/rocket-league/maps/([\w-]+)")
FILE_API_RE = re.compile(r"/api/v2/files/([\w-]+)/download")
DOWNLOAD_HOSTS = ("modifyapp.com", "cdn.modifyapp.com")

_INFO_CACHE: dict[str, tuple[float, dict]] = {}
_CACHE_TTL = 3600.0


class BakkesPluginsSource:

    def __init__(self):
        self._session: aiohttp.ClientSession | None = None

    async def __aenter__(self) -> BakkesPluginsSource:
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
                    if response.status == 429:
                        retry_after = response.headers.get("Retry-After", "")
                        wait = 5.0
                        if retry_after.isdigit():
                            wait = min(float(retry_after), 15.0)
                        logger.warning("modifyapp rate limit, waiting %.0fs", wait)
                        await asyncio.sleep(wait)
                        continue
                    logger.warning("modifyapp HTTP %s for %s", response.status, url)
                    return None
            except (aiohttp.ClientError, TimeoutError) as exc:
                logger.warning("modifyapp request failed: %s", exc)
                return None
        return None

    async def search_maps(self, query: str = "", limit: int = 30) -> list[dict]:
        url = MAPS_URL
        if query:
            url += "?q=" + quote(query)
        return await self._collect(url, limit)

    async def fetch_catalog(
        self,
        limit: int = 600,
        max_pages: int = 40,
        progress_callback=None,
        cancel_check=None,
    ) -> list[dict]:
        results: list[dict] = []
        seen: set[str] = set()
        total_pages = None
        total_items = None
        empty_streak = 0

        for page in range(1, max_pages + 1):
            if cancel_check is not None and cancel_check():
                break
            url = MAPS_URL if page == 1 else f"{MAPS_URL}?page={page}"
            html = await self._get_text(url, attempts=1)
            if not html:
                empty_streak += 1
                if empty_streak >= 2:
                    logger.warning("modifyapp is not responding, keeping the cached catalog")
                    break
                await asyncio.sleep(3)
                continue

            soup = BeautifulSoup(html, "html.parser")
            if total_pages is None:
                total_pages = self._parse_total_pages(soup)
                total_items = self._parse_total_items(soup)
            before = len(results)
            self._parse_cards(soup, results, seen, 24)
            if len(results) == before:
                empty_streak += 1
                if empty_streak >= 3:
                    break
            else:
                empty_streak = 0

            if progress_callback:
                progress_callback(
                    list(results), page, total_pages or max_pages, total_items
                )
            if len(results) >= limit:
                break
            await asyncio.sleep(1.0)
        return results[:limit]

    @staticmethod
    def _parse_total_items(soup: BeautifulSoup) -> int | None:
        text = soup.get_text(" ", strip=True)
        match = re.search(r"Showing\s+[\d,]+\s+of\s+([\d,]+)", text)
        if not match:
            return None
        digits = re.sub(r"[^\d]", "", match.group(1))
        return int(digits) if digits else None

    @staticmethod
    def _parse_total_pages(soup: BeautifulSoup) -> int | None:
        pages = [
            int(number)
            for anchor in soup.select('a[href*="page="]')
            for number in re.findall(r"page=(\d+)", anchor.get("href") or "")
        ]
        text_match = re.search(r"out of\s+(\d+)\s+pages", soup.get_text(" ", strip=True))
        if text_match:
            pages.append(int(text_match.group(1)))
        return max(pages) if pages else None

    async def _collect(self, url: str, limit: int) -> list[dict]:
        html = await self._get_text(url)
        if not html:
            return []
        soup = BeautifulSoup(html, "html.parser")
        results: list[dict] = []
        seen: set[str] = set()
        self._parse_cards(soup, results, seen, limit)
        return results

    def _parse_cards(
        self, soup: BeautifulSoup, results: list[dict], seen: set[str], limit: int
    ) -> None:
        added = 0
        for anchor in soup.select('a[href*="/rocket-league/maps/"]'):
            href = anchor.get("href") or ""
            match = MAP_PATH_RE.search(href)
            if not match:
                continue
            slug = match.group(1)
            if slug in seen:
                continue
            seen.add(slug)

            title_node = anchor.find("h3")
            if title_node is None:
                continue
            title = title_node.get_text(strip=True)
            if not title:
                continue

            author = "Unknown"
            author_node = anchor.select_one("p span.truncate")
            if author_node is not None:
                author = author_node.get_text(strip=True) or "Unknown"

            image = anchor.find("img", src=True)
            preview = (image.get("src") or "").strip() if image is not None else ""

            description = ""
            desc_node = anchor.select_one("p.line-clamp-2")
            if desc_node is not None:
                description = desc_node.get_text(" ", strip=True)

            card_text = anchor.get_text(" ", strip=True)
            installs = self._parse_count(re.search(r"([\d.,]+[KM]?)\s*·", card_text))
            if not installs:
                installs = self._parse_count(re.search(r"([\d.,]+[KM]?)$", card_text.strip()))

            results.append(
                {
                    "id": slug,
                    "name": title,
                    "author": author,
                    "preview_url": preview,
                    "rating": 0.0,
                    "subscriptions": installs,
                    "description": description,
                    "source": "bakkesplugins",
                    "url": SITE + href,
                }
            )
            added += 1
            if added >= limit:
                break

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

        html = await self._get_text(f"{MAPS_URL}/{map_id}", attempts=2)
        if not html:
            return None
        info = self._parse_details(html, map_id)
        if info:
            _INFO_CACHE[str(map_id)] = (time.monotonic(), info)
        return info

    @staticmethod
    def _parse_details(html: str, map_id: str) -> dict | None:
        soup = BeautifulSoup(html, "html.parser")

        title_node = soup.find("h1")
        title = title_node.get_text(strip=True) if title_node is not None else ""
        if not title:
            og_title = soup.find("meta", property="og:title")
            title = (og_title.get("content") or "").strip() if og_title is not None else ""
        if not title:
            return None

        def meta(prop: str) -> str:
            tag = soup.find("meta", property=prop)
            return (tag.get("content") or "").strip() if tag is not None else ""

        text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))

        download_url = ""
        for anchor in soup.find_all("a", href=True):
            if FILE_API_RE.search(anchor["href"]):
                download_url = urljoin(SITE + "/", anchor["href"])
                break

        rating = 0.0
        ratings_count = 0
        rating_node = soup.select_one('span[title*="out of 5"]')
        if rating_node is not None:
            found = re.search(
                r"([\d.]+)\s*out of\s*5(?:\s*from\s*([\d,]+)\s*rating)?",
                rating_node.get("title") or "",
            )
            if found:
                try:
                    rating = float(found.group(1))
                except ValueError:
                    rating = 0.0
                if found.group(2):
                    ratings_count = int(re.sub(r"[^\d]", "", found.group(2)))
        if not rating:
            fallback = re.search(r"([\d.]+)\s*\(\s*(\d+)\s*\)", text)
            if fallback:
                try:
                    rating = float(fallback.group(1))
                    ratings_count = int(fallback.group(2))
                except ValueError:
                    rating = 0.0

        installs_match = re.search(r"Installs\s+([\d,.]+[KM]?)", text)
        version_match = re.search(r"Version\s+([\w.]+)", text) or re.search(
            r"Download\s+([\d.]+)", text
        )
        updated_match = re.search(r"Updated\s+([A-Z][a-z]{2} \d{1,2}, \d{4})", text)
        size_match = re.search(r"(\d[\d.,]*\s*[KMG]B)\s+Installs", text)

        author = "Unknown"
        author_url = ""
        author_link = soup.select_one('a[href^="/members/"]')
        if author_link is not None:
            href = author_link.get("href") or ""
            if href:
                author_url = SITE + href
            copy = BeautifulSoup(str(author_link), "html.parser")
            for hidden in copy.select("[aria-hidden]"):
                hidden.decompose()
            author = copy.get_text(" ", strip=True) or "Unknown"

        preview_url = ""
        cover = soup.select_one('section[aria-label="Gallery"] img[src]')
        if cover is not None:
            preview_url = (cover.get("src") or "").strip()
        if not preview_url:
            preview_url = meta("og:image")

        info: dict = {
            "id": str(map_id),
            "name": title,
            "author": author,
            "author_url": author_url,
            "ratings_count": ratings_count,
            "preview_url": preview_url,
            "description": meta("og:description"),
            "rating": rating,
            "url": f"{MAPS_URL}/{map_id}",
            "source": "bakkesplugins",
            "download_url": download_url,
            "version": version_match.group(1) if version_match else "",
            "file_size": size_match.group(1) if size_match else "",
            "updated": updated_match.group(1) if updated_match else "",
            "downloads": BakkesPluginsSource._parse_count(installs_match),
        }
        info["versions"] = (
            [
                {
                    "version": info["version"] or "latest",
                    "download_url": download_url,
                    "release_date": info["updated"],
                    "file_size": info["file_size"],
                    "is_latest": True,
                }
            ]
            if download_url
            else []
        )
        return info

    def latest_version(self, info: dict) -> dict | None:
        versions = info.get("versions") or []
        if versions:
            return versions[0]
        url = info.get("download_url")
        if not url:
            return None
        return {
            "version": info.get("version") or "latest",
            "download_url": url,
            "release_date": info.get("updated", ""),
            "file_size": info.get("file_size", ""),
            "is_latest": True,
        }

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
        if not self._is_allowed_url(download_url):
            logger.warning("Blocked non-modifyapp download url: %s", download_url)
            return None

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        payload = BytesIO()
        try:
            async with self._session.get(
                download_url, timeout=aiohttp.ClientTimeout(total=600)
            ) as response:
                if response.status != 200:
                    logger.warning("Modify CDN returned HTTP %s", response.status)
                    return None
                if not self._is_allowed_url(str(response.url)):
                    logger.warning("Blocked redirect from modifyapp: %s", response.url)
                    return None
                total = int(response.headers.get("content-length", 0) or 0)
                if total > MAX_ARCHIVE_DOWNLOAD:
                    logger.warning("Modify archive is too large: %s bytes", total)
                    return None
                downloaded = 0
                last_report = 0.0
                async for chunk in response.content.iter_chunked(65536):
                    if cancel_check is not None and cancel_check():
                        return None
                    downloaded += len(chunk)
                    if downloaded > MAX_ARCHIVE_DOWNLOAD:
                        logger.warning("Modify download exceeded size limit")
                        return None
                    payload.write(chunk)
                    now = asyncio.get_event_loop().time()
                    if progress_callback and total and now - last_report >= 0.2:
                        last_report = now
                        progress_callback(
                            min(95.0, downloaded / total * 95.0),
                            "downloading",
                            downloaded,
                            total,
                        )
        except (aiohttp.ClientError, TimeoutError) as exc:
            logger.warning("Modify download failed: %s", exc)
            return None

        if progress_callback:
            progress_callback(96.0, "extracting", 0, 0)
        try:
            await asyncio.to_thread(safe_extract_zip, payload, output_dir)
        except (zipfile.BadZipFile, OSError):
            logger.warning("Downloaded file is not a valid zip")
            return None

        if progress_callback:
            progress_callback(100.0, "completed", 0, 0)

        files = sorted(output_dir.rglob("*.upk")) + sorted(output_dir.rglob("*.udk"))
        return files or None

    @staticmethod
    def _is_allowed_url(url: str) -> bool:
        try:
            parsed = urlsplit(url)
            host = (parsed.hostname or "").lower()
        except ValueError:
            return False
        return (
            parsed.scheme == "https"
            and parsed.username is None
            and parsed.password is None
            and (host in DOWNLOAD_HOSTS or host.endswith(".modifyapp.com"))
        )
