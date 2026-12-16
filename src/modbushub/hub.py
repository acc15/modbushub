"""Async TCP hub that pairs device links with client links by Modbus unit ID."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from dataclasses import dataclass

from .config import Config

logger = logging.getLogger(__name__)

READ_SIZE = 64 * 1024


@dataclass(slots=True)
class Link:
    """A live device connection and its optional client."""

    conn: asyncio.StreamWriter
    client: asyncio.StreamWriter | None = None

    def close(self) -> None:
        if self.client is not None:
            self.client.close()
            self.client = None
        self.conn.close()


class Hub:
    """Accept device links and expose them to clients by unit ID."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.links: dict[int, Link] = {}
        self._device_server: asyncio.AbstractServer | None = None
        self._client_server: asyncio.AbstractServer | None = None

    async def start(self) -> None:
        """Bind both listeners."""
        try:
            self._device_server = await asyncio.start_server(
                self._handle_device,
                self.config.server.device_host,
                self.config.server.device_port,
            )
            self._client_server = await asyncio.start_server(
                self._handle_client,
                self.config.server.client_host,
                self.config.server.client_port,
            )
        except BaseException:
            await self.close()
            raise
        logger.info(
            "listening: devices %s:%d, clients %s:%d",
            self.config.server.device_host,
            self.config.server.device_port,
            self.config.server.client_host,
            self.config.server.client_port,
        )

    async def serve_forever(self) -> None:
        """Run until cancelled."""
        await self.start()
        try:
            await asyncio.Event().wait()
        finally:
            await self.close()

    async def close(self) -> None:
        """Close listeners and active links."""
        device_server, self._device_server = self._device_server, None
        client_server, self._client_server = self._client_server, None
        servers = [server for server in (device_server, client_server) if server]
        for server in servers:
            server.close()
        for link in self.links.values():
            link.close()
        self.links.clear()
        for server in servers:
            await server.wait_closed()

    async def _handle_device(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        try:
            peer = writer.get_extra_info("peername")
            ip = str(peer[0]) if peer else None
            unit_id = self.config.devices.get(ip) if ip is not None else None
            if unit_id is None or self._device_server is None:
                logger.warning("unknown device from %s", ip)
                return

            previous = self.links.pop(unit_id, None)
            if previous is not None:
                previous.close()
            link = Link(writer)
            self.links[unit_id] = link
            logger.info("device %s -> unit %d", ip, unit_id)
            try:
                while data := await reader.read(READ_SIZE):
                    client = link.client
                    if client is not None:
                        try:
                            client.write(data)
                            await client.drain()
                        except (ConnectionError, OSError) as exc:
                            logger.debug("device %s: client write failed: %s", ip, exc)
                            client.close()
                            link.client = None
            except (ConnectionError, OSError) as exc:
                logger.debug("device %s: connection lost: %s", ip, exc)
            finally:
                if self.links.get(unit_id) is link:
                    del self.links[unit_id]
                link.close()
                logger.info("device %s disconnected", ip)
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()

    async def _handle_client(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        peer = writer.get_extra_info("peername")
        try:
            if self._client_server is None:
                return
            timeout = self.config.server.client_handshake_timeout
            try:
                first = await asyncio.wait_for(reader.readexactly(1), timeout=timeout)
            except TimeoutError:
                logger.warning("client %s: no unit ID within %.1fs", peer, timeout)
                return
            except asyncio.IncompleteReadError:
                logger.info("client %s: disconnected before unit ID", peer)
                return

            unit_id = first[0]
            link = self.links.get(unit_id)
            if link is None:
                logger.warning("client %s: unit %d offline or unknown", peer, unit_id)
                return
            if link.client is not None:
                logger.warning("client %s: unit %d busy", peer, unit_id)
                return

            link.client = writer
            logger.info("client %s -> unit %d", peer, unit_id)
            try:
                link.conn.write(first)
                await link.conn.drain()
                while data := await reader.read(READ_SIZE):
                    link.conn.write(data)
                    await link.conn.drain()
            except (ConnectionError, OSError) as exc:
                logger.debug("client %s: unit %d connection lost: %s", peer, unit_id, exc)
            finally:
                if link.client is writer:
                    link.client = None
                logger.info("client %s disconnected", peer)
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()
