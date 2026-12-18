# x11-profile-card

A desktop card for X11 with your GitHub profile and two activity graphs:
your GitHub contributions and your [Claude Code](https://claude.com/claude-code)
tool calls, side by side, for the last 13 weeks. The card tilts in 3D toward
the pointer.

![The card on a desktop, tilted toward the pointer](docs/screenshot.png)

- **Profile:** photo, name and bio of the account the GitHub CLI is signed in with.
- **GitHub graph:** your contribution calendar (`gh api graphql`), private
  contributions included when GitHub counts them for you.
- **Claude graph:** tool calls per day, read locally from `~/.claude`
  (`stats-cache.json` for older days, session transcripts for recent ones).
  Nothing leaves your machine.
- The window sits behind every other window, on every desktop, takes no focus
  and stays out of taskbars and window switchers. Click the card to open your
  GitHub profile.

## Supported systems

Linux with an **X11** session (for example Openbox, i3, Xfce, or GNOME/KDE on
"Xorg"). Check yours:

```sh
echo $XDG_SESSION_TYPE   # x11 is supported; wayland is not
```

Wayland does not let a window keep itself behind the others, so the card does
not work there. macOS and Windows are not supported.

## Requirements

- An X11 session (see above).
- A compositing manager (for example [picom](https://github.com/yshui/picom)),
  for the transparent corners and the shadow. Without one the card still works,
  on a solid rectangle.
- Python 3.10+ with PyGObject, GTK 3 and WebKitGTK 4.1:
  - Fedora: `sudo dnf install python3-gobject gtk3 webkit2gtk4.1`
  - Debian/Ubuntu: `sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1`
  - Arch: `sudo pacman -S python-gobject gtk3 webkit2gtk-4.1`
  - openSUSE: `sudo zypper install python3-gobject typelib-1_0-Gtk-3_0 typelib-1_0-WebKit2-4_1`
- A GitHub account and the [GitHub CLI](https://cli.github.com) (`gh`), signed
  in. See [GitHub account](#github-account) below.
- Optional: Claude Code, for the Claude graph (it shows zeros without it).
- Optional: the [Schibsted Grotesk](https://fonts.google.com/specimen/Schibsted+Grotesk)
  font; otherwise Inter or your system font is used.

## GitHub account

The card reads your own profile and contribution calendar through the GitHub
CLI, so you need a GitHub account and `gh` signed in to it.

1. Install `gh`:
   - Fedora: `sudo dnf install gh`
   - Arch: `sudo pacman -S github-cli`
   - Debian/Ubuntu and others: follow
     [the official instructions](https://github.com/cli/cli#installation)
     (distribution packages can be old).
2. Sign in and follow the prompts (browser login is the easiest):

   ```sh
   gh auth login
   ```

3. Check it:

   ```sh
   gh auth status
   gh api user --jq .login   # prints your username
   ```

The default scopes `gh auth login` asks for are enough; the card only reads
your profile and contributions and never writes to GitHub. Private
contributions appear in the graph only if they count on your GitHub profile
(Settings → Public profile → "Include private contributions on my profile").

## Install

From your X11 session:

```sh
git clone https://github.com/interaminense/x11-profile-card.git
cd x11-profile-card
./install.sh
```

`install.sh` copies the app to `~/.local/share/x11-profile-card`, adds the
`~/.local/bin/x11-profile-card` launcher and a systemd user service that starts
the card at login. Run it again to update. `./uninstall.sh` removes everything,
the cache included.

Useful commands:

```sh
systemctl --user restart x11-profile-card   # reload after changing something
journalctl --user -u x11-profile-card       # logs
```

## How it refreshes

| What | Source | Every |
|---|---|---|
| Profile and photo | `gh api user` | 6 hours |
| GitHub graph | `gh api graphql` | 10 minutes |
| Claude graph | `~/.claude` (only new or changed transcripts are read) | 10 minutes |

Everything is cached in `~/.cache/x11-profile-card`, so the card shows the last
good data when GitHub is unreachable.

## Notes

- **Openbox:** a per-application `<layer>` rule in `rc.xml` resets a window's
  layer when it maps. The card asks to stay below again half a second after it
  appears, so it ends up behind other windows anyway.
- **Claude counts:** Claude Code keeps the full daily history in
  `stats-cache.json` only up to the day it last computed it, and deletes old
  transcripts. Days in between can be incomplete.

## Troubleshooting

**The card does not appear.** Look at the service and its logs:

```sh
systemctl --user status x11-profile-card
journalctl --user -u x11-profile-card -n 50
```

Common causes: a Wayland session (`echo $XDG_SESSION_TYPE`), `gh` signed out
(`gh auth status`), or no profile cached yet while GitHub is unreachable (the
card appears after the first successful read). If you changed displays or
started X on another display, run `./install.sh` again so the service gets the
current `DISPLAY`.

**A black or white rectangle around the card.** No compositing manager is
running. Start one, for example `picom &`, then
`systemctl --user restart x11-profile-card`.

**The card covers other windows.** Your window manager ignored the request to
keep it below. Restarting the service usually fixes it; if not, open an issue
with the name of your window manager.

**The Claude graph is all zeros.** Claude Code is not installed, or keeps its
data somewhere other than `~/.claude`. Set the same `CLAUDE_CONFIG_DIR` you use
for Claude Code in the service:

```sh
systemctl --user edit x11-profile-card
# [Service]
# Environment=CLAUDE_CONFIG_DIR=/path/to/claude
```

**The GitHub graph is empty but the profile shows.** Run
`gh api graphql -f query='{viewer{login}}'`; if it fails, sign in again with
`gh auth login`.

## Development

```sh
python3 -m unittest discover -s tests -t .
```

The window is `x11_profile_card/__main__.py`; the card itself is
`x11_profile_card/card.html` (HTML, CSS and a little JavaScript, rendered by
WebKitGTK).

## License

[MIT](LICENSE)
