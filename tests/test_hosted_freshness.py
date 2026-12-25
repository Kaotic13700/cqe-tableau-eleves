"""L'âge du dernier relevé reste juste quand Paris et l'UTC n'ont pas la même date."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from verify_hosted_freshness import observed_age_minutes  # noqa: E402


def age(text: str, *now: int) -> float | None:
    return observed_age_minutes(text, datetime(*now, tzinfo=timezone.utc))


def test_same_day() -> None:
    assert age("dernier relevé 25/12/2026 06:45 Paris (05:45 UTC)", 2026, 12, 25, 5, 50) == 5


def test_after_midnight_in_paris_winter() -> None:
    assert age("dernier relevé 21/12/2026 00:15 Paris (23:15 UTC)", 2026, 12, 20, 23, 26) == 11
    assert age("dernier relevé 25/12/2026 00:45 Paris (23:45 UTC)", 2026, 12, 25, 0, 6) == 21
    assert age("dernier relevé 01/01/2027 00:30 Paris (23:30 UTC)", 2026, 12, 31, 23, 40) == 10


def test_after_midnight_in_paris_summer() -> None:
    assert age("dernier relevé 02/07/2026 00:15 Paris (22:15 UTC)", 2026, 7, 1, 22, 20) == 5
    assert age("dernier relevé 02/07/2026 01:45 Paris (23:45 UTC)", 2026, 7, 2, 0, 0) == 15


def test_stale_row_is_still_reported() -> None:
    assert age("dernier relevé 20/12/2026 00:15 Paris (23:15 UTC)", 2026, 12, 20, 23, 26) == 1451
    assert age("dernier relevé 24/12/2026 12:00 Paris (11:00 UTC)", 2026, 12, 25, 11, 0) == 1440


def test_no_stamp() -> None:
    assert age("Chargement", 2026, 12, 25, 5, 50) is None
