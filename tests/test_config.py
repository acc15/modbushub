"""Configuration loading tests."""

import tomllib
from pathlib import Path

import pytest

from modbushub import load_config


def write_config(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "modbushub.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_defaults(tmp_path: Path) -> None:
    config = load_config(write_config(tmp_path, '[devices]\n"127.0.0.1" = 1\n'))

    assert config.server.device_host == "0.0.0.0"
    assert config.server.device_port == 8080
    assert config.server.client_host == "0.0.0.0"
    assert config.server.client_port == 5020
    assert config.server.client_handshake_timeout == 5.0
    assert config.devices == {"127.0.0.1": 1}


def test_custom_server(tmp_path: Path) -> None:
    config = load_config(
        write_config(
            tmp_path,
            """
            [server]
            device_host = "127.0.0.1"
            device_port = 18080
            client_host = "127.0.0.2"
            client_port = 15020
            client_handshake_timeout = 2.5

            [devices]
            "192.168.1.27" = 1
            "192.168.1.29" = 4
            """,
        )
    )

    assert config.server.device_host == "127.0.0.1"
    assert config.server.device_port == 18080
    assert config.server.client_host == "127.0.0.2"
    assert config.server.client_port == 15020
    assert config.server.client_handshake_timeout == 2.5
    assert config.devices == {
        "192.168.1.27": 1,
        "192.168.1.29": 4,
    }


def test_missing_devices_is_empty(tmp_path: Path) -> None:
    config = load_config(write_config(tmp_path, "[server]\ndevice_port = 8080\n"))

    assert config.devices == {}


def test_invalid_toml(tmp_path: Path) -> None:
    path = write_config(tmp_path, "[devices\n")

    with pytest.raises(tomllib.TOMLDecodeError):
        load_config(path)


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_config(tmp_path / "missing.toml")
