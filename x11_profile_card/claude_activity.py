"""Claude Code activity per day: how many tools Claude called.

Two local sources, both written by Claude Code under ~/.claude:
- stats-cache.json keeps the whole history, but only up to `lastComputedDate`;
- the session transcripts (projects/**/*.jsonl) cover the days after it, but
  Claude Code deletes old ones.
So a day up to `lastComputedDate` comes from the stats cache and a later day
from the transcripts. Transcripts are read incrementally: an index in the
cache remembers each file's size and mtime and the tool rows it held, so only
new or changed files are read again.
"""

import json
import os
from datetime import datetime
from pathlib import Path

from .cache import CACHE_DIR, read_json, write_json

INDEX_FILE = "claude-index.json"
INDEX_VERSION = 1


def claude_dir() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def local_day(timestamp: str) -> str:
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone().date().isoformat()


def tool_row(line: str) -> tuple[str, str, int] | None:
    """(uuid, local day, tool calls) for an assistant row that called tools."""
    if '"tool_use"' not in line or '"assistant"' not in line:
        return None

    try:
        row = json.loads(line)
        content = row["message"]["content"]

        if row.get("type") != "assistant" or not isinstance(content, list):
            return None

        tools = sum(1 for block in content if isinstance(block, dict) and block.get("type") == "tool_use")

        return (str(row["uuid"]), local_day(row["timestamp"]), tools) if tools else None
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def read_stats_cache(directory: Path) -> tuple[str, dict[str, int]]:
    data = read_json(directory / "stats-cache.json") or {}

    try:
        days = {str(d["date"]): int(d["toolCallCount"]) for d in data.get("dailyActivity", [])}
        return str(data.get("lastComputedDate") or ""), days
    except (AttributeError, KeyError, TypeError, ValueError):
        return "", {}


class ClaudeActivity:
    def __init__(self, claude_dir: Path | None = None, cache_dir: Path = CACHE_DIR):
        self.claude_dir = Path(claude_dir) if claude_dir else globals()["claude_dir"]()
        self.index_path = Path(cache_dir) / INDEX_FILE
        self.files_read = 0

    def _load_index(self) -> dict:
        index = read_json(self.index_path)

        if not isinstance(index, dict) or index.get("version") != INDEX_VERSION or not isinstance(index.get("files"), dict):
            return {"version": INDEX_VERSION, "files": {}}

        return index

    def _scan(self) -> dict[str, list]:
        """Tool rows of every transcript, reading only new or changed files."""
        old = self._load_index()["files"]
        files: dict[str, dict] = {}
        self.files_read = 0

        for path in sorted((self.claude_dir / "projects").glob("**/*.jsonl")):
            try:
                stat = path.stat()
            except OSError:
                continue

            key = str(path)
            seen = old.get(key)

            if isinstance(seen, dict) and seen.get("size") == stat.st_size and seen.get("mtime") == stat.st_mtime_ns:
                files[key] = seen
                continue

            rows = []
            try:
                with path.open(encoding="utf-8", errors="replace") as f:
                    for line in f:
                        row = tool_row(line)
                        if row:
                            rows.append(list(row))
                    # Read once and summarized: don't keep gigabytes of
                    # transcripts in the page cache on our account.
                    if hasattr(os, "posix_fadvise"):
                        os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
            except OSError:
                continue

            self.files_read += 1
            files[key] = {"size": stat.st_size, "mtime": stat.st_mtime_ns, "rows": rows}

        write_json(self.index_path, {"version": INDEX_VERSION, "files": files})

        return files

    def counts(self) -> dict[str, int]:
        """Tool calls per local day."""
        if not self.claude_dir.is_dir():
            return {}

        last, counts = read_stats_cache(self.claude_dir)

        # A resumed or forked session repeats rows in another file: count each uuid once.
        rows: dict[str, tuple[str, int]] = {}
        for entry in self._scan().values():
            for uuid, day, tools in entry.get("rows", []):
                rows[uuid] = (day, tools)

        for day, tools in rows.values():
            if not last or day > last:
                counts[day] = counts.get(day, 0) + tools

        return counts
