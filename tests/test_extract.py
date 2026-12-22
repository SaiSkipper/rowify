"""How Rowify reads people out of text. Each test is one way people actually write."""

import time
from datetime import date

import pytest

from rowify.core.dates import age_on, parse_date
from rowify.core.extract import extract
from rowify.core.fields import match_label, split_list

TODAY = date(2026, 12, 8)


def values(text: str, lang: str = "en") -> list[dict[str, str]]:
    table = extract(text, TODAY)
    rows = [{c.key: table.text(r, c.key, lang) for c in table.columns} for r in range(len(table))]
    return [{k: v for k, v in row.items() if v} for row in rows]


# ------------------------------------------------------------------ labelled text
def test_arabic_labels_two_people():
    rows = values(
        "الاسم: أحمد محمد\nالعمر: 28\nتاريخ الميلاد: 12/03/1997\nالحالة الاجتماعية: متزوج\n"
        "العمل: مهندس برمجيات\nالهوايات: القراءة، السباحة وكرة القدم\n\n"
        "الاسم: سارة علي\nالعمر: ٣٠\nالحالة الاجتماعية: عزباء\nالوظيفة: معلمة\nالهوايات: الرسم والطبخ",
        "ar",
    )
    assert rows[0] == {
        "name": "أحمد محمد", "age": "28", "birth_date": "1997-03-12", "marital_status": "متزوج",
        "job": "مهندس برمجيات", "hobbies": "القراءة، السباحة، كرة القدم",
    }
    assert rows[1]["name"] == "سارة علي"
    assert rows[1]["age"] == "30"  # Arabic-Indic digits
    assert rows[1]["marital_status"] == "عزباء"  # feminine form kept
    assert rows[1]["hobbies"] == "الرسم، الطبخ"


def test_english_labels_on_one_line():
    rows = values("Name: Ali Hassan, Age: 40, Job: Teacher, Status: divorced, Hobbies: football, music\n"
                  "Name: Lina Saleh, Age: 22, Job: Student, Status: single")
    assert [r["name"] for r in rows] == ["Ali Hassan", "Lina Saleh"]
    assert rows[0]["hobbies"] == "football, music"
    assert rows[0]["marital_status"] == "Divorced"


def test_a_repeated_label_starts_the_next_person_without_blank_lines():
    rows = values("Name: Ann\nAge: 30\nName: Bob\nAge: 41")
    assert [(r["name"], r["age"]) for r in rows] == [("Ann", "30"), ("Bob", "41")]


def test_value_on_the_lines_after_its_label():
    rows = values("الاسم: خالد\nالهوايات:\n- الشطرنج\n- الجري\nالعمل: طيار", "ar")
    assert rows == [{"name": "خالد", "job": "طيار", "hobbies": "الشطرنج، الجري"}]


def test_unknown_labels_become_their_own_columns():
    table = extract("Name: Sam\nBlood type: O+\nFavourite colour: green", TODAY)
    assert [c.title("en") for c in table.columns] == ["Name", "Blood type", "Favourite colour"]
    assert table.columns[1].custom


def test_paragraph_without_a_name_joins_the_person_above():
    rows = values("Name: Rami\nAge: 31\n\nHobbies: chess")
    assert rows == [{"name": "Rami", "age": "31", "hobbies": "chess"}]


# ------------------------------------------------------------------ free sentences
def test_arabic_sentences():
    rows = values(
        "مرحبا، اسمي عمر خالد وعمري 25 سنة، أعمل كمحاسب في شركة اتصالات وأنا أعزب. بحب القراءة والسفر.\n"
        "سارة عمرها 31 سنة ومتزوجة، بتشتغل دكتورة، ساكنة بعمان، من مواليد 5 آذار 1994.",
        "ar",
    )
    assert rows[0]["name"] == "عمر خالد"  # "عمر" is a name here, not "age"
    assert rows[0]["age"] == "25"
    assert rows[0]["job"] == "محاسب"
    assert rows[0]["marital_status"] == "أعزب"
    assert rows[0]["hobbies"] == "القراءة، السفر"
    assert rows[1]["name"] == "سارة"
    assert rows[1]["marital_status"] == "متزوجة"
    assert rows[1]["job"] == "دكتورة"
    assert rows[1]["city"] == "عمان"
    assert rows[1]["birth_date"] == "1994-03-05"


