#!/usr/bin/env bash
# Stop x11-profile-card and remove what install.sh added (and its cache).
set -euo pipefail

unit="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/x11-profile-card.service"

systemctl --user disable --now x11-profile-card.service 2>/dev/null || true
rm -f "$unit" "$HOME/.local/bin/x11-profile-card"
rm -rf "${XDG_DATA_HOME:-$HOME/.local/share}/x11-profile-card" "${XDG_CACHE_HOME:-$HOME/.cache}/x11-profile-card"
systemctl --user daemon-reload

echo "x11-profile-card removed."
