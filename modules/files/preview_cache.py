from __future__ import annotations

import asyncio
import hashlib
import logging
from pathlib import Path

import aiohttp

logger = logging.getLogger(__name__)

THUMB_SIZE = (280, 158)
MAX_PREVIEW_BYTES = 20 * 1024 * 1024
MAX_PREVIEW_PIXELS = 40_000_000


class PreviewCache:
    def __init__(self, cache_dir: Path):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def path_for(self, url: str) -> Path:
        digest = hashlib.sha1((url or "").encode("utf-8")).hexdigest()
        return self.cache_dir / f"{digest}.img"

    def thumb_path(self, url: str) -> Path:
        digest = hashlib.sha1((url or "").encode("utf-8")).hexdigest()
        width, height = THUMB_SIZE
        return self.cache_dir / f"{digest}_{width}x{height}.jpg"

    def local_path(self, url: str) -> Path | None:
        if not url:
            return None
        candidate = self.path_for(url)
        return candidate if candidate.exists() else None

    def display_path(self, url: str) -> Path | None:
        if not url:
            return None
        thumb = self.thumb_path(url)
        if thumb.exists():
            return thumb
        return self.local_path(url)

    async def fetch(self, session: aiohttp.ClientSession, url: str) -> Path | None:
        if not url:
            return None
        target = self.path_for(url)
        if target.exists():
            await self._ensure_thumb(target, url)
            return target
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=20)) as response:
                if response.status != 200:
                    return None
                length = int(response.headers.get("content-length") or 0)
                if length > MAX_PREVIEW_BYTES:
                    logger.debug("Preview too large (%s bytes): %s", length, url)
                    return None
                data = bytearray()
                async for chunk in response.content.iter_chunked(65536):
                    data.extend(chunk)
                    if len(data) > MAX_PREVIEW_BYTES:
                        logger.debug("Preview exceeded size limit: %s", url)
                        return None
                target.write_bytes(bytes(data))
        except (aiohttp.ClientError, OSError, asyncio.TimeoutError) as exc:
            logger.debug("Preview download failed (%s): %s", url, exc)
            return None
        await self._ensure_thumb(target, url)
        return target

    async def _ensure_thumb(self, source: Path, url: str) -> None:
        thumb = self.thumb_path(url)
        if thumb.exists():
            return
        try:
            await asyncio.to_thread(self._make_thumb, source, thumb)
        except Exception as exc:
            logger.debug("Thumbnail failed (%s): %s", url, exc)

    @staticmethod
    def _make_thumb(source: Path, target: Path) -> None:
        from PIL import Image

        with Image.open(source) as handle:
            if handle.width * handle.height > MAX_PREVIEW_PIXELS:
                raise ValueError("image is too large to make a thumbnail")
            image = handle.convert("RGB")
            image.thumbnail(THUMB_SIZE, Image.LANCZOS)
            image.save(target, "JPEG", quality=82)

    async def warm(
        self, urls: list[str], concurrency: int = 6, on_progress=None, step: int = 16
    ) -> None:
        pending = [url for url in dict.fromkeys(urls) if url and not self.thumb_path(url).exists()]
        if not pending:
            return
        semaphore = asyncio.Semaphore(concurrency)
        done = 0
        lock = asyncio.Lock()

        async def worker(session: aiohttp.ClientSession, url: str) -> None:
            nonlocal done
            async with semaphore:
                result = await self.fetch(session, url)
            if result is None:
                return
            async with lock:
                done += 1
                if on_progress is not None and done % step == 0:
                    on_progress(done, len(pending))

        async with aiohttp.ClientSession() as session:
            await asyncio.gather(*(worker(session, url) for url in pending), return_exceptions=True)
        if on_progress is not None:
            on_progress(done, len(pending))
