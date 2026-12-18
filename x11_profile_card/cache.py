"""Cache files under $XDG_CACHE_HOME/x11-profile-card, written atomically."""

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Callable

CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "x11-profile-card"


def replace_atomically(target: Path, write: Callable[[Path], None]) -> None:
    """Write through a temp file next to `target`, then rename it over `target`.

    A crash or an exception in `write` leaves the old file as it was.
    """
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.")
    os.close(fd)

    try:
        write(Path(tmp))
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def write_json(target: Path, data: Any) -> None:
    payload = json.dumps(data)
    replace_atomically(target, lambda tmp: tmp.write_text(payload))


def read_json(path: Path) -> Any | None:
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None
