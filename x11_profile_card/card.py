"""The card page: card.html filled with the profile and the graph days."""

import html
import json
import re
from datetime import date, timedelta
from pathlib import Path

from .profile import Profile

TEMPLATE = Path(__file__).with_name("card.html")
GRAPH_WEEKS = 13


def recent_weeks(today: date, weeks: int = GRAPH_WEEKS) -> list[str]:
    """Whole Sunday-to-Saturday weeks ending with the current one, up to today."""
    start = today - timedelta(days=(today.weekday() + 1) % 7 + (weeks - 1) * 7)

    return [(start + timedelta(days=i)).isoformat() for i in range((today - start).days + 1)]


def graph_days(
    github: dict[str, int] | None,
    claude: dict[str, int] | None,
    today: date | None = None,
    weeks: int = GRAPH_WEEKS,
) -> list[list]:
    """[[day, github, claude], ...] for the graphs; [] when neither source has data."""
    if not github and not claude:
        return []

    github, claude = github or {}, claude or {}

    return [[day, github.get(day, 0), claude.get(day, 0)] for day in recent_weeks(today or date.today(), weeks)]


def render(profile: Profile, days: list[list], width: int) -> str:
    photo = ""
    if profile.avatar_path:
        # The mtime makes WebKit load the new photo after a refresh.
        photo = f"{Path(profile.avatar_path).name}?v={int(Path(profile.avatar_path).stat().st_mtime)}"

    data = {"photo": photo, "days": days, "width": width}
    # "</" would end the <script> early; JSON allows the escaped form.
    script_data = json.dumps(data).replace("</", "<\\/")

    values = {"__NAME__": html.escape(profile.name), "__BIO__": html.escape(profile.bio), "__CARD__": script_data}

    # One pass, so a placeholder-looking name or bio is never filled in again.
    return re.sub("|".join(values), lambda m: values[m.group(0)], TEMPLATE.read_text())
