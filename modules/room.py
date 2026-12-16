from __future__ import annotations

import asyncio
import json
import logging
import secrets
import socket
from pathlib import Path

import aiohttp
from aiohttp import web

logger = logging.getLogger(__name__)

ROOM_PORT = 4040
DISCOVERY_PORT = 4041
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 4
PACK_VERSION = 1


def local_address() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("10.255.255.255", 1))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def generate_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def normalize_code(text: str) -> str:
    return "".join(ch for ch in (text or "").upper() if ch in CODE_ALPHABET)[:CODE_LENGTH]


def build_manifest(maps: list[dict]) -> dict:
    entries = []
    for item in maps:
        entries.append(
            {
                "id": str(item.get("id") or ""),
                "name": str(item.get("name") or ""),
                "author": str(item.get("author") or ""),
                "slot": str(item.get("slot") or ""),
                "files": [
                    {"name": Path(name).name, "size": int(size), "sha1": str(digest)}
                    for name, size, digest in (item.get("files") or [])
                ],
            }
        )
    return {"version": PACK_VERSION, "maps": entries}


class RoomServer:
    def __init__(self, room_code: str, manifest: dict, files_root: Path, ready_callback=None):
        self.room_code = normalize_code(room_code)
        self.manifest = manifest
        self.files_root = Path(files_root)
        self.ready_callback = ready_callback
        self.address = local_address()
        self.ready: dict[str, str] = {}
        self.hostname = socket.gethostname()
        self._runner: web.AppRunner | None = None
        self._transport = None
        self._discovery_task: asyncio.Task | None = None

    @property
    def port(self) -> int:
        if self._runner is not None and self._runner.addresses:
            return int(self._runner.addresses[0][1])
        return ROOM_PORT

    async def start(self) -> None:
        app = web.Application()
        app.router.add_get("/room", self._handle_room)
        app.router.add_post("/ready", self._handle_ready)
        app.router.add_get("/file/{map_id}/{file_name}", self._handle_file)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "0.0.0.0", ROOM_PORT)
        await site.start()
        self._runner = runner
        self._discovery_task = asyncio.create_task(self._discovery_loop())
        logger.info("Room %s listening on %s:%s", self.room_code, self.address, self.port)

    async def stop(self) -> None:
        if self._discovery_task is not None:
            self._discovery_task.cancel()
            self._discovery_task = None
        if self._runner is not None:
            await self._runner.cleanup()
            self._runner = None

    async def _discovery_loop(self) -> None:
        loop = asyncio.get_running_loop()
        transport, _ = await loop.create_datagram_endpoint(
            lambda: _DiscoveryProtocol(self.room_code, self.address, self.port),
            local_addr=("0.0.0.0", DISCOVERY_PORT),
            allow_broadcast=True,
        )
        self._transport = transport
        try:
            while True:
                await asyncio.sleep(3600)
        finally:
            transport.close()

    async def _handle_room(self, request: web.Request) -> web.Response:
        payload = {
            "code": self.room_code,
            "host": socket.gethostname(),
            "manifest": self.manifest,
            "ready": self.ready,
        }
        return web.json_response(payload)

    async def _handle_ready(self, request: web.Request) -> web.Response:
        data = await request.json()
        player = str(data.get("player") or "player")[:40]
        state = str(data.get("state") or "ready")[:20]
        self.ready[player] = state
        if self.ready_callback is not None:
            self.ready_callback(dict(self.ready))
        return web.json_response({"ok": True})

    async def _handle_file(self, request: web.Request) -> web.StreamResponse:
        map_id = request.match_info["map_id"]
        file_name = Path(request.match_info["file_name"]).name
        target = self.files_root / map_id / file_name
        if not target.is_file() or self.files_root not in target.resolve().parents:
            raise web.HTTPNotFound()
        response = web.StreamResponse(
            headers={
                "Content-Type": "application/octet-stream",
                "Content-Length": str(target.stat().st_size),
            }
        )
        await response.prepare(request)
        with open(target, "rb") as handle:
            while chunk := handle.read(65536):
                await response.write(chunk)
        await response.write_eof()
        return response


class _DiscoveryProtocol(asyncio.DatagramProtocol):
    def __init__(self, code: str, address: str, port: int):
        self.code = code
        self.address = address
        self.port = port
        self.transport: asyncio.DatagramTransport | None = None

    def connection_made(self, transport) -> None:
        self.transport = transport

    def datagram_received(self, data: bytes, addr) -> None:
        try:
            message = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return
        if message.get("cellhub") != "discover" or str(message.get("code")) != self.code:
            return
        reply = json.dumps(
            {"cellhub": "room", "code": self.code, "address": self.address, "port": self.port}
        ).encode("utf-8")
        if self.transport is not None:
            self.transport.sendto(reply, addr)


async def discover_host(code: str, timeout: float = 2.5) -> tuple[str, int] | None:
    loop = asyncio.get_running_loop()
    future: asyncio.Future = loop.create_future()

    class Client(asyncio.DatagramProtocol):
        def datagram_received(self, data: bytes, addr) -> None:
            try:
                message = json.loads(data.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return
            if message.get("cellhub") != "room" or str(message.get("code")) != code:
                return
            if not future.done():
                future.set_result((str(message["address"]), int(message["port"])))

    transport, _ = await loop.create_datagram_endpoint(
        Client, local_addr=("0.0.0.0", 0), allow_broadcast=True
    )
    try:
        payload = json.dumps({"cellhub": "discover", "code": code}).encode("utf-8")
        transport.sendto(payload, ("255.255.255.255", DISCOVERY_PORT))
        try:
            return await asyncio.wait_for(future, timeout=timeout)
        except asyncio.TimeoutError:
            return None
    finally:
        transport.close()


class RoomClient:
    def __init__(self, address: str, port: int = ROOM_PORT):
        self.address = address
        self.port = port
        self._session: aiohttp.ClientSession | None = None

    @property
    def base_url(self) -> str:
        return f"http://{self.address}:{self.port}"

    async def __aenter__(self) -> RoomClient:
        self._session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, *args) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None

    async def fetch_room(self) -> dict | None:
        if self._session is None:
            raise RuntimeError("RoomClient must be used as an async context manager")
        try:
            async with self._session.get(
                f"{self.base_url}/room", timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                if response.status != 200:
                    return None
                return await response.json()
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as exc:
            logger.warning("Could not reach the room: %s", exc)
            return None

    async def download_file(
        self, map_id: str, file_name: str, target: Path, progress_callback=None
    ) -> bool:
        if self._session is None:
            raise RuntimeError("RoomClient must be used as an async context manager")
        target = Path(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            async with self._session.get(
                f"{self.base_url}/file/{map_id}/{file_name}",
                timeout=aiohttp.ClientTimeout(total=600),
            ) as response:
                if response.status != 200:
                    return False
                total = int(response.headers.get("content-length", 0))
                done = 0
                with open(target, "wb") as handle:
                    async for chunk in response.content.iter_chunked(65536):
                        handle.write(chunk)
                        done += len(chunk)
                        if progress_callback is not None and total:
                            progress_callback(done, total)
                return True
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as exc:
            logger.warning("File download from the room failed: %s", exc)
            return False

    async def send_ready(self, player: str, state: str = "ready") -> bool:
        if self._session is None:
            raise RuntimeError("RoomClient must be used as an async context manager")
        try:
            async with self._session.post(
                f"{self.base_url}/ready",
                json={"player": player, "state": state},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as response:
                return response.status == 200
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
            return False
