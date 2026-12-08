"""Text helpers: tidy raw input, fold Arabic spelling variants, and keep input sizes bounded."""

from __future__ import annotations

import re
from functools import lru_cache

MAX_CHARS = 2_000_000  # longer input is cut: keeps parsing fast and memory bounded
MAX_LINE = 4_000

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_HARAKAT = re.compile(r"[\u064b-\u065f\u0670\u0640]")  # Arabic diacritics and tatweel
_INVISIBLE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")  # zero-width and direction marks
_SPACES = re.compile(r"[ \u00a0\u2000-\u200a\u3000]+")  # spaces, but not tabs
_ARABIC = re.compile(r"[\u0600-\u06ff]")
_LATIN = re.compile("[A-Za-z]")


def clean(text: str) -> str:
    """Normalise line breaks, digits and spacing so the patterns see one consistent form.

    Arabic-Indic digits become 0-9, diacritics and invisible direction marks go, and runs of
    spaces become one space (tabs stay: they separate cells pasted from Excel). Letters
    themselves are kept, so names come out as written.
    """
    text = text[:MAX_CHARS].replace("\r\n", "\n").replace("\r", "\n")
    text = _INVISIBLE.sub("", text)
    text = _HARAKAT.sub("", text)
    text = text.translate(_DIGITS).replace("٫", ".")
    return "\n".join(_SPACES.sub(" ", line).strip()[:MAX_LINE] for line in text.split("\n"))


_ALEFS = re.compile("[أإآٱ]")


@lru_cache(maxsize=16384)  # the same words come up again and again
def fold(text: str) -> str:
    """A comparison key: lower case, one alef, ه for ة, ي for ى. Never shown to the user."""
    text = _ALEFS.sub("ا", text.lower().strip())
    return text.replace("ة", "ه").replace("ى", "ي")


def loose(word: str) -> str:
    """A regex for ``word`` that accepts the common Arabic spelling variants (أ/ا, ة/ه, ى/ي)."""
    out = []
    for ch in word:
        if ch in "أإآاٱ":
            out.append("[أإآاٱ]")
        elif ch in "ةه":
            out.append("[ةه]")
        elif ch in "يى":
            out.append("[يى]")
        else:
            out.append(re.escape(ch))
    return "".join(out)


def any_of(words: list[str] | tuple[str, ...]) -> str:
    """One alternation of ``loose`` words, longest first so 'متزوجة' wins over 'متزوج'."""
    return "(?:" + "|".join(loose(w) for w in sorted(set(words), key=len, reverse=True)) + ")"


def is_arabic(text: str) -> bool:
    """True when the text has more Arabic letters than Latin ones."""
    return len(_ARABIC.findall(text)) > len(_LATIN.findall(text))


def has_latin(text: str) -> bool:
    return bool(_LATIN.search(text))
