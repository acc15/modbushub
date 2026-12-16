#!/usr/bin/env bash
set -euo pipefail

CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
UNIT_FILE="$CONFIG_HOME/systemd/user/modbushub.service"

if [ "$(id -u)" -eq 0 ]; then
    echo "run uninstall.sh as the user who owns the service, not as root" >&2
    exit 1
fi

systemctl --user disable --now modbushub.service 2>/dev/null || true
rm -f "$UNIT_FILE"
systemctl --user daemon-reload
systemctl --user reset-failed modbushub.service 2>/dev/null || true

echo "removed $UNIT_FILE"
echo "config was left in place"
