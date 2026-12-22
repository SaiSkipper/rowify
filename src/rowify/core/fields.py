"""The fields Rowify knows: their column titles, the labels people write for them, and how
each value is cleaned, checked and shown.

Values are kept typed (an age is an ``int``, hobbies are a ``list``, marital status is a
key such as ``"married"``) and only turned into text, in Arabic or English, for display.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from .dates import parse_date
from .text import any_of, fold, has_latin


@dataclass(frozen=True)
class Field:
    key: str
    ar: str  # column title in Arabic
    en: str  # column title in English
    labels: tuple[str, ...]  # what people write before the value: "الاسم:", "Name:" ...


FIELDS: tuple[Field, ...] = (
    Field("name", "الاسم", "Name", (
        "الاسم", "اسم", "الاسم الكامل", "الاسم الثلاثي", "الاسم الرباعي", "الاسم الاول", "اسم الشخص",
        "name", "full name", "first name", "given name", "my name",
    )),
    Field("surname", "اسم العائلة", "Surname", (
        "اسم العائلة", "العائلة", "الكنية", "اللقب", "last name", "surname", "family name",
    )),
    Field("age", "العمر", "Age", ("العمر", "عمر", "السن", "سن", "age", "my age")),
    Field("birth_date", "تاريخ الميلاد", "Date of birth", (
        "تاريخ الميلاد", "تاريخ الولادة", "الميلاد", "الولادة", "مواليد", "تولد", "تاريخ ميلادي",
        "date of birth", "birth date", "birthdate", "dob", "d.o.b", "birthday", "born",
    )),
    Field("gender", "الجنس", "Gender", ("الجنس", "النوع", "gender", "sex")),
    Field("marital_status", "الحالة الاجتماعية", "Marital status", (
        "الحالة الاجتماعية", "الحالة", "الوضع الاجتماعي", "الحالة الزوجية",
        "marital status", "status", "relationship status", "civil status", "relationship",
    )),
    Field("job", "العمل", "Job", (
        "العمل", "الوظيفة", "المهنة", "الشغل", "العمل الحالي", "الوظيفة الحالية", "طبيعة العمل",
        "job", "occupation", "profession", "work", "job title", "position", "career", "employment",
    )),
    Field("education", "التعليم", "Education", (
        "التعليم", "المؤهل", "المؤهل العلمي", "الشهادة", "الدراسة", "التخصص", "المستوى التعليمي", "الجامعة",
        "education", "degree", "qualification", "major", "studies", "university", "school",
    )),
    Field("hobbies", "الهوايات", "Hobbies", (
        "الهوايات", "الهواية", "هواياتي", "هوايتي", "الاهتمامات", "الميول",
        "hobbies", "hobby", "interests", "my hobbies", "likes",
    )),
    Field("nationality", "الجنسية", "Nationality", ("الجنسية", "nationality", "citizenship")),
    Field("city", "المدينة", "City", (
        "المدينة", "السكن", "مكان السكن", "مكان الإقامة", "الإقامة", "مدينة", "المنطقة",
        "city", "town", "location", "lives in", "residence", "hometown",
    )),
    Field("country", "البلد", "Country", ("البلد", "الدولة", "بلد", "country")),
    Field("address", "العنوان", "Address", ("العنوان", "address", "home address")),
    Field("phone", "الهاتف", "Phone", (
        "الهاتف", "رقم الهاتف", "الجوال", "رقم الجوال", "الموبايل", "رقم الموبايل", "التلفون", "تلفون",
        "هاتف", "جوال", "موبايل", "واتساب", "الواتساب",
        "phone", "mobile", "tel", "telephone", "cell", "phone number", "mobile number", "whatsapp",
    )),
    Field("email", "البريد الإلكتروني", "Email", (
        "البريد الإلكتروني", "البريد الالكتروني", "البريد", "الإيميل", "ايميل", "إيميل",
        "email", "e-mail", "mail", "email address",
    )),
    Field("notes", "ملاحظات", "Notes", ("ملاحظات", "ملاحظة", "نبذة", "notes", "note", "comments", "bio", "about")),
)
BY_KEY = {f.key: f for f in FIELDS}
ORDER = {f.key: i for i, f in enumerate(FIELDS)}

_LABELS: dict[str, str] = {}
for _field in FIELDS:
    for _label in _field.labels:
        _LABELS[fold(_label)] = _field.key
        if fold(_label).startswith("ال") and len(_label) > 4:
            _LABELS.setdefault(fold(_label)[2:], _field.key)  # "اسم" for "الاسم", "عمر" for "العمر"
_LABEL_EXTRAS = frozenset({"address", "number", "no", "current", "title", "full", "home", "personal",
                           "contact", "of", "residence", "present", "employee", "student", "customer", "client",
                           "member", "patient", "الموظف", "الموظفة", "الطالب", "الطالبة", "العميل", "الزبون", "المريض", "الحالي", "الحالية", "الكامل", "الشخصي"})
_LABEL_NOISE = re.compile(r"^(?:my|his|her|your|the|their)\s+|[\s.\-_*#•:]+$", re.I)


def match_label(label: str) -> str | None:
    """The field key for a label such as "الحالة الاجتماعية" or "Date of Birth", or None."""
    folded = fold(_LABEL_NOISE.sub("", label.strip(" *#•-_.")))
    if key := _LABELS.get(folded) or _LABELS.get(fold(_LABEL_NOISE.sub("", folded))):
        return key
    # "E-mail Address", "City of residence", "Current job": a known label with a harmless extra word
    words = [w for w in folded.split() if w not in _LABEL_EXTRAS]
    if words and len(words) < len(folded.split()) and (key := _LABELS.get(" ".join(words))):
        return key
    # "هواياته", "اسمها", "مهنته": the same label with "his / her / my" attached
    for ending in ("هم", "ها", "ه", "ي", "ك"):
        stem = folded.removesuffix(ending)
        if stem != folded and len(stem) >= 3:
            for candidate in (stem, stem[:-1] + "ه" if stem.endswith("ت") else ""):
                if candidate and (key := _LABELS.get(candidate)):
                    return key
    return None


# ------------------------------------------------------------------ vocabularies
MARITAL: dict[str, tuple[str, str, str]] = {  # key: (Arabic, Arabic feminine, English)
    "single": ("أعزب", "عزباء", "Single"),
    "married": ("متزوج", "متزوجة", "Married"),
    "divorced": ("مطلق", "مطلقة", "Divorced"),
    "widowed": ("أرمل", "أرملة", "Widowed"),
    "engaged": ("مخطوب", "مخطوبة", "Engaged"),
}
_MARITAL_WORDS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {  # key: (masculine/neutral, feminine)
    "single": (("أعزب", "عازب", "سنجل", "single", "unmarried", "not married"), ("عزباء", "عزبا", "عازبة")),
    "married": (("متزوج", "married", "متجوز"), ("متزوجة", "متجوزة")),
    "divorced": (("مطلق", "divorced", "منفصل", "separated"), ("مطلقة", "منفصلة")),
    "widowed": (("أرمل", "widowed", "widower", "widow"), ("أرملة",)),
    "engaged": (("مخطوب", "engaged"), ("مخطوبة",)),
}
_NOT = r"(?:غير|مش|مو|ليس|لست|لسا|لسه|مانيش|مب)\s"
MARITAL_RE = re.compile(
    r"(?<!\w)(" + _NOT + r")?و?(" + any_of([w for m, f in _MARITAL_WORDS.values() for w in m + f]) + r")(?!\w)",
    re.I,
)
_MARITAL_LOOKUP = {fold(w): (k, w in f) for k, (m, f) in _MARITAL_WORDS.items() for w in m + f}

GENDER: dict[str, tuple[str, str]] = {"male": ("ذكر", "Male"), "female": ("أنثى", "Female")}
_GENDER_WORDS = {
    **{fold(w): "male" for w in ("ذكر", "male", "m", "man", "رجل", "boy", "شاب", "ولد")},
    **{fold(w): "female" for w in ("أنثى", "انثي", "female", "f", "woman", "امرأة", "امراه", "girl", "بنت", "فتاة", "ست")},
}

JOBS = (
    "مهندس", "مهندسة", "طبيب", "طبيبة", "دكتور", "دكتورة", "مدرس", "مدرسة", "معلم", "معلمة", "أستاذ", "أستاذة",
    "محاسب", "محاسبة", "مبرمج", "مبرمجة", "مطور", "مطورة", "مصمم", "مصممة", "ممرض", "ممرضة", "محامي", "محامية",
    "موظف", "موظفة", "سائق", "سواق", "سواقة", "شوفير", "نجار", "حداد", "كهربائي", "سباك", "طباخ", "طباخة", "شيف", "صيدلي", "صيدلانية",
    "مدير", "مديرة", "رسام", "رسامة", "كاتب", "كاتبة", "صحفي", "صحفية", "تاجر", "تاجرة", "فني", "فنية",
    "مترجم", "مترجمة", "مسوق", "مسوقة", "طالب", "طالبة", "باحث", "باحثة", "عامل", "عاملة", "جندي", "ضابط",
    "شرطي", "طيار", "مضيفة", "خياط", "خياطة", "حلاق", "مزارع", "بائع", "بائعة", "مصور", "مصورة", "ممثل",
    "ممثلة", "مغني", "مغنية", "لاعب", "لاعبة", "مدرب", "مدربة", "متقاعد", "متقاعدة", "ربة منزل", "ربة بيت",
    "مستشار", "مستشارة", "أخصائي", "أخصائية", "فريلانسر", "صانع محتوى", "يوتيوبر", "رائد أعمال",
    "engineer", "developer", "programmer", "doctor", "physician", "nurse", "teacher", "professor", "lecturer",
    "student", "accountant", "lawyer", "designer", "artist", "writer", "journalist", "manager", "chef", "cook",
    "driver", "pilot", "pharmacist", "dentist", "architect", "farmer", "mechanic", "electrician", "plumber",
    "carpenter", "photographer", "actor", "actress", "singer", "musician", "translator", "marketer", "salesman",
    "saleswoman", "cashier", "consultant", "analyst", "scientist", "researcher", "freelancer", "retired",
    "homemaker", "housewife", "entrepreneur", "police officer", "soldier", "barber", "tailor", "secretary",
    "receptionist", "technician", "banker", "economist", "coach", "trainer", "athlete", "footballer",
    "youtuber", "content creator", "editor", "officer", "clerk", "waiter", "waitress", "surgeon", "therapist",
)
JOBS_FOLDED = frozenset(fold(j) for j in JOBS)
_JOB_SUFFIX = re.compile(r"(?:er|or|ist|ian|eer|ant)$", re.I)
_NOT_JOBS = frozenset({
    "mother", "father", "brother", "sister", "daughter", "lover", "member", "user", "beginner", "other",
    "winner", "fan", "owner", "never", "ever", "after", "over", "under", "together", "older", "younger",
    "christian", "italian", "indian", "canadian", "australian", "brazilian", "iranian", "jordanian", "syrian",
    "palestinian", "egyptian", "tunisian", "algerian", "libyan", "lebanese", "nigerian", "russian", "asian",
})


@lru_cache(maxsize=16384)
def looks_like_job(phrase: str) -> bool:
    """True for "مهندس برمجيات", "software engineer", "teacher" ... (used where nothing else says it's a job)."""
    words = [fold(w) for w in phrase.split()]
    if not words:
        return False
    if fold(phrase) in JOBS_FOLDED or any(w in JOBS_FOLDED or w.removeprefix("ال") in JOBS_FOLDED for w in words):
        return True
    last = words[-1]
    return has_latin(last) and bool(_JOB_SUFFIX.search(last)) and last not in _NOT_JOBS


# ------------------------------------------------------------------ normalisers
_EMAIL = re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,6}")
_PHONE_CHARS = re.compile(r"[^\d+]")
_LIST_SPLIT = re.compile(r"\s*(?:[,،;؛/|•]|\s(?:and|&|or)\s|\n)\s*", re.I)
_TRIM = " \t.,،;؛:!?؟\"'«»()[]{}-–—*•"
# Words whose first letter is a real و, not "and": never split before them.
_WAW_WORDS = frozenset({
    "وسائل", "وقت", "وطن", "ورق", "وجه", "وزن", "ورد", "وظيفة", "وظائف", "ولد", "وجبات", "وجبة", "وثائقي",
    "وثائقية", "وثائقيات", "واجب", "واجبات", "وحدة", "وسط", "وصفات", "وصفة", "ويب", "وزارة", "وراثة", "ورشة",
    "ورش", "وقود", "وجهات", "ودية", "وردة", "ورود", "وليد", "وسيم", "وفاء", "وئام", "وعد", "وجدان", "وديع",
})


