from __future__ import annotations

import asyncio
import logging
import re
import time
import zipfile
from io import BytesIO
from pathlib import Path
from urllib.parse import quote, urljoin

import aiohttp
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

SITE = "https://lethamyr.com"
MAP_ID_RE = re.compile(r"/maps/(\d+)")

_INFO_CACHE: dict[str, tuple[float, dict]] = {}
_CACHE_TTL = 3600.0
MAX_UNCOMPRESSED = 2 * 1024 * 1024 * 1024
MAX_SINGLE_FILE = 1024 * 1024 * 1024


class LethamyrSource:
    def __init__(self):
        self._session: aiohttp.ClientSession | None = None

    async def __aenter__(self) -> "LethamyrSource":
        self._session = aiohttp.ClientSession(
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
                )
            }
        )
        return self

    async def __aexit__(self, *args) -> None:
        if self._session:
            await self._session.close()
            self._session = None

    async def _get_text(self, url: str, attempts: int = 3) -> str | None:
        if self._session is None:
            raise RuntimeError("LethamyrSource must be used as an async context manager")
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
                        logger.warning("lethamyr.com HTTP %s for %s", response.status, url)
                        return None
            except (aiohttp.ClientError, TimeoutError) as exc:
                logger.warning("lethamyr.com request failed: %s", exc)
                return None
        return None

    async def fetch_catalog(
        self,
        limit: int = 600,
        max_pages: int = 20,
        progress_callback=None,
        cancel_check=None,
    ) -> list[dict]:
        results: list[dict] = []
        seen: set[str] = set()
        empty_streak = 0
        total_pages = None
        batch_size = 4

        for window_start in range(1, max_pages + 1, batch_size):
            if cancel_check is not None and cancel_check():
                break
            window = list(range(window_start, min(window_start + batch_size, max_pages + 1)))
            fetched = await asyncio.gather(
                *(self.search_maps(page=page, limit=16) for page in window),
                return_exceptions=True,
            )

            for page, batch in zip(window, fetched, strict=True):
                if isinstance(batch, Exception) or not batch:
                    empty_streak += 1
                    if empty_streak >= 3:
                        return results[:limit]
                    continue
                if total_pages is None:
                    total_pages = await self._total_pages()
                fresh = [item for item in batch if item["id"] not in seen]
                if not fresh:
                    empty_streak += 1
                    if empty_streak >= 3:
                        return results[:limit]
                    continue
                empty_streak = 0
                for item in fresh:
                    seen.add(item["id"])
                    results.append(item)
                if progress_callback:
                    progress_callback(list(results), page, total_pages or max_pages, None)
                if len(results) >= limit:
                    return results[:limit]
        return results[:limit]

    async def _total_pages(self) -> int | None:
        html = await self._get_text(f"{SITE}/maps")
        if not html:
            return None
        soup = BeautifulSoup(html, "html.parser")
        pages = [
            int(number)
            for anchor in soup.select('a[href*="page="]')
            for number in re.findall(r"page=(\d+)", anchor.get("href") or "")
        ]
        text_match = re.search(r"out of\s+(\d+)\s+pages", soup.get_text(" ", strip=True))
        if text_match:
            pages.append(int(text_match.group(1)))
        return max(pages) if pages else None

    async def search_maps(self, query: str = "", page: int = 1, limit: int = 60) -> list[dict]:
        url = f"{SITE}/maps"
        params: list[str] = []
        if page > 1:
            params.append(f"page={page}")
        if query:
            params.append("filter=" + quote(query.replace(" ", "+")))
        if params:
            url += "?" + "&".join(params)

        html = await self._get_text(url)
        if not html:
            return []

        soup = BeautifulSoup(html, "html.parser")
        results: list[dict] = []

        if page == 1:
            featured = self._parse_featured(soup)
            if featured is not None:
                results.append(featured)

        seen: set[str] = {result["id"] for result in results}

        for card in soup.select('a[href^="/maps/"]'):
            match = MAP_ID_RE.search(card.get("href") or "")
            if not match:
                continue
            map_id = match.group(1)
            if map_id in seen:
                continue
            seen.add(map_id)

            title_node = card.find("h1")
            if title_node is None:
                continue
            title = title_node.get_text(strip=True)
            if not title:
                continue

            description = ""
            desc_node = card.find("h2")
            if desc_node is not None:
                description = desc_node.get_text(strip=True)

            tag = ""
            tag_node = card.find("p")
            if tag_node is not None:
                tag = tag_node.get_text(strip=True)

            image = card.find("img", src=re.compile(r"/storage/"))
            preview = urljoin(SITE, image["src"]) if image is not None else ""

            results.append(
                {
                    "id": map_id,
                    "name": title,
                    "author": "Leth",
                    "preview_url": preview,
                    "rating": 0.0,
                    "subscriptions": 0,
                    "description": description,
                    "tag": tag,
                    "source": "lethamyr",
                    "url": f"{SITE}/maps/{map_id}",
                }
            )
            if len(results) >= limit:
                break
        return results

    @staticmethod
    def _parse_featured(soup: BeautifulSoup) -> dict | None:
        for link in soup.select('a[href^="/maps/"][alt]'):
            match = MAP_ID_RE.search(link.get("href") or "")
            alt = (link.get("alt") or "").strip()
            if not (match and alt.lower().startswith("view ")):
                continue
            title = alt[5:].strip()
            if not title:
                continue

            preview = ""
            node = link
            for _ in range(4):
                node = node.parent
                if node is None or not getattr(node, "get", None):
                    break
                style = node.get("style") or ""
                found = re.search(r"background-image:\s*url\(([^)]+)\)", style)
                if found and not preview:
                    preview = urljoin(SITE, found.group(1).strip("'\" "))

            description = ""
            views = 0
            downloads = 0
            section = link.find_parent("div")
            if section is not None:
                paragraph = section.find("p")
                if paragraph is not None:
                    description = paragraph.get_text(strip=True)
                section_text = section.get_text(" ", strip=True)
                views = LethamyrSource._to_int(re.search(r"([\d,.]+)\s*Views", section_text))
                downloads = LethamyrSource._to_int(
                    re.search(r"([\d,.]+)\s*Downloads", section_text)
                )

            return {
                "id": match.group(1),
                "name": title,
                "author": "Leth",
                "preview_url": preview,
                "rating": 0.0,
                "subscriptions": downloads,
                "views": views,
                "description": description,
                "tag": "",
                "source": "lethamyr",
                "url": f"{SITE}/maps/{match.group(1)}",
            }
        return None

    @staticmethod
    def _to_int(match) -> int:
        if not match:
            return 0
        digits = re.sub(r"[^\d]", "", match.group(1))
        return int(digits) if digits else 0

    async def get_map_info(self, map_id: str) -> dict | None:
        cached = _INFO_CACHE.get(str(map_id))
        if cached is not None and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]

        html = await self._get_text(f"{SITE}/maps/{map_id}", attempts=2)
        if not html:
            return None
        soup = BeautifulSoup(html, "html.parser")
        title_node = soup.find("h1")
        if title_node is None:
            return None

        headings = [heading.get_text(strip=True) for heading in soup.find_all("h2")]
        subtitle = headings[0] if headings else ""

        about = ""
        settings = ""
        section = None
        for node in soup.find_all(["h2", "p"]):
            text = node.get_text(strip=True)
            if node.name == "h2":
                lower = text.lower()
                if "about" in lower:
                    section = "about"
                elif "settings" in lower:
                    section = "settings"
                continue
            if section == "about" and not about:
                about = text
            elif section == "settings" and not settings:
                settings = text

        info: dict = {
            "id": str(map_id),
            "name": title_node.get_text(strip=True),
            "author": "Leth",
            "preview_url": "",
            "description": subtitle + ("\n\n" + about if about else ""),
            "recommended_settings": settings,
            "download_url": f"{SITE}/maps/{map_id}/download",
            "url": f"{SITE}/maps/{map_id}",
            "source": "lethamyr",
        }

        for page in range(1, 15):
            cards = await self.search_maps(page=page)
            if not cards:
                break
            for card in cards:
                if card["id"] == str(map_id):
                    info["preview_url"] = card["preview_url"]
                    break
            if info["preview_url"]:
                break
        _INFO_CACHE[str(map_id)] = (time.monotonic(), info)
        return info

    async def find_map_by_name(self, name: str) -> dict | None:
        if not name:
            return None
        normalized = self._normalize(name)
        if not normalized:
            return None
        for page in range(1, 15):
            cards = await self.search_maps(page=page)
            if not cards:
                break
            for card in cards:
                if self._normalize(card["name"]) == normalized:
                    return card
        for page in range(1, 15):
            cards = await self.search_maps(page=page)
            if not cards:
                break
            for card in cards:
                other = self._normalize(card["name"])
                if other and (normalized in other or other in normalized):
                    return card
        return None

    @staticmethod
    def _normalize(value: str) -> str:
        return re.sub(r"[^\w]+", "", value.lower())

    async def download_map(
        self, download_url: str, output_dir: Path, progress_callback=None, cancel_check=None
    ) -> list[Path] | None:
        if self._session is None:
            raise RuntimeError("LethamyrSource must be used as an async context manager")
        if not download_url.startswith(SITE):
            logger.warning("Blocked non-lethamyr download url: %s", download_url)
            return None

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        payload = await self._fetch_payload(download_url, progress_callback, cancel_check)
        if payload is None:
            return None

        if progress_callback:
            progress_callback(96.0, "extracting", 0, 0)
        try:
            await asyncio.to_thread(self._extract, payload, output_dir)
        except (zipfile.BadZipFile, OSError):
            logger.warning("lethamyr.com: downloaded file is not a valid zip")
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

    async def _fetch_payload(self, url: str, progress_callback, cancel_check) -> BytesIO | None:
        data, content_type, final_url = await self._stream(url, progress_callback, cancel_check)
        if data is None:
            return None

        if self._is_html(data, content_type):
            file_id = None
            match = re.search(r"/file/d/([\w-]+)", final_url or url)
            if match:
                file_id = match.group(1)
            if not file_id:
                match = re.search(r'name="id"\s+value="([\w-]+)"', data.decode("utf-8", "replace"))
                if match:
                    file_id = match.group(1)
            if file_id:
                direct = (
                    f"https://drive.usercontent.google.com/download?id={file_id}"
                    "&export=download&confirm=t"
                )
                logger.info("Google Drive redirect detected, retrying direct download")
                data, content_type, final_url = await self._stream(
                    direct, progress_callback, cancel_check
                )
                if data is None:
                    return None
                if self._is_html(data, content_type):
                    uuid = re.search(
                        r'name="uuid"\s+value="([\w-]+)"', data.decode("utf-8", "replace")
                    )
                    if uuid:
                        direct = (
                            f"https://drive.usercontent.google.com/download?id={file_id}"
                            f"&export=download&confirm=t&uuid={uuid.group(1)}"
                        )
                        data, content_type, final_url = await self._stream(
                            direct, progress_callback, cancel_check
                        )
                        if data is None:
                            return None
            if self._is_html(data, content_type):
                logger.warning("lethamyr.com: download page could not be resolved to a file")
                return None

        payload = BytesIO(data)
        if not data.startswith(b"PK"):
            logger.warning("lethamyr.com: downloaded content is not a zip archive")
            return None
        return payload

    async def _stream(
        self, url: str, progress_callback, cancel_check
    ) -> tuple[bytes | None, str, str]:
        if self._session is None:
            raise RuntimeError("LethamyrSource must be used as an async context manager")
        try:
            async with self._session.get(
                url, timeout=aiohttp.ClientTimeout(total=600)
            ) as response:
                if response.status != 200:
                    logger.warning("lethamyr.com download HTTP %s", response.status)
                    return None, "", url
                final_url = str(response.url)
                content_type = response.headers.get("content-type", "")
                total = int(response.headers.get("content-length", 0))
                buffer = bytearray()
                last_report = 0.0
                async for chunk in response.content.iter_chunked(65536):
                    if cancel_check is not None and cancel_check():
                        return None, content_type, final_url
                    buffer.extend(chunk)
                    if progress_callback and total:
                        now = asyncio.get_event_loop().time()
                        if now - last_report >= 0.2:
                            last_report = now
                            progress_callback(
                                min(95.0, len(buffer) / total * 95.0),
                                "downloading",
                                len(buffer),
                                total,
                            )
                return bytes(buffer), content_type, final_url
        except (aiohttp.ClientError, TimeoutError) as exc:
            logger.warning("lethamyr.com download failed: %s", exc)
            return None, "", url

    @staticmethod
    def _is_html(data: bytes, content_type: str) -> bool:
        if "text/html" in (content_type or "").lower():
            return True
        head = data[:200].lstrip().lower()
        return head.startswith(b"<!doctype html") or head.startswith(b"<html")

    @staticmethod
    def _extract(payload: BytesIO, output_dir: Path) -> None:
        with zipfile.ZipFile(payload) as archive:
            total = 0
            for member in archive.infolist():
                name = member.filename
                if name.startswith(("/", "\\")) or ".." in Path(name).parts:
                    raise zipfile.BadZipFile(f"unsafe path in archive: {name}")
                if member.file_size > MAX_SINGLE_FILE:
                    raise zipfile.BadZipFile(f"file too large in archive: {name}")
                total += member.file_size
            if total > MAX_UNCOMPRESSED:
                raise zipfile.BadZipFile("archive is too large after extraction")
            archive.extractall(output_dir)
