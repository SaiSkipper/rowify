"""Field-by-field accuracy on real-world-style text, and no invented rows for text that isn't about people."""

from datetime import date

import pytest

from rowify.core import extract
from rowify.core.text import fold

from .accuracy_cases import CASES, HOLDOUT

TODAY = date(2026, 12, 8)
CONTAINS = {"job", "education", "address"}  # the expected words only have to appear in what was found


def same(key: str, want, got) -> bool:
    if got is None:
        return False
    if key == "hobbies":
        return sorted(fold(x) for x in want) == sorted(fold(x) for x in got)
    if isinstance(want, int):
        return got == want
    if key in CONTAINS:
        return fold(want) in fold(str(got))
    if key == "phone":
        return [c for c in want if c.isdigit()] == [c for c in str(got) if c.isdigit()]
    return fold(str(want)) == fold(str(got))


@pytest.mark.parametrize(("text", "people"), CASES + HOLDOUT, ids=lambda v: v[:40] if isinstance(v, str) else "")
def test_every_field_is_read(text, people):
    table = extract(text, TODAY)
    assert len(table.people) == len(people)
    for want, person in zip(people, table.people, strict=True):
        wrong = {k: person.values.get(k) for k, v in want.items() if not same(k, v, person.values.get(k))}
        assert not wrong, f"expected {want}"


@pytest.mark.parametrize("text", [
    "The meeting is in London at 5pm tomorrow.",
    "I love this product, it's great and works fine.",
    "الاجتماع بكرا الساعة 5 في عمان",
    "شكرا كتير على المساعدة، الله يعطيك العافية",
    "Call me tomorrow please",
    "Sales grew 12% in Q3 from Dubai and Riyadh branches.",
    "من زمان ما شفتك، كيفك؟",
    "He is going to Paris next week.",
    "Order #48213 shipped on 12/03/2024 to Cairo.",
    "I work from home on Mondays.",
    "الطقس اليوم حار في الرياض و جدة",
    "عندي سؤال عن العامل",
    "الطالب طالب بحقوقه",
    "مرحبا الاجتماع مع المدير بكرا",
])
def test_text_about_no_one_gives_no_rows(text):
    assert extract(text, TODAY).people == []


def test_a_job_alone_on_its_line_is_still_read():
    assert extract("طالب جامعي", TODAY).people[0].values["job"] == "طالب جامعي"
    assert extract("software engineer", TODAY).people[0].values["job"] == "software engineer"


def test_a_relative_s_job_is_not_theirs():
    person = extract("سارة 30 سنة زوجها مهندس من عمان", TODAY).people[0]
    assert person.values.get("job") is None and person.values["age"] == 30
    person = extract("هبة عمرها 22 وأبوها طبيب", TODAY).people[0]
    assert person.values.get("job") is None


def test_greetings_and_titles_are_not_part_of_the_name():
    person = extract("معك أبو أحمد، عمري 50، سواق شاحنة من الخليل، متزوج", TODAY).people[0]
    assert person.values["name"] == "أبو أحمد" and person.values["city"] == "الخليل"
    person = extract("Dr. Sarah Wilson, 45, cardiologist, lives in Boston, married, loves tennis and jazz.", TODAY).people[0]
    assert person.values["name"] == "Sarah Wilson" and person.values["hobbies"] == ["tennis", "jazz"]
