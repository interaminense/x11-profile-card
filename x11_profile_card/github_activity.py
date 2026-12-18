"""GitHub contributions per day (the profile's contribution calendar), via `gh`."""

import json
import subprocess
from pathlib import Path
from typing import Callable

from .cache import CACHE_DIR, read_json, write_json

GITHUB_FILE = "github.json"
TIMEOUT_SECONDS = 30
QUERY = (
    "query { viewer { contributionsCollection { contributionCalendar "
    "{ weeks { contributionDays { date contributionCount } } } } } }"
)


def gh_graphql() -> str:
    return subprocess.run(
        ["gh", "api", "graphql", "-f", f"query={QUERY}"],
        capture_output=True,
        check=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
    ).stdout


def load_cached(cache_dir: Path = CACHE_DIR) -> dict[str, int] | None:
    data = read_json(Path(cache_dir) / GITHUB_FILE)

    try:
        return {str(day): int(count) for day, count in data.items()}
    except (AttributeError, TypeError, ValueError):
        return None


def refresh(cache_dir: Path = CACHE_DIR, run_gh: Callable[[], str] = gh_graphql) -> dict[str, int] | None:
    """Read the last year of contributions into the cache; on failure, keep the cache."""
    try:
        weeks = json.loads(run_gh())["data"]["viewer"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        counts = {str(d["date"]): int(d["contributionCount"]) for w in weeks for d in w["contributionDays"]}
    except Exception:
        return load_cached(cache_dir)

    write_json(Path(cache_dir) / GITHUB_FILE, counts)

    return load_cached(cache_dir)
