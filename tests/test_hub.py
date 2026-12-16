"""End-to-end tests for the TCP hub over loopback."""

from __future__ import annotations

import asyncio

from modbushub import Hub
from tests.conftest import close_writer, start_hub, wait_online


async def connect_device(hub: Hub) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
    return await asyncio.open_connection("127.0.0.1", hub.config.server.device_port)


async def connect_client(hub: Hub) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
    return await asyncio.open_connection("127.0.0.1", hub.config.server.client_port)


async def test_routes_client_to_device(hub: Hub) -> None:
    device_reader, device_writer = await connect_device(hub)
    await wait_online(hub, 1)
    client_reader, client_writer = await connect_client(hub)
    try:
        client_writer.write(b"\x01hello")
        await client_writer.drain()

        assert await asyncio.wait_for(device_reader.readexactly(6), 1.0) == b"\x01hello"

        device_writer.write(b"world")
        await device_writer.drain()
        assert await asyncio.wait_for(client_reader.readexactly(5), 1.0) == b"world"
    finally:
        await close_writer(client_writer)
        await close_writer(device_writer)


async def test_unknown_device_is_closed() -> None:
    hub = await start_hub({"192.0.2.1": 1})
    try:
        reader, writer = await asyncio.open_connection("127.0.0.1", hub.config.server.device_port)
        try:
            assert await asyncio.wait_for(reader.read(), 1.0) == b""
        finally:
            await close_writer(writer)
    finally:
        await hub.close()


async def test_unknown_unit_is_closed(hub: Hub) -> None:
    _device_reader, device_writer = await connect_device(hub)
    await wait_online(hub, 1)
    client_reader, client_writer = await connect_client(hub)
    try:
        client_writer.write(b"\x02")
        await client_writer.drain()
        assert await asyncio.wait_for(client_reader.read(), 1.0) == b""
    finally:
        await close_writer(client_writer)
        await close_writer(device_writer)


async def test_offline_unit_is_closed(hub: Hub) -> None:
    client_reader, client_writer = await connect_client(hub)
    try:
        client_writer.write(b"\x01")
        await client_writer.drain()
        assert await asyncio.wait_for(client_reader.read(), 1.0) == b""
    finally:
        await close_writer(client_writer)


async def test_busy_unit_rejects_second_client(hub: Hub) -> None:
    device_reader, device_writer = await connect_device(hub)
    await wait_online(hub, 1)
    first_reader, first_writer = await connect_client(hub)
    second_writer: asyncio.StreamWriter | None = None
    try:
        first_writer.write(b"\x01a")
        await first_writer.drain()
        assert await asyncio.wait_for(device_reader.readexactly(2), 1.0) == b"\x01a"

        second_reader, second_writer = await connect_client(hub)
        second_writer.write(b"\x01b")
        await second_writer.drain()
        assert await asyncio.wait_for(second_reader.read(), 1.0) == b""

        device_writer.write(b"ok")
        await device_writer.drain()
        assert await asyncio.wait_for(first_reader.readexactly(2), 1.0) == b"ok"
    finally:
        await close_writer(first_writer)
        await close_writer(second_writer)
        await close_writer(device_writer)


async def test_client_disconnect_keeps_device_online(hub: Hub) -> None:
    device_reader, device_writer = await connect_device(hub)
    await wait_online(hub, 1)
    first_writer = None
    second_writer = None
    try:
        _first_reader, first_writer = await connect_client(hub)
        first_writer.write(b"\x01a")
        await first_writer.drain()
        assert await asyncio.wait_for(device_reader.readexactly(2), 1.0) == b"\x01a"

        await close_writer(first_writer)
        first_writer = None
        async with asyncio.timeout(1.0):
            while (link := hub.links.get(1)) is not None and link.client is not None:
                await asyncio.sleep(0.001)
        assert 1 in hub.links

        second_reader, second_writer = await connect_client(hub)
        second_writer.write(b"\x01b")
        await second_writer.drain()
        assert await asyncio.wait_for(device_reader.readexactly(2), 1.0) == b"\x01b"

        device_writer.write(b"ok")
        await device_writer.drain()
        assert await asyncio.wait_for(second_reader.readexactly(2), 1.0) == b"ok"
    finally:
        await close_writer(first_writer)
        await close_writer(second_writer)
        await close_writer(device_writer)


async def test_silent_client_is_closed() -> None:
    hub = await start_hub({"127.0.0.1": 1}, handshake_timeout=0.05)
    try:
        reader, writer = await asyncio.open_connection("127.0.0.1", hub.config.server.client_port)
        try:
            assert await asyncio.wait_for(reader.read(), 1.0) == b""
        finally:
            await close_writer(writer)
    finally:
        await hub.close()


async def test_stale_device_data_is_discarded(hub: Hub) -> None:
    device_reader, device_writer = await connect_device(hub)
    await wait_online(hub, 1)
    client_writer: asyncio.StreamWriter | None = None
    try:
        device_writer.write(b"stale")
        await device_writer.drain()
        await asyncio.sleep(0.05)

        client_reader, client_writer = await connect_client(hub)
        client_writer.write(b"\x01req")
        await client_writer.drain()
        assert await asyncio.wait_for(device_reader.readexactly(4), 1.0) == b"\x01req"

        device_writer.write(b"resp")
        await device_writer.drain()
        assert await asyncio.wait_for(client_reader.readexactly(4), 1.0) == b"resp"
    finally:
        await close_writer(client_writer)
        await close_writer(device_writer)


async def test_device_reconnect(hub: Hub) -> None:
    device_reader, device_writer = await connect_device(hub)
    await wait_online(hub, 1)
    client_reader, client_writer = await connect_client(hub)
    try:
        client_writer.write(b"\x01x")
        await client_writer.drain()
        assert await asyncio.wait_for(device_reader.readexactly(2), 1.0) == b"\x01x"

        await close_writer(device_writer)
        assert await asyncio.wait_for(client_reader.read(), 1.0) == b""

        device2_reader, device2_writer = await connect_device(hub)
        try:
            await wait_online(hub, 1)
            _client2_reader, client2_writer = await connect_client(hub)
            try:
                client2_writer.write(b"\x01y")
                await client2_writer.drain()
                assert await asyncio.wait_for(device2_reader.readexactly(2), 1.0) == b"\x01y"
            finally:
                await close_writer(client2_writer)
        finally:
            await close_writer(device2_writer)
    finally:
        await close_writer(client_writer)


async def test_new_device_connection_replaces_old(hub: Hub) -> None:
    device1_reader, device1_writer = await connect_device(hub)
    await wait_online(hub, 1)

    device2_reader, device2_writer = await connect_device(hub)
    try:
        assert await asyncio.wait_for(device1_reader.read(), 1.0) == b""
        await wait_online(hub, 1)

        _client_reader, client_writer = await connect_client(hub)
        try:
            client_writer.write(b"\x01z")
            await client_writer.drain()
            assert await asyncio.wait_for(device2_reader.readexactly(2), 1.0) == b"\x01z"
        finally:
            await close_writer(client_writer)
    finally:
        await close_writer(device1_writer)
        await close_writer(device2_writer)
