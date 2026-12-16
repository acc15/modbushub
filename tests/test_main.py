"""CLI argument tests."""

from modbushub.__main__ import DEFAULT_CONFIG, _parse_args


def test_default_config() -> None:
    args = _parse_args([])

    assert args.config == DEFAULT_CONFIG
    assert args.debug is False


def test_config_and_debug() -> None:
    args = _parse_args(["config.toml", "--debug"])

    assert args.config == "config.toml"
    assert args.debug is True
