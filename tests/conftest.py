"""Shared test helpers."""

from __future__ import annotations

import asyncio
import contextlib
import socket
from collections.abc import AsyncIterator

import pytest

from modbushub import Config, Hub, ServerConfig


def free_ports() -> tuple[int, int]:
    """Return two currently free loopback ports."""
    with socket.socket() as first, socket.socket() as second:
        first.bind(("127.0.0.1", 0))
        second.bind(("127.0.0.1", 0))
        return int(first.getsockname()[1]), int(second.getsockname()[1])


async def start_hub(
    devices: dict[str, int],
    *,
    handshake_timeout: float = 1.0,
) -> Hub:
    """Start a hub on loopback with free ports."""
    device_port, client_port = free_ports()
    config = Config(
        server=ServerConfig(
            device_host="127.0.0.1",
            device_port=device_port,
            client_host="127.0.0.1",
            client_port=client_port,
            client_handshake_timeout=handshake_timeout,
        ),
        devices=devices,
    )
    hub = Hub(config)
    await hub.start()
    return hub


async def wait_online(hub: Hub, unit_id: int, timeout: float = 1.0) -> None:
    """Wait until the given unit ID is connected."""
    async with asyncio.timeout(timeout):
        while unit_id not in hub.links:
            await asyncio.sleep(0.001)


async def close_writer(writer: asyncio.StreamWriter | None) -> None:
    """Close a stream writer without failing the test on teardown races."""
    if writer is None:
        return
    writer.close()
    with contextlib.suppress(Exception):
        await writer.wait_closed()


@pytest.fixture
async def hub() -> AsyncIterator[Hub]:
    """A hub with one loopback device on unit 1."""
    instance = await start_hub({"127.0.0.1": 1})
    try:
        yield instance
    finally:
        await instance.close()
