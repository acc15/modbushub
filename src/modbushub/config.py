"""Configuration loading for modbushub."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ServerConfig:
    """Listener settings."""

    device_host: str = "0.0.0.0"
    device_port: int = 8080
    client_host: str = "0.0.0.0"
    client_port: int = 5020
    client_handshake_timeout: float = 5.0


@dataclass(frozen=True, slots=True)
class Config:
    """Hub configuration: listeners and the IP -> unit ID mapping."""

    server: ServerConfig
    devices: dict[str, int]


def load_config(path: str | Path) -> Config:
    """Read a TOML configuration file."""
    with Path(path).open("rb") as file:
        raw = tomllib.load(file)
    return Config(
        server=ServerConfig(**raw.get("server", {})),
        devices=raw.get("devices", {}),
    )
