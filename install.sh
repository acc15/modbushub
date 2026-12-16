#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
CONFIG_DIR="$CONFIG_HOME/modbushub"
CONFIG_FILE="$CONFIG_DIR/modbushub.toml"
UNIT_DIR="$CONFIG_HOME/systemd/user"
UNIT_FILE="$UNIT_DIR/modbushub.service"

if [ "$(id -u)" -eq 0 ]; then
    echo "run install.sh as the user who will own the service, not as root" >&2
    exit 1
fi

check_python() {
    [ -x "$1" ] && "$1" -c 'import sys; raise SystemExit(sys.version_info < (3, 14))'
}

PYTHON=/usr/bin/python3
if ! check_python "$PYTHON"; then
    PYTHON="$(command -v python3 || true)"
fi
if ! check_python "$PYTHON"; then
    echo "Python 3.14 or newer is required" >&2
    exit 1
fi

install -d -m 0755 "$CONFIG_DIR" "$UNIT_DIR"

if [ ! -f "$CONFIG_FILE" ]; then
    cat >"$CONFIG_FILE" <<'EOF'
[server]
device_host = "0.0.0.0"
device_port = 8080
client_host = "0.0.0.0"
client_port = 5020

[devices]
# "192.168.1.51" = 1
EOF
    echo "created $CONFIG_FILE; fill in [devices] before starting"
fi

cat >"$UNIT_FILE" <<EOF
[Unit]
Description=modbushub TCP hub

[Service]
Type=simple
Environment="PYTHONPATH=$PROJECT_DIR/src"
Environment=PYTHONUNBUFFERED=1
ExecStart="$PYTHON" -m modbushub "$CONFIG_FILE"
Restart=on-failure
RestartSec=2
SyslogIdentifier=modbushub

[Install]
WantedBy=default.target
EOF

systemctl --user daemon-reload

cat <<EOF
installed:
  unit:   $UNIT_FILE
  config: $CONFIG_FILE

enable and start:
  systemctl --user enable --now modbushub

to keep it running without an active login:
  sudo loginctl enable-linger $USER
EOF
