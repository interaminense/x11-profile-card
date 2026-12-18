import tempfile
import unittest
from pathlib import Path

from x11_profile_card.cache import read_json, replace_atomically, write_json


class CacheTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_write_then_read_json(self):
        write_json(self.dir / "a.json", {"x": 1})

        self.assertEqual(read_json(self.dir / "a.json"), {"x": 1})

    def test_missing_or_corrupt_json_reads_as_none(self):
        (self.dir / "bad.json").write_text("{")

        self.assertIsNone(read_json(self.dir / "missing.json"))
        self.assertIsNone(read_json(self.dir / "bad.json"))

    def test_failed_write_keeps_the_old_file_and_leaves_no_temp(self):
        target = self.dir / "a.txt"
        target.write_text("old")

        def broken(tmp: Path):
            tmp.write_text("half")
            raise RuntimeError("boom")

        with self.assertRaises(RuntimeError):
            replace_atomically(target, broken)

        self.assertEqual(target.read_text(), "old")
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["a.txt"])

    def test_creates_missing_parent_directories(self):
        write_json(self.dir / "deep" / "er" / "a.json", [1])

        self.assertEqual(read_json(self.dir / "deep" / "er" / "a.json"), [1])


if __name__ == "__main__":
    unittest.main()
