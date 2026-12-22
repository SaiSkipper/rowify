"""Read dates written in many ways, in Arabic or English, into one sortable form.

Results are text: ``"1998-03-12"`` for a full date, ``"1998-03"`` for a month and
``"1998"`` for a year alone. Numeric dates are read day first (the usual order in Arabic
countries and most of the world) unless that can't be right, as in 03/25/1998. One such date
decides for the whole text: 04/05/1999 beside it is the 5th of April (see ``month_first``).
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date

from .text import clean, fold, loose

_MONTH_NAMES: dict[int, tuple[str, ...]] = {
    1: ("يناير", "كانون الثاني", "january", "jan"),
    2: ("فبراير", "شباط", "february", "feb"),
    3: ("مارس", "آذار", "march", "mar"),
    4: ("أبريل", "ابريل", "نيسان", "april", "apr"),
    5: ("مايو", "أيار", "may"),
    6: ("يونيو", "يونيه", "حزيران", "june", "jun"),
    7: ("يوليو", "يوليه", "تموز", "july", "jul"),
    8: ("أغسطس", "آب", "august", "aug"),
    9: ("سبتمبر", "أيلول", "september", "sept", "sep"),
    10: ("أكتوبر", "تشرين الأول", "october", "oct"),
    11: ("نوفمبر", "تشرين الثاني", "november", "nov"),
    12: ("ديسمبر", "كانون الأول", "december", "dec"),
}
_BY_NAME = {name: number for number, names in _MONTH_NAMES.items() for name in names}
_MONTH = "(" + "|".join(loose(n) for n in sorted(_BY_NAME, key=len, reverse=True)) + ")"

_ISO = re.compile(r"(?<!\d)(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)")
_DMY = re.compile(r"(?<!\d)(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})(?!\d)")
_D_MONTH_Y = re.compile(r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)?\s?(?:of\s)?(?:-\s?)?" + _MONTH + r"[\s,\-]{0,3}(\d{4})(?!\d)", re.I)
_MONTH_D_Y = re.compile(_MONTH + r"\s?(\d{1,2})(?:st|nd|rd|th)?,?\s?(\d{4})(?!\d)", re.I)
_MONTH_Y = re.compile(r"(?<![^\W\d_])" + _MONTH + r"[\s,\-]{0,3}(\d{4})(?!\d)", re.I)
_YEAR = re.compile(r"(?<!\d)(19\d{2}|20\d{2})(?!\d)")


_FOLDED = {fold(name): number for name, number in _BY_NAME.items()}


_MONTH_FIRST: ContextVar[bool] = ContextVar("month_first", default=False)


def month_first(text: str) -> bool:
    """True when the text writes 12/31/1998: some date can only be read that way, and none the other way."""
    dates = [(int(m[1]), int(m[2])) for m in _DMY.finditer(text)]
    return any(a <= 12 < b <= 31 for a, b in dates) and not any(b <= 12 < a <= 31 for a, b in dates)


@contextmanager
def reading_order(text: str) -> Iterator[None]:
    """Inside this block, ``parse_date`` reads 04/05/1999 in the order ``text`` uses."""
    token = _MONTH_FIRST.set(month_first(text))
    try:
        yield
    finally:
        _MONTH_FIRST.reset(token)


def _month(name: str) -> int | None:
    return _FOLDED.get(fold(" ".join(name.split())))


def _full(year: int, month: int, day: int, today: date) -> str | None:
    try:
        when = date(year, month, day)
    except ValueError:
        return None
    return when.isoformat() if date(1900, 1, 1) <= when <= today else None


def _year_of(text: str, today: date) -> int:
    year = int(text)
    if len(text) == 2:  # 98 -> 1998, 05 -> 2005
        year += 2000 if year <= today.year % 100 else 1900
    return year


def parse_date(text: str, today: date | None = None) -> str | None:
    """The first date found in ``text``, or None. Dates in the future or before 1900 are refused."""
    today = today or date.today()
    text = clean(text)

    if m := _ISO.search(text):
        return _full(int(m[1]), int(m[2]), int(m[3]), today)
    if m := _DMY.search(text):
        first, second, year = int(m[1]), int(m[2]), _year_of(m[3], today)
        day, month = (second, first) if first <= 12 < second or _MONTH_FIRST.get() and first <= 12 else (first, second)
        return _full(year, month, day, today)
    if m := _D_MONTH_Y.search(text):
        if (month := _month(m[2])) is not None:
            return _full(int(m[3]), month, int(m[1]), today)
    if m := _MONTH_D_Y.search(text):
        if (month := _month(m[1])) is not None:
            return _full(int(m[3]), month, int(m[2]), today)
    if m := _MONTH_Y.search(text):
        if (month := _month(m[1])) is not None:
            year = int(m[2])
            if 1900 <= year and (year, month) <= (today.year, today.month):
                return f"{year:04d}-{month:02d}"
            return None
    if m := _YEAR.search(text):
        year = int(m[1])
        return str(year) if 1900 <= year <= today.year else None
    return None


def age_on(birth: str, today: date | None = None) -> int | None:
    """Age in whole years on ``today`` for a date from ``parse_date`` (a year alone is approximate)."""
    today = today or date.today()
    parts = [int(p) for p in birth.split("-")]
    if not parts:
        return None
    year = parts[0]
    month = parts[1] if len(parts) > 1 else 1
    day = parts[2] if len(parts) > 2 else 1
    age = today.year - year - ((today.month, today.day) < (month, day) if len(parts) == 3 else 0)
    return age if 0 <= age <= 130 else None


def to_date(value: str) -> date | None:
    """A real ``date`` for a full ``YYYY-MM-DD`` value (used for Excel date cells)."""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return date.fromisoformat(value)
    return None
