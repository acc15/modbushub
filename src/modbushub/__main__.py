"""Entry point for modbushub."""

from __future__ import annotations

import argparse
import asyncio
import logging

from .config import load_config
from .hub import Hub

DEFAULT_CONFIG = "modbushub.toml"
LOG_FORMAT = "[%(asctime)s.%(msecs)03d][%(levelname)s][%(name)s] %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%dT%H:%M:%S"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="modbushub",
        description="Expose inbound Modbus RTU links to clients by unit ID.",
    )
    parser.add_argument(
        "config",
        nargs="?",
        default=DEFAULT_CONFIG,
        help=f"TOML configuration file (default: {DEFAULT_CONFIG})",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="enable debug logging",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Load the configuration and run the hub."""
    args = _parse_args(argv)
    logging.basicConfig(
        format=LOG_FORMAT,
        datefmt=LOG_DATE_FORMAT,
        level=logging.DEBUG if args.debug else logging.INFO,
    )
    asyncio.run(Hub(load_config(args.config)).serve_forever())


if __name__ == "__main__":
    main()