def test_english_sentences():
    rows = values(
        "Hi, my name is John Smith. I'm 34 years old and I work as a software engineer at Google. "
        "I'm married and I love hiking, chess and photography.\n\n"
        "Maria Lopez is 27, single, works as a nurse. She lives in Madrid. Born on March 3rd, 1998. "
        "Email: maria@example.com, phone +34 612 345 678"
    )
    assert rows[0] == {
        "name": "John Smith", "age": "34", "marital_status": "Married", "job": "software engineer",
        "hobbies": "hiking, chess, photography",
    }
    assert rows[1]["name"] == "Maria Lopez"
    assert rows[1]["age"] == "27"
    assert rows[1]["job"] == "nurse"
    assert rows[1]["city"] == "Madrid"
    assert rows[1]["birth_date"] == "1998-03-03"
    assert rows[1]["email"] == "maria@example.com"
    assert rows[1]["phone"] == "+34612345678"


def test_not_married_is_single():
    assert values("اسمي رامي، غير متزوج", "ar")[0]["marital_status"] == "أعزب"
    assert values("My name is Tom and I'm not married")[0]["marital_status"] == "Single"


def test_ana_followed_by_a_job_is_not_a_name():
    rows = values("أنا مهندس وعمري 30", "ar")
    assert rows == [{"age": "30", "job": "مهندس"}]


def test_nationality_after_im_is_not_a_name():
    rows = values("I'm Jordanian and I'm 22 years old")
    assert "name" not in rows[0]


def test_comma_lists_and_numbering():
    rows = values("1. أحمد، 25، مهندس، متزوج\n2. ليلى، 33، طبيبة، عزباء\n3. John Doe, 45, teacher, married", "ar")
    assert [(r["name"], r["age"], r["job"]) for r in rows] == [
        ("أحمد", "25", "مهندس"), ("ليلى", "33", "طبيبة"), ("John Doe", "45", "teacher"),
    ]


def test_negation_ends_a_hobby_list_and_age_in_brackets():
    rows = values("اسمي ليث، عمري ٢٢ سنة، بحب كرة القدم والجيم، لسا مش متزوج.", "ar")
    assert rows[0]["hobbies"] == "كرة القدم، الجيم"
    assert rows[0]["marital_status"] == "أعزب"
    rows = values("- Emily Chen (41) - Architect - divorced")
    assert rows == [{"name": "Emily Chen", "age": "41", "marital_status": "Divorced", "job": "Architect"}]


def test_years_of_experience_are_not_an_age():
    rows = values("اسمي باسل، عندي خبرة 5 سنوات بالتصميم", "ar")
    assert "age" not in rows[0]


# ------------------------------------------------------------------ pasted tables
def test_csv_with_a_header_row():
    rows = values("Name,Age,Job,Marital status,City\nAhmad,30,Developer,Married,Amman\nRana,26,Designer,Single,Irbid")
    assert rows[1] == {"name": "Rana", "age": "26", "job": "Designer", "marital_status": "Single", "city": "Irbid"}


def test_tab_separated_from_excel_and_markdown():
    assert values("الاسم\tالعمر\nهدى\t29", "ar") == [{"name": "هدى", "age": "29"}]
    md = "| Name | Age | Hobby |\n|---|---|---|\n| Leo | 19 | guitar |"
    assert values(md) == [{"name": "Leo", "age": "19", "hobbies": "guitar"}]


# ------------------------------------------------------------------ checks
def test_age_is_filled_from_the_birth_date():
    assert values("Name: Nour\nDate of birth: 2000-12-09")[0]["age"] == "25"


def test_an_age_that_contradicts_the_birth_date_is_flagged():
    table = extract("Name: Zaid\nAge: 50\nDOB: 1990-01-01", TODAY)
    assert "age" in table.people[0].issues


