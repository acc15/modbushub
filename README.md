# modbushub

A small, always-on TCP hub for Modbus RTU devices that connect **as TCP
clients**.

Some devices — for example, serial-to-network bridges and embedded
controllers — work in the opposite direction from a usual Modbus setup: the
device connects as a TCP client to a configured server on port `8080`, then
exchanges raw Modbus RTU frames over that socket. This hub accepts those
connections and keeps them open, so short-lived scripts can connect to the hub
instead of to the device.

The hub does not parse Modbus frames. It maps the device's peer IP to a Modbus
unit ID, and routes a client connection to the right device using the first byte
of the client's first RTU frame (the unit ID). Everything after that is a plain
byte bridge.

## Install

```sh
uv sync
```

or:

```sh
pip install modbushub
```

## Configure

Create `modbushub.toml`:

```toml
[server]
# Optional; these are the defaults.
device_host = "0.0.0.0"          # where devices connect
device_port = 8080
client_host = "0.0.0.0"          # where scripts connect
client_port = 5020
client_handshake_timeout = 5.0

[devices]
# Peer IP -> Modbus unit ID.
"192.168.1.27" = 1
"192.168.1.29" = 4
```

IP keys must be quoted: TOML treats unquoted dots as nested-key separators.

The unit ID must match the address configured on the device. Duplicate unit
IDs are not validated; keep them distinct.

## Run

```sh
uv run modbushub modbushub.toml
uv run modbushub modbushub.toml --debug
```

The same through the module entry point:

```sh
uv run python -m modbushub modbushub.toml --debug
```

The config path defaults to `modbushub.toml` in the current directory, so
`uv run modbushub` and `uv run modbushub --debug` work too.

The device listener and the client listener are independent. A device
connection is matched by its peer IP and kept open until it disconnects. A
client connection is accepted only if its first byte is a known, online unit
ID. One client per device is allowed at a time; a second client is closed.

## systemd user service

Install the user service from a clone:

```sh
git clone https://github.com/acc15/modbushub
cd modbushub
./install.sh
systemctl --user enable --now modbushub
```

`install.sh` writes:

- unit: `${XDG_CONFIG_HOME:-~/.config}/systemd/user/modbushub.service`
- config: `${XDG_CONFIG_HOME:-~/.config}/modbushub/modbushub.toml`

The sample config is created only if it does not exist; fill in `[devices]`
before starting. The service runs the cloned sources with the system
`python3` (3.14 or newer) and `PYTHONPATH=src`, so no virtualenv is required.

The service is user-level, so use `systemctl --user`:

```sh
systemctl --user status modbushub
journalctl --user -u modbushub -f
```

To keep it running without an active login, enable lingering once:

```sh
sudo loginctl enable-linger "$USER"
```

Uninstall:

```sh
./uninstall.sh
```

This stops and removes the unit but leaves the config in place.

## Testing without hardware

`scripts/fake_device.py` connects to the device listener and answers a
Modbus RTU read-holding-registers request for registers `0..3` (four 16-bit
identity values).

```sh
uv run modbushub modbushub.toml
uv run python scripts/fake_device.py 127.0.0.1 8080
```

The config must map the fake device's peer IP to a unit ID:

```toml
[devices]
"127.0.0.1" = 1
```

A minimal raw Modbus RTU client over TCP:

```python
import socket
import struct


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


unit_id = 1
request = struct.pack(">BBHH", unit_id, 3, 0, 4)
frame = request + crc16(request).to_bytes(2, "little")

with socket.create_connection(("127.0.0.1", 5020), timeout=2) as sock:
    sock.sendall(frame)
    print(sock.recv(64).hex())
```

The fake device exits on any request other than the 4-register identity read.

## Client example

Any Modbus RTU client can connect to the client port over plain TCP. The first
byte of the first frame selects the target unit ID and must match an entry in
`[devices]`; after that the connection is a transparent byte bridge:

```python
# `frame` is an ordinary Modbus RTU request, including its CRC.
with socket.create_connection(("hub", 5020), timeout=2) as sock:
    sock.sendall(frame)
    response = sock.recv(256)
```

The hub is transparent: the device still speaks ordinary Modbus RTU frames.

## Behavior

- device connections are matched by peer IP; unknown IPs are logged and
  disconnected;
- client's first byte selects the unit ID;
- unknown, offline, or busy unit IDs are logged and disconnected;
- the device connection stays open when a client disconnects;
- data from the device is discarded while no client is attached;
- one client per device at a time;
- no identity reads, no CRC checks, and no Modbus stack in the hub.

## Limitations

- device IPs should be stable (DHCP reservations);
- device unit IDs must be distinct and match the configuration;
- a hub restart drops device connections; some devices reconnect on their own,
  others need a power cycle;
- there is no authentication: run the hub on a trusted LAN or behind a VPN;
- the client port speaks **Modbus RTU over TCP**, not Modbus TCP (no MBAP).

## Development

```sh
uv sync
just check
```
