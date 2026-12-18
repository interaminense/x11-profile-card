"""The GitHub profile of the account `gh` is signed in with, and its photo."""

import json
import subprocess
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .cache import CACHE_DIR, read_json, replace_atomically, write_json

PROFILE_FILE = "profile.json"
AVATAR_FILE = "avatar"
TIMEOUT_SECONDS = 30


@dataclass(frozen=True)
class Profile:
    name: str
    bio: str
    url: str
    avatar_path: str | None


def gh_api_user() -> str:
    return subprocess.run(
        ["gh", "api", "user"], capture_output=True, check=True, text=True, timeout=TIMEOUT_SECONDS
    ).stdout


def download(url: str, dest: Path) -> None:
    with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:
        Path(dest).write_bytes(response.read())


def load_cached(cache_dir: Path = CACHE_DIR) -> Profile | None:
    data = read_json(Path(cache_dir) / PROFILE_FILE)

    try:
        avatar = Path(cache_dir) / AVATAR_FILE

        return Profile(
            name=str(data["name"]),
            bio=str(data["bio"]),
            url=str(data["url"]),
            avatar_path=str(avatar) if avatar.is_file() else None,
        )
    except (KeyError, TypeError):
        return None


def refresh(
    cache_dir: Path = CACHE_DIR,
    run_gh: Callable[[], str] = gh_api_user,
    download: Callable[[str, Path], None] = download,
) -> Profile | None:
    """Read the profile from GitHub into the cache; on failure, keep the cache."""
    cache_dir = Path(cache_dir)

    try:
        user = json.loads(run_gh())
        name = user.get("name") or user["login"]
        bio = user.get("bio") or ""
        url = user["html_url"]
        avatar_url = user["avatar_url"]
    except Exception:
        return load_cached(cache_dir)

    try:
        replace_atomically(cache_dir / AVATAR_FILE, lambda tmp: download(avatar_url, tmp))
    except Exception:
        pass  # keep the previous photo, if any

    write_json(cache_dir / PROFILE_FILE, {"name": name, "bio": bio, "url": url})

    return load_cached(cache_dir)