def test_bad_values_are_kept_and_flagged():
    table = extract("Name: Q\nAge: 300\nEmail: not-an-email\nDate of birth: someday", TODAY)
    person = table.people[0]
    assert set(person.issues) == {"age", "email", "birth_date"}
    assert person.values["birth_date"] == "someday"


def test_editing_a_cell_reads_it_like_input():
    table = extract("Name: Mona\nStatus: single", TODAY)
    table.set_text(0, "marital_status", "متزوجة", TODAY)
    assert table.text(0, "marital_status", "ar") == "متزوجة"
    assert table.text(0, "marital_status", "en") == "Married"
    table.set_text(0, "birth_date", "1 January 2000", TODAY)
    assert table.people[0].values["age"] == 26


def test_switching_language_changes_titles_and_values():
    table = extract("Name: Adam\nStatus: married\nGender: male", TODAY)
    assert table.titles("ar") == ["الاسم", "الجنس", "الحالة الاجتماعية"]
    assert table.rows("ar")[0] == ["Adam", "ذكر", "متزوج"]


def test_empty_and_noise_input():
    assert len(extract("", TODAY)) == 0
    assert len(extract("\n\n---\n   \n", TODAY)) == 0
    assert len(extract("just some words with nothing personal", TODAY)) == 0


# ------------------------------------------------------------------ building blocks
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("12/03/1997", "1997-03-12"),
        ("03/25/1997", "1997-03-25"),  # can't be day-first
        ("1997-03-12", "1997-03-12"),
        ("12 مارس 1997", "1997-03-12"),
        ("5 تشرين الثاني 1990", "1990-11-05"),
        ("March 3rd, 1998", "1998-03-03"),
        ("3 of March 1998", "1998-03-03"),
        ("آذار 1990", "1990-03"),
        ("مواليد ١٩٩٥", "1995"),
        ("31/02/2000", None),
        ("2030-01-01", None),  # future
        ("nothing", None),
    ],
)
def test_parse_date(text, expected):
    assert parse_date(text, TODAY) == expected


def test_age_on():
    assert age_on("2000-12-09", TODAY) == 25
    assert age_on("2000-12-08", TODAY) == 26
    assert age_on("1990", TODAY) == 36


def test_labels_and_lists():
    assert match_label("Date of Birth") == "birth_date"
    assert match_label("الحاله الاجتماعيه") == "marital_status"
    assert match_label("اسم الأب") is None  # father's name is a different column, not "name"
    assert split_list("القراءة والسباحة، وسائل التواصل") == ["القراءة", "السباحة", "وسائل التواصل"]
    assert split_list("reading, chess and art / music") == ["reading", "chess", "art", "music"]


# ------------------------------------------------------------------ hostile input
@pytest.mark.parametrize(
    "text",
    [
        " " * 200_000,
        "a:" * 50_000,
        ("اسمي " * 5000) + "x",
        ("عمري " * 5000),
        ("1" * 3000 + "-") * 20,
        "Name: " + "x," * 40_000,
        ("بحب " * 3000) + "\n" + ("و" * 4000),
        "+" + "1 " * 20_000,
        chr(10).join("|" + "|".join(["x"] * 50) + "|" for _ in range(1500)),  # a huge table with no headers
        ("Name: Ali" + chr(10) + "Age: 3" + chr(10)) * 3000,
    ],
)
def test_hostile_input_finishes_fast(text):
    start = time.perf_counter()
    extract(text, TODAY)
    assert time.perf_counter() - start < 1


def test_short_words_in_lists_do_not_crash():
    # Found by fuzzing: a one-letter word in a list used to read past its end.
    assert split_list("القراءة و السباحة") == ["القراءة", "السباحة"]
    assert split_list("a b") == ["a b"]
    extract("الهوايات: و", TODAY)


def test_random_input_never_crashes():
    import random

    rnd = random.Random(1)
    pieces = ["الاسم", "العمر", "الهوايات", ":", "،", ",", "و", "\n", " ", "=1+1", "(", ")", "12/13/2020", "Name", "Age", "x"]
    for _ in range(2000):
        text = "".join(rnd.choice(pieces) if rnd.random() < 0.9 else chr(rnd.randint(1, 0x10FFFF))
                       for _ in range(rnd.randint(0, 60)))
        extract(text, TODAY)


