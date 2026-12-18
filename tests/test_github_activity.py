import json
import tempfile
import unittest
from pathlib import Path

from x11_profile_card.github_activity import load_cached, refresh

CALENDAR = json.dumps(
    {
        "data": {
            "viewer": {
                "contributionsCollection": {
                    "contributionCalendar": {
                        "weeks": [
                            {"contributionDays": [{"date": "2026-12-13", "contributionCount": 0}]},
                            {
                                "contributionDays": [
                                    {"date": "2026-12-16", "contributionCount": 8},
                                    {"date": "2026-12-17", "contributionCount": 14},
                                ]
                            },
                        ]
                    }
                }
            }
        }
    }
)


def failing():
    raise RuntimeError("gh is not signed in")


class GithubActivityTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_counts_per_day_and_caches_them(self):
        counts = refresh(self.dir, run_gh=lambda: CALENDAR)

        self.assertEqual(counts, {"2026-12-13": 0, "2026-12-16": 8, "2026-12-17": 14})
        self.assertEqual(load_cached(self.dir), counts)

    def test_failure_returns_cache(self):
        first = refresh(self.dir, run_gh=lambda: CALENDAR)

        self.assertEqual(refresh(self.dir, run_gh=failing), first)

    def test_failure_without_cache_returns_none(self):
        self.assertIsNone(refresh(self.dir, run_gh=failing))

    def test_unexpected_shape_returns_cache(self):
        first = refresh(self.dir, run_gh=lambda: CALENDAR)

        self.assertEqual(refresh(self.dir, run_gh=lambda: '{"data": null}'), first)


if __name__ == "__main__":
    unittest.main()
