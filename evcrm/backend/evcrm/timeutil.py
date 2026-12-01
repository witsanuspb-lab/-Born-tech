"""Date helpers: Asia/Bangkok 'today', anniversaries, Thai / Buddhist-era formatting."""
from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

from .settings import get_settings

THAI_MONTHS_SHORT = [
    "ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.",
    "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค.",
]


def local_today() -> dt.date:
    return dt.datetime.now(ZoneInfo(get_settings().timezone)).date()


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def add_years(d: dt.date, years: int) -> dt.date:
    """Same month/day `years` later; Feb 29 falls back to Feb 28."""
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        return d.replace(year=d.year + years, day=28)


def thai_date(d: dt.date, buddhist_era: bool = True) -> str:
    year = d.year + 543 if buddhist_era else d.year
    return f"{d.day} {THAI_MONTHS_SHORT[d.month - 1]} {year}"


def parse_loose_date(value: str | None) -> dt.date | None:
    """Parse dates typed by humans: 2024-03-15, 15/03/2567, 15-3-24, 15.03.2024.

    Years > 2400 are treated as Buddhist era. Two-digit years: >= 60 -> BE 25xx,
    else CE 20xx (so '67' -> 2567 BE -> 2024 CE, '24' -> 2024).
    Returns None instead of raising: legacy data must never block an import.
    """
    if not value:
        return None
    s = str(value).strip()
    for sep in ("/", "-", "."):
        s = s.replace(sep, "/")
    parts = [p for p in s.split("/") if p]
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        return None
    try:
        a, b, c = (int(p) for p in parts)
        if len(parts[0]) == 4:  # yyyy/mm/dd
            year, month, day = a, b, c
        else:  # dd/mm/yyyy (Thai convention)
            day, month, year = a, b, c
        if year < 100:
            year = year + 2500 if year >= 60 else year + 2000
        if year > 2400:
            year -= 543
        return dt.date(year, month, day)
    except ValueError:
        return None
