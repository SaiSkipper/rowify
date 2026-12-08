"""The result of reading some text: people (rows), the columns they fill, and warnings."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from . import fields
from .dates import age_on


@dataclass
class Person:
    values: dict[str, object] = field(default_factory=dict)  # field key (or a custom label) -> value
    feminine: bool = False  # show feminine Arabic forms, e.g. "متزوجة"
    issues: dict[str, str] = field(default_factory=dict)  # field key -> what looks wrong
    source: str = ""  # the text this person was read from

    def has(self, key: str) -> bool:
        return self.values.get(key) not in (None, "", [])


@dataclass(frozen=True)
class Column:
    key: str
    custom: bool  # a label Rowify doesn't know, kept as written

    def title(self, lang: str) -> str:
        return fields.title(self.key, lang)


@dataclass
class Table:
    people: list[Person]
    columns: list[Column]
    language: str = "en"  # "ar" or "en": the language column titles and values are shown in

    def __len__(self) -> int:
        return len(self.people)

    def text(self, row: int, key: str, lang: str | None = None) -> str:
        person = self.people[row]
        return fields.display(key, person.values.get(key), lang or self.language, person.feminine)

    def rows(self, lang: str | None = None) -> list[list[str]]:
        """Every row as display text, in column order."""
        return [[self.text(r, c.key, lang) for c in self.columns] for r in range(len(self.people))]

    def titles(self, lang: str | None = None) -> list[str]:
        return [c.title(lang or self.language) for c in self.columns]

    def set_text(self, row: int, key: str, text: str, today: date | None = None) -> None:
        """Store what the user typed in a cell, read the same way as text from a file."""
        person = self.people[row]
        person.issues.pop(key, None)
        parsed = fields.normalize(key, text) if key in fields.BY_KEY else (fields.Parsed(text.strip()) if text.strip() else None)
        if parsed is None:
            person.values.pop(key, None)
        else:
            person.values[key] = parsed.value
            if parsed.issue:
                person.issues[key] = parsed.issue
            if key == "gender" and parsed.value in fields.GENDER:
                person.feminine = parsed.value == "female"
            elif key == "marital_status" and parsed.value in fields.MARITAL:
                person.feminine = parsed.feminine or person.values.get("gender") == "female"
        check(person, today)

    def issue_count(self) -> int:
        return sum(len(p.issues) for p in self.people)


def check(person: Person, today: date | None = None) -> None:
    """Fill the age from the birth date when it's missing, and flag an age that doesn't match it."""
    if person.issues.get("age", "").startswith(_MISMATCH):
        del person.issues["age"]
    birth = person.values.get("birth_date")
    if "birth_date" in person.issues or not isinstance(birth, str) or not birth[:4].isdigit():
        return
    expected = age_on(birth, today)
    if expected is None:
        return
    age = person.values.get("age")
    if age is None:
        person.values["age"] = expected
    elif isinstance(age, int) and abs(age - expected) > 1 and "age" not in person.issues:
        person.issues["age"] = f"{_MISMATCH} (that would make them {expected})"


_MISMATCH = "Doesn't match the date of birth"


def build_columns(people: list[Person]) -> list[Column]:
    """Known fields in a fixed, sensible order, then custom labels in the order they were first seen."""
    known: set[str] = set()
    custom: list[str] = []
    for person in people:
        for key in person.values:
            if not person.has(key):
                continue
            if key in fields.BY_KEY:
                known.add(key)
            elif key not in custom:
                custom.append(key)
    ordered = sorted(known, key=fields.ORDER.__getitem__)
    return [Column(k, False) for k in ordered] + [Column(k, True) for k in custom]
