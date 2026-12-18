"""x11-profile-card: a desktop card with your GitHub profile and activity graphs.

The window sits behind every other window, on every desktop, never takes focus
and stays out of taskbars and window switchers. The card itself is card.html in
a WebKitGTK view, so it can tilt in 3D toward the pointer.
"""

import subprocess
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("WebKit2", "4.1")

from gi.repository import Gdk, GLib, Gtk, WebKit2  # noqa: E402

from . import github_activity, profile  # noqa: E402
from .cache import CACHE_DIR  # noqa: E402
from .card import graph_days, render  # noqa: E402
from .claude_activity import ClaudeActivity  # noqa: E402

CARD_WIDTH = 480
PROFILE_REFRESH_SECONDS = 6 * 60 * 60
GRAPHS_REFRESH_SECONDS = 10 * 60
# Some window managers (Openbox with a per-application layer rule, for one)
# reset the stacking layer when a window maps; ask again a moment later.
PIN_DELAY_MS = 500


class CardWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="x11-profile-card")
        self.set_wmclass("x11-profile-card", "x11-profile-card")
        self.set_name("x11-profile-card")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_keep_below(True)
        self.stick()
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(False)
        self.set_focus_on_map(False)
        # A desktop window stays below everything, out of window switchers, and
        # is not hidden by "show desktop".
        self.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
        self.set_app_paintable(True)

        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)

        css = Gtk.CssProvider()
        css.load_from_data(b"window#x11-profile-card { background-color: transparent; }")
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self._profile: profile.Profile | None = None
        self._github: dict[str, int] | None = None
        self._claude: dict[str, int] | None = None
        self._page = ""
        self._size = (0, 0)

        # One static page: no need for browser-sized caches.
        WebKit2.WebContext.get_default().set_cache_model(WebKit2.CacheModel.DOCUMENT_VIEWER)

        manager = WebKit2.UserContentManager()
        manager.register_script_message_handler("card")
        manager.connect("script-message-received::card", self._on_message)

        self._view = WebKit2.WebView.new_with_user_content_manager(manager)
        self._view.set_background_color(Gdk.RGBA(0, 0, 0, 0))
        self._view.get_settings().set_allow_file_access_from_file_urls(True)
        self._view.connect("context-menu", lambda *_: True)
        # If the pointer leaves without WebKit seeing it (show desktop, a window
        # mapped on top), flatten the card anyway.
        self._view.connect("leave-notify-event", self._on_leave)
        # Room for the card and the 48px stage padding before the page reports its size.
        self._view.set_size_request(CARD_WIDTH + 96, 1)
        self.add(self._view)

        self.connect("map-event", lambda *_: GLib.timeout_add(PIN_DELAY_MS, self._pin_behind))
        self.get_screen().connect("monitors-changed", lambda *_: self._center())

    # ---- data ----

    def set_profile(self, value):
        if value is not None:
            self._profile = value
            self._render()

    def set_github(self, value):
        if value is not None:
            self._github = value
            self._render()

    def set_claude(self, value):
        if value is not None:
            self._claude = value
            self._render()

    def _render(self):
        if self._profile is None:
            return

        page = render(self._profile, graph_days(self._github, self._claude), CARD_WIDTH)
        if page != self._page:
            self._page = page
            self._view.load_html(page, CACHE_DIR.as_uri() + "/")

    # ---- window ----

    def _on_message(self, _manager, result):
        message = result.get_js_value().to_string()

        if message == "open" and self._profile:
            subprocess.Popen(["xdg-open", self._profile.url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif message.startswith("size:"):
            width, height = (int(float(n)) for n in message[5:].split("x"))
            if width > 0 and height > 0 and (width, height) != self._size:
                self._size = (width, height)
                self._view.set_size_request(width, height)
                self.resize(width, height)
                self.show_all()
                self._center()

    def _on_leave(self, *_args):
        self._view.evaluate_javascript("window.resetTilt && window.resetTilt()", -1, None, None, None, None, None)

        return False

    def _pin_behind(self):
        self.set_keep_below(True)
        self.stick()

        return False

    def _center(self):
        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        if monitor is None or self._size == (0, 0):
            return

        area = monitor.get_geometry()
        width, height = self._size
        self.move(area.x + (area.width - width) // 2, area.y + (area.height - height) // 2)


def in_background(work, apply):
    """Run `work` on a thread and hand its result to `apply` on the GTK loop."""

    def run():
        result = work()
        GLib.idle_add(lambda: apply(result) and False)

    threading.Thread(target=run, daemon=True).start()

    return True  # keep a GLib timeout repeating


def main():
    window = CardWindow()
    claude = ClaudeActivity()

    window.set_github(github_activity.load_cached())
    window.set_profile(profile.load_cached())

    refresh_profile = lambda: in_background(profile.refresh, window.set_profile)  # noqa: E731
    refresh_graphs = lambda: (  # noqa: E731
        in_background(github_activity.refresh, window.set_github),
        in_background(claude.counts, window.set_claude),
    ) and True

    refresh_profile()
    refresh_graphs()
    GLib.timeout_add_seconds(PROFILE_REFRESH_SECONDS, refresh_profile)
    GLib.timeout_add_seconds(GRAPHS_REFRESH_SECONDS, refresh_graphs)

    Gtk.main()


if __name__ == "__main__":
    main()
