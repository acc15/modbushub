#!/usr/bin/env python3
"""Minimal Modbus RTU identity responder for modbushub."""

import asyncio
import struct
import sys

# model, serial hi, serial lo, firmware x100
IDENTITY = (1, 0, 12345, 141)


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


async def main(host: str, port: int) -> None:
    reader, writer = await asyncio.open_connection(host, port)
    print(f"connected to {host}:{port}")
    try:
        while True:
            try:
                request = await reader.readexactly(8)
            except asyncio.IncompleteReadError:
                break
            unit, function, start, quantity = struct.unpack(">BBHH", request[:6])
            if function != 3 or start != 0 or quantity != 4:
                print("unsupported request")
                break
            data = struct.pack(">4H", *IDENTITY)
            response = bytes([unit, 3, len(data)]) + data
            response += crc16(response).to_bytes(2, "little")
            writer.write(response)
            await writer.drain()
    finally:
        writer.close()
        await writer.wait_closed()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: fake_device.py HOST PORT")
    asyncio.run(main(sys.argv[1], int(sys.argv[2])))
