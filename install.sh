#!/usr/bin/env bash
# Install x11-profile-card for the current user and start it at login.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
share="${XDG_DATA_HOME:-$HOME/.local/share}/x11-profile-card"
bin="$HOME/.local/bin/x11-profile-card"
unit_dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"

fail() { echo "x11-profile-card: $*" >&2; exit 1; }

[ -n "${DISPLAY:-}" ] || fail "run this from your X11 session (DISPLAY is not set)."
command -v gh >/dev/null || fail "the GitHub CLI (gh) is required: https://cli.github.com"
gh auth status >/dev/null 2>&1 || fail "sign in to GitHub first: gh auth login"
python3 -c 'import gi; gi.require_version("Gtk", "3.0"); gi.require_version("WebKit2", "4.1"); from gi.repository import Gtk, WebKit2' 2>/dev/null \
  || fail "PyGObject with GTK 3 and WebKitGTK 4.1 is required (Fedora: python3-gobject webkit2gtk4.1; Debian/Ubuntu: python3-gi gir1.2-webkit2-4.1)."

mkdir -p "$share" "$(dirname "$bin")" "$unit_dir"
rm -rf "$share/x11_profile_card"
cp -r "$here/x11_profile_card" "$share/"
find "$share" -name __pycache__ -prune -exec rm -rf {} +

cat > "$bin" <<LAUNCHER
#!/usr/bin/env python3
import sys

sys.path.insert(0, "$share")

from x11_profile_card.__main__ import main

main()
LAUNCHER
chmod +x "$bin"

sed "s|@DISPLAY@|$DISPLAY|" "$here/systemd/x11-profile-card.service" > "$unit_dir/x11-profile-card.service"
systemctl --user daemon-reload
systemctl --user enable x11-profile-card.service >/dev/null
systemctl --user restart x11-profile-card.service

echo "x11-profile-card is running and will start at login."