def split_list(text: str) -> list[str]:
    """ "القراءة والسباحة، الرسم" -> ["القراءة", "السباحة", "الرسم"]; "reading, chess and art" -> 3 items."""
    items: list[str] = []
    for part in _LIST_SPLIT.split(text):
        words: list[str] = []
        for word in part.split():
            if word == "و":  # "القراءة و السباحة": a spaced-out "and"
                if words:
                    items.append(" ".join(words))
                words = []
                continue
            # "والسباحة", "وكرة القدم": a leading و joins a new item, unless و is part of the word.
            joins = (
                len(word) >= 4 and word.startswith("و")
                and (word[1:3] == "ال" or (word[1] != "ا" and word not in _WAW_WORDS))
            )
            if words and joins:
                items.append(" ".join(words))
                words = [word[1:]]
            else:
                words.append(word)
        if words:
            items.append(" ".join(words))
    seen: set[str] = set()
    out = []
    for item in (i.strip(_TRIM) for i in items):
        if item and fold(item) not in seen:
            seen.add(fold(item))
            out.append(item)
    return out


# Words that mean "engaged" only when they sit next to a marital-status label ("خاطب" is also a verb).
_LABEL_ONLY_MARITAL = {fold("خاطب"): ("engaged", False), fold("خاطبة"): ("engaged", True),
                       fold("in a relationship"): ("engaged", False)}


