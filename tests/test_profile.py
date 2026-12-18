import json
import tempfile
import unittest
from pathlib import Path

from x11_profile_card.profile import load_cached, refresh

GH = json.dumps(
    {
        "login": "octocat",
        "name": "The Octocat",
        "bio": "Mascot at GitHub",
        "avatar_url": "https://avatars.example/u.png",
        "html_url": "https://github.com/octocat",
    }
)

PNG_1 = b"\x89PNG first"
PNG_2 = b"\x89PNG second"


def gh_with(**changes):
    data = json.loads(GH)
    data.update(changes)
    return lambda: json.dumps(data)


def writer(content):
    def download(url, dest):
        Path(dest).write_bytes(content)

    return download


def failing(*_args):
    raise RuntimeError("offline")


class ProfileTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_refresh_writes_cache_and_returns_profile(self):
        p = refresh(self.dir, run_gh=lambda: GH, download=writer(PNG_1))

        self.assertEqual(p.name, "The Octocat")
        self.assertEqual(p.bio, "Mascot at GitHub")
        self.assertEqual(p.url, "https://github.com/octocat")
        self.assertTrue(Path(p.avatar_path).exists())
        self.assertEqual(load_cached(self.dir), p)

    def test_name_falls_back_to_login(self):
        self.assertEqual(refresh(self.dir, run_gh=gh_with(name=None), download=writer(PNG_1)).name, "octocat")

    def test_null_bio_becomes_empty(self):
        self.assertEqual(refresh(self.dir, run_gh=gh_with(bio=None), download=writer(PNG_1)).bio, "")

    def test_gh_failure_returns_cache(self):
        first = refresh(self.dir, run_gh=lambda: GH, download=writer(PNG_1))

        self.assertEqual(refresh(self.dir, run_gh=failing, download=writer(PNG_2)), first)

    def test_gh_failure_without_cache_returns_none(self):
        self.assertIsNone(refresh(self.dir, run_gh=failing, download=writer(PNG_1)))

    def test_avatar_failure_keeps_old_avatar(self):
        first = refresh(self.dir, run_gh=lambda: GH, download=writer(PNG_1))
        second = refresh(self.dir, run_gh=lambda: GH, download=failing)

        self.assertEqual(second.avatar_path, first.avatar_path)
        self.assertEqual(Path(second.avatar_path).read_bytes(), PNG_1)

    def test_avatar_failure_without_old_avatar(self):
        self.assertIsNone(refresh(self.dir, run_gh=lambda: GH, download=failing).avatar_path)

    def test_corrupt_cache_is_ignored(self):
        (self.dir / "profile.json").write_text("{")

        self.assertIsNone(load_cached(self.dir))


if __name__ == "__main__":
    unittest.main()
