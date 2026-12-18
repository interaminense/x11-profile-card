import json
import unittest
from datetime import date

from x11_profile_card.card import graph_days, recent_weeks, render
from x11_profile_card.profile import Profile


class RecentWeeksTest(unittest.TestCase):
    def test_thirteen_sunday_to_saturday_weeks_ending_today(self):
        days = recent_weeks(date(2026, 12, 17), weeks=13)  # a Thursday

        self.assertEqual(days[0], "2026-09-20")  # a Sunday
        self.assertEqual(days[-1], "2026-12-17")
        self.assertEqual(len(days), 12 * 7 + 5)


class GraphDaysTest(unittest.TestCase):
    def test_missing_days_are_zero(self):
        rows = graph_days({"2026-12-17": 14}, {"2026-12-16": 964}, today=date(2026, 12, 17), weeks=1)

        self.assertEqual(rows[-2:], [["2026-12-16", 0, 964], ["2026-12-17", 14, 0]])

    def test_no_data_at_all_hides_the_graphs(self):
        self.assertEqual(graph_days(None, None, today=date(2026, 12, 17)), [])


class RenderTest(unittest.TestCase):
    def test_escapes_profile_text_and_script_breakouts(self):
        profile = Profile(name="<b>Me</b>", bio="</script><script>alert(1)</script>", url="https://x", avatar_path=None)
        page = render(profile, [["2026-12-17", 1, 2]], width=480)

        self.assertNotIn("<b>Me</b>", page)
        self.assertNotIn("</script><script>alert(1)", page)
        self.assertIn("&lt;b&gt;Me&lt;/b&gt;", page)

    def test_embeds_the_days_as_json(self):
        page = render(Profile("Me", "", "https://x", None), [["2026-12-17", 1, 2]], width=480)
        start = page.index("const CARD = ") + len("const CARD = ")
        data = json.loads(page[start : page.index("\n", start)])

        self.assertEqual(data["days"], [["2026-12-17", 1, 2]])
        self.assertEqual(data["width"], 480)


if __name__ == "__main__":
    unittest.main()