def marital_of(text: str, labelled: bool = False) -> tuple[str, bool] | None:
    """("married", feminine?) for the first marital word in the text, handling "غير متزوج" / "not married"."""
    if labelled and (hit := _LABEL_ONLY_MARITAL.get(fold(text.strip(_TRIM)))):
        return hit
    m = MARITAL_RE.search(text)
    if not m:
        return None
    key, feminine = _MARITAL_LOOKUP[fold(m[2])]
    if m[1] and key == "married":
        return "single", feminine
    return key, feminine


def tidy_name(text: str) -> str:
    text = " ".join(text.strip(_TRIM).split())[:80]
    if has_latin(text) and (text.islower() or text.isupper()):
        text = text.title()
    return text


_BABY = re.compile(r"\d\s?(?:months?|weeks?|days?|mo)\b|\d\s?(?:شهر|شهور|أشهر|اشهر|أسبوع|أسابيع|يوم|أيام)(?!\w)", re.I)


@dataclass
class Parsed:
    value: object  # what goes in the cell
    issue: str | None = None  # why it looks wrong, shown as a warning
    feminine: bool = False  # the word was feminine ("متزوجة"): show feminine Arabic forms


def normalize(key: str, raw: str) -> Parsed | None:
    """Turn the text written for a field into its typed value. None when there's nothing usable."""
    raw = " ".join(raw.split()).strip(" \t,،;؛")
    if not raw:
        return None
    if key in ("name", "surname"):
        name = tidy_name(re.split(r"[,،;(]", raw)[0])  # "John, I like chess" -> "John"
        return Parsed(name) if name else None
    if key == "age":
        m = re.search(r"(?<!\d)\d{1,3}(?!\d)", raw)
        if not m or _BABY.search(raw):
            return Parsed(raw, "Couldn't read an age here")
        age = int(m[0])
        return Parsed(age) if 0 < age <= 120 else Parsed(age, "This age looks wrong")
    if key == "birth_date":
        when = parse_date(raw)
        return Parsed(when) if when else Parsed(raw, "Couldn't read this date")
    if key == "gender":
        gender = _GENDER_WORDS.get(fold(raw.strip(_TRIM)))
        return Parsed(gender, feminine=gender == "female") if gender else Parsed(raw)
    if key == "marital_status":
        found = marital_of(raw, labelled=True)
        return Parsed(found[0], feminine=found[1]) if found else Parsed(raw)
    if key == "hobbies":
        items = split_list(raw)
        return Parsed(items) if items else None
    if key == "phone":
        parts = re.split(r"\s?(?:[/,،;؛|]|\bor\b|(?<!\w)أو(?!\w))\s?", raw)
        if len(parts) > 1:  # "0791234567 / 0781234567"
            several = [normalize("phone", part) for part in parts]
            if all(p and not p.issue for p in several):
                return Parsed(" / ".join(str(p.value) for p in several if p))
        digits = _PHONE_CHARS.sub("", raw)
        plus = digits.startswith("+")
        digits = digits.replace("+", "")
        if 6 <= len(digits) <= 15:
            return Parsed(("+" if plus else "") + digits)
        return Parsed(raw, "This phone number looks incomplete")
    if key == "email":
        m = _EMAIL.search(raw)
        return Parsed(m[0].lower()) if m else Parsed(raw, "This email address looks wrong")
    return Parsed(raw[:500])


# ------------------------------------------------------------------ display
def display(key: str, value: object, lang: str, feminine: bool = False) -> str:
    """The text shown in the table and written to files, in Arabic ("ar") or English ("en")."""
    if value is None or value == "" or value == []:
        return ""
    if isinstance(value, list):
        return ("، " if lang == "ar" else ", ").join(str(v) for v in value)
    if key == "marital_status" and value in MARITAL:
        ar, ar_f, en = MARITAL[value]
        return en if lang == "en" else (ar_f if feminine else ar)
    if key == "gender" and value in GENDER:
        ar, en = GENDER[value]
        return en if lang == "en" else ar
    return str(value)


def title(key: str, lang: str) -> str:
    field = BY_KEY.get(key)
    if field is None:
        return key  # a label Rowify doesn't know: kept exactly as the user wrote it
    return field.en if lang == "en" else field.ar
