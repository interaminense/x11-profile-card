import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from x11_profile_card.claude_activity import ClaudeActivity, local_day, tool_row


def assistant(uuid, timestamp, tools=1, text=False):
    content = [{"type": "tool_use", "name": "Bash", "input": {}}] * tools
    if text:
        content = [{"type": "text", "text": "hi"}] + content
    return json.dumps({"type": "assistant", "uuid": uuid, "timestamp": timestamp, "message": {"content": content}})


def stamp(day: str, hour: int = 12) -> str:
    # Midday local time, written as UTC like Claude Code does.
    local = datetime.fromisoformat(f"{day}T{hour:02d}:00:00").astimezone()
    return local.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class ToolRowTest(unittest.TestCase):
    def test_counts_tool_use_blocks_of_assistant_rows(self):
        self.assertEqual(tool_row(assistant("u1", stamp("2026-12-17"), tools=3, text=True)), ("u1", "2026-12-17", 3))

    def test_ignores_other_rows_and_bad_json(self):
        self.assertIsNone(tool_row(json.dumps({"type": "user", "uuid": "u", "timestamp": stamp("2026-12-17")})))
        self.assertIsNone(tool_row(assistant("u1", stamp("2026-12-17"), tools=0, text=True)))
        self.assertIsNone(tool_row('{"type": "assistant", "tool_use"'))

    def test_local_day_uses_the_local_time_zone(self):
        late = datetime(2026, 12, 17, 23, 30).astimezone()

        self.assertEqual(local_day(late.astimezone(timezone.utc).isoformat()), "2026-12-17")


class ClaudeActivityTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.claude = root / "claude"
        self.cache = root / "cache"
        (self.claude / "projects" / "p").mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def write_stats(self, last, days):
        (self.claude / "stats-cache.json").write_text(
            json.dumps(
                {
                    "lastComputedDate": last,
                    "dailyActivity": [{"date": d, "toolCallCount": n, "messageCount": 1} for d, n in days.items()],
                }
            )
        )

    def write_transcript(self, name, *rows):
        path = self.claude / "projects" / "p" / name
        path.write_text("\n".join(rows) + "\n")
        return path

    def activity(self):
        return ClaudeActivity(claude_dir=self.claude, cache_dir=self.cache).counts()

    def test_stats_cache_up_to_its_date_then_transcripts(self):
        self.write_stats("2026-12-15", {"2026-12-14": 100, "2026-12-15": 200})
        self.write_transcript(
            "a.jsonl",
            assistant("old", stamp("2026-12-15"), tools=9),  # covered by the stats cache
            assistant("n1", stamp("2026-12-16"), tools=2),
            assistant("n2", stamp("2026-12-17"), tools=3),
        )

        self.assertEqual(self.activity(), {"2026-12-14": 100, "2026-12-15": 200, "2026-12-16": 2, "2026-12-17": 3})

    def test_same_row_in_two_transcripts_counts_once(self):
        self.write_stats("", {})
        row = assistant("dup", stamp("2026-12-17"), tools=4)
        self.write_transcript("a.jsonl", row)
        self.write_transcript("b.jsonl", row)

        self.assertEqual(self.activity(), {"2026-12-17": 4})

    def test_no_claude_dir_gives_empty_counts(self):
        self.assertEqual(ClaudeActivity(claude_dir=self.claude / "nope", cache_dir=self.cache).counts(), {})

    def test_rescan_reads_only_changed_files_and_sees_new_rows(self):
        self.write_stats("", {})
        a = self.write_transcript("a.jsonl", assistant("a1", stamp("2026-12-16"), tools=1))
        self.write_transcript("b.jsonl", assistant("b1", stamp("2026-12-16"), tools=1))
        self.assertEqual(self.activity(), {"2026-12-16": 2})

        with a.open("a") as f:
            f.write(assistant("a2", stamp("2026-12-17"), tools=5) + "\n")
        os.utime(a, (a.stat().st_atime, a.stat().st_mtime + 5))

        reader = ClaudeActivity(claude_dir=self.claude, cache_dir=self.cache)
        self.assertEqual(reader.counts(), {"2026-12-16": 2, "2026-12-17": 5})
        self.assertEqual(reader.files_read, 1)

    def test_deleted_transcript_drops_its_rows(self):
        self.write_stats("", {})
        self.write_transcript("a.jsonl", assistant("a1", stamp("2026-12-16")))
        b = self.write_transcript("b.jsonl", assistant("b1", stamp("2026-12-17")))
        self.assertEqual(self.activity(), {"2026-12-16": 1, "2026-12-17": 1})

        b.unlink()

        self.assertEqual(self.activity(), {"2026-12-16": 1})

    def test_corrupt_index_is_rebuilt(self):
        self.write_stats("", {})
        self.write_transcript("a.jsonl", assistant("a1", stamp("2026-12-16")))
        self.cache.mkdir(parents=True, exist_ok=True)
        (self.cache / "claude-index.json").write_text("{")

        self.assertEqual(self.activity(), {"2026-12-16": 1})


if __name__ == "__main__":
    unittest.main()