# ------------------------------------------------------------------ found with real-world input
def people(text):
    return [p.values for p in extract(text).people]


def test_one_american_date_decides_for_the_whole_text():
    rows = people("name,dob\nSam Lee,03/25/1998\nAna Ruiz,04/05/1999\n")
    assert [r["birth_date"] for r in rows] == ["1998-03-25", "1999-04-05"]
    rows = people("name,dob\nSam Lee,25/03/1998\nAna Ruiz,04/05/1999\n")
    assert [r["birth_date"] for r in rows] == ["1998-03-25", "1999-05-04"]


def test_a_staff_table_keeps_every_column():
    rows = people("Employee Name,Department,Salary,Start Date\nSam Lee,Kitchen,450,01/02/2024\nAna Ruiz,Design,900,15/03/2023\n")
    assert rows[0] == {"name": "Sam Lee", "Department": "Kitchen", "Salary": "450", "Start Date": "01/02/2024"}
    assert len(rows) == 2


def test_family_name_first_in_a_table():
    rows = people('Name,Job\n"Lee, Sam",Chef\n"Ruiz, Ana Maria",Architect\n')
    assert [r["name"] for r in rows] == ["Sam Lee", "Ana Maria Ruiz"]


@pytest.mark.parametrize("text", [
    "الاسم: خالد حسن العمر: 33 الوظيفة: مهندس",
    "[12/20/26, 9:14 PM] Omar: الاسم: خالد حسن العمر: 33 الوظيفة: مهندس",
    "20/12/2026, 21:14 - Omar: الاسم: خالد حسن، العمر: 33، الوظيفة: مهندس",
    "الاسم خالد حسن العمر 33 الوظيفة مهندس",
])
def test_arabic_details_on_one_line(text):
    assert people(text) == [{"name": "خالد حسن", "age": 33, "job": "مهندس"}]


def test_english_labels_on_one_line_without_commas():
    assert people("Full name: Sam Lee Age: 30 Job title: Teacher Marital status: single") == [
        {"name": "Sam Lee", "age": 30, "job": "Teacher", "marital_status": "single"}]


def test_a_second_phone_is_kept_under_its_own_label():
    [row] = people("Name: Sam Lee\nEmergency phone: 0791234567\nPhone: 0780000000\nWork email: a@b.com\nEmail: c@d.com")
    assert row == {"name": "Sam Lee", "Emergency phone": "0791234567", "phone": "0780000000",
                   "Work email": "a@b.com", "email": "c@d.com"}


def test_notes_that_mention_someone_stay_notes():
    [row] = people("Name: Zed\nNotes: Met Tom. Anna is 35 and works as a nurse.")
    assert row == {"name": "Zed", "notes": "Met Tom. Anna is 35 and works as a nurse."}


def test_two_people_in_one_paragraph():
    rows = people("Tom is 40 and works as a pilot. Anna is 35 and works as a nurse. She lives in Madrid.")
    assert [(r["name"], r["age"], r["job"]) for r in rows] == [("Tom", 40, "pilot"), ("Anna", 35, "nurse")]
    assert rows[1]["city"] == "Madrid"
    rows = people("أحمد عمره 30 ويعمل مهندس. سارة عمرها 25 وتعمل معلمة.")
    assert [(r["name"], r["age"]) for r in rows] == [("أحمد", 30), ("سارة", 25)]


def test_a_cv_heading_is_not_a_job_and_a_city_is_not_a_name():
    [row] = people("SARA NASSER\nGraphic Designer\nAmman, Jordan | +962 79 123 4567 | sara@example.com")
    assert row["job"] == "Graphic Designer" and row["city"] == "Amman" and row.get("name") != "Amman"


def test_two_phone_numbers_and_a_baby():
    [person] = extract("Name: Ali\nPhone: 0791234567 / 0781234567\nAge: 8 months").people
    assert person.values["phone"] == "0791234567 / 0781234567" and "phone" not in person.issues
    assert person.values["age"] == "8 months" and "age" in person.issues
