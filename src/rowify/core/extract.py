"""Read people out of text: labelled lines ("الاسم: أحمد"), free sentences ("اسمي سارة وعمري 30"),
comma lists ("John, 30, teacher") and pasted tables (CSV, tab-separated, Markdown).

The main entry point is ``extract(text) -> Table``. Everything here is plain Python with
bounded patterns (no regex can run away on hostile input) and a cap on input size.
"""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from itertools import islice

from . import fields
from .dates import parse_date, reading_order
from .fields import looks_like_job, marital_of, normalize, split_list, tidy_name
from .places import place_kind
from .table import Person, Table, build_columns, check
from .text import any_of, clean, fold, has_latin, is_arabic

MAX_PEOPLE = 10_000
MULTI = {"hobbies", "notes"}  # fields that collect several values instead of starting a new person
_TRIM = " \t.,،;؛:!?؟\"'«»()[]{}-–—*•"

# ------------------------------------------------------------------ line shapes
_SEPARATOR = re.compile(r"^[\s\-=_*~#.•·]{3,}$")
_BULLET = re.compile(r"^(?:[-*•·▪►✓✔–]\s?|\(?\d{1,3}[.)](?!\d)\s?|\d{1,3}\s?[-–](?=\s)\s?)")  # "- ", "1. ", "2) ", "3- "
_PAIR = re.compile(r"^([^:：=]{1,40}?)\s?[:：=]\s?(.*)$")
_DASH_PAIR = re.compile(r"^([^\-–—]{1,40}?)\s[-–—]\s(.+)$")
_SPLIT_PAIRS = re.compile(  # "Name: Ali, Age: 30" and "...two kids. Hobbies: chess": a new label after a comma or a full stop
    r"\s?[,،;؛|]\s?(?=[^,،;؛|:：=]{1,40}[:：=])|(?<=[.!?؟])\s(?=[^,،;؛|:：=.!?؟]{1,40}[:：=])"
)
# "الاسم: خالد العمر: 33 الوظيفة: مهندس": a known label after a value, with only a space between them
_NEXT_LABEL = re.compile(
    r"\s(?=" + any_of([label for f in fields.FIELDS for label in f.labels]) + r"\s?[:：])", re.I)
# "[12/20/26, 9:14 PM] Omar: ..." and "20/12/2026, 21:14 - Omar: ...": who sent a WhatsApp message, and when
_CHAT = re.compile(r"^\[?\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}[,،]?\s\d{1,2}:\d{2}(?::\d{2})?\s?(?:[AaPp]\.?[Mm]\.?|ص|م)?\]?"
                   r"\s?[-–]?\s?[^:]{1,40}:\s")
_SENTENCES = re.compile(r"(?<=[^\W\d_][.!?؟])\s+(?=[^\W\d_])")
_FAMILY_FIRST = re.compile(r"([^\W\d_][\w'’\-]*(?: [^\W\d_][\w'’\-]*)?), ?([^\W\d_][\w'’\-]*\.?(?: [^\W\d_][\w'’\-]*\.?){0,2})")
_SENTENCE_END = re.compile(r"[.!?؟؛;\n()\[\]\"«»|]")
_CLAUSE_END = re.compile(r"[,،.!?؟؛;\n()\[\]\"«»|:]")
_PARTS = re.compile(r"\s?[,،;؛|]\s?|\s[-–—]\s")
_ONE_WORD_FIELDS = {"email", "phone", "age", "gender"}  # values that never hold a comma
_NOT_LABELS = {"http", "https", "ftp", "mailto", "www", "file"}

# ------------------------------------------------------------------ word lists
_AR = {
    "name": ["اسمي", "إسمي", "اسمه", "اسمها", "بسمي"],
    "age": ["عمري", "عمره", "عمرها", "بعمر", "العمر"],  # not "عمر": it's also the name Omar
    "birth": ["مواليد", "تاريخ ميلادي", "تاريخ ميلاده", "تاريخ ميلادها", "ميلادي", "تولد", "تولدت", "مولود",
              "مولودة", "ولدت", "انولدت", "ولد"],
    "job": ["أعمل", "اعمل", "شغال", "شغالة", "بشتغل", "بيشتغل", "بتشتغل", "يشتغل", "تشتغل", "اشتغل", "أشتغل", "يعمل", "تعمل",
            "وظيفتي", "وظيفته", "وظيفتها", "مهنتي", "مهنته", "مهنتها", "شغلي", "شغله", "شغلها", "شغلتي"],
    "hobbies": ["هواياتي", "هوايتي", "هواياته", "هوايته", "هواياتها", "هوايتها", "بحب", "أحب", "احب", "يحب",
                "تحب", "بيحب", "بتحب", "أهوى", "يهوى", "تهوى", "يعشق", "تعشق", "بعشق", "أعشق", "بموت في",
                "يستمتع", "تستمتع", "بستمتع", "أستمتع"],
    "city": ["ساكن", "ساكنة", "أسكن", "بسكن", "يسكن", "تسكن", "بيسكن", "بتسكن", "مقيم", "مقيمة", "أقيم",
             "عايش", "عايشة", "أعيش", "يعيش", "تعيش", "من سكان", "من مدينة"],
    "nationality": ["جنسيتي", "جنسيته", "جنسيتها"],
    "education": ["خريج", "خريجة", "متخرج", "متخرجة", "درست", "بدرس", "أدرس", "يدرس", "تدرس", "تخصصي",
                  "تخصصه", "تخصصها", "حاصل على", "حاصلة على"],
}
_FEMININE_HINTS = ["اسمها", "عمرها", "تعمل", "تشتغل", "بتشتغل", "وظيفتها", "مهنتها", "شغلها", "تسكن", "بتسكن",
                   "ساكنة", "مقيمة", "عايشة", "تعيش", "هواياتها", "هوايتها", "تحب", "بتحب", "مولودة", "تولدت",
                   "خريجة", "متخرجة", "تدرس", "جنسيتها", "she", "she's", "her"]
_PRONOUNS = ["أنا", "انا", "هو", "هي", "إحنا", "i", "i'm", "im", "he", "she", "he's", "she's", "my", "his", "her",
             "we", "they", "you"]
_CONNECTORS = ["و", "في", "فى", "من", "على", "عند", "مع", "الى", "إلى", "لكن", "بس", "كمان", "ايضا", "أيضا",
               "حاليا", "حالياً", "وأنا", "and", "but", "who", "which", "that", "at", "in", "for", "with", "from",
               "is", "am", "are", "was", "were", "have", "has", "since", "also", "currently", "aged", "born", "age",
               "lives", "living", "works", "working", "likes", "loves", "enjoys", "years", "year", "old", "سنة",
               "سنه", "عام", "سنين", "سنوات", "the", "a", "an", "to", "of", "on", "as", "by", "or", "so", "now"]
_GREETINGS = ["مرحبا", "مرحباً", "اهلا", "أهلا", "اهلين", "السلام", "عليكم", "صباح", "مساء", "الخير", "النور",
              "hello", "hi", "hey", "dear", "greetings", "welcome", "كمان", "بدي", "يعني", "طيب", "this", "these",
              "today", "here", "there", "everyone", "اليوم", "هنا", "هذا", "هذه", "هاد", "هاي", "شخص", "person",
              "معك", "معكم", "معاك", "معكي", "حضرتك"]

_MARITAL_WORDS = [w for m, f in fields._MARITAL_WORDS.values() for w in m + f]
_TRIGGER_WORDS = [w for words in _AR.values() for w in words] + _MARITAL_WORDS

_NEGATIONS = ["غير", "مش", "مو", "ليس", "لست", "لسا", "لسه", "مانيش", "not", "never"]
_LIST_STOP = frozenset(fold(w) for w in _TRIGGER_WORDS + _PRONOUNS + _NEGATIONS + ["but", "لكن", "بس", "since", "who"])
_STOP = frozenset(fold(w) for w in _TRIGGER_WORDS + _PRONOUNS + _CONNECTORS + _NEGATIONS)
_NOT_NAMES = [  # words that follow "I'm" with a capital letter but aren't names
    "Jordanian", "Syrian", "Palestinian", "Egyptian", "Lebanese", "Iraqi", "Saudi", "Emirati", "Kuwaiti", "Qatari",
    "Bahraini", "Omani", "Yemeni", "Moroccan", "Tunisian", "Algerian", "Libyan", "Sudanese", "Arab", "American",
    "British", "English", "French", "German", "Italian", "Spanish", "Turkish", "Canadian", "Indian", "Pakistani",
    "Muslim", "Sorry", "Fine", "Good", "Happy", "Sad", "Here", "Ready", "Back", "Not", "So", "Very", "Also", "Still",
    "Just", "Currently", "Really", "Glad", "Excited", "Interested", "Looking", "Working", "Living", "Going",
]
_TITLES = frozenset(fold(w) for w in ["dr", "mr", "mrs", "ms", "miss", "prof", "eng", "sir", "د", "الدكتور", "الدكتورة",
    "دكتور", "دكتورة", "الأستاذ", "الأستاذة", "أستاذ", "أستاذة", "استاذ", "استاذة", "المهندس", "المهندسة", "م", "السيد", "السيدة",
    "الآنسة", "الحاج", "الحاجة", "الشيخ"])
_GREETING_WORDS = frozenset(fold(w) for w in _GREETINGS)
# "على" (on) and "علي" (Ali) fold to the same key: in a name, only the spelling with ى is the word "on"
_NAME_STOP = _STOP - {fold("على")}
_NAME_REJECT = _NAME_STOP | frozenset(fold(w) for w in _GREETINGS + _NOT_NAMES) | fields.JOBS_FOLDED

_PRE = r"(?<!\w)و?"  # an Arabic trigger may carry a leading "and" (وعمري)
_FEMININE = re.compile(_PRE + any_of(_FEMININE_HINTS) + r"(?!\w)", re.I)


def _ar(key: str, after: str = "") -> str:
    return _PRE + any_of(_AR[key]) + r"(?!\w)" + after


# ------------------------------------------------------------------ patterns
_AGE = [
    re.compile(_ar("age", r"\s?:?\s?(?:هو\s|هي\s)?(\d{1,3})(?!\d)"), re.I),
    re.compile(r"\b(\d{1,3})[\s-]?(?:years?|yrs?)[\s-]?old\b", re.I),
    re.compile(r"\b(\d{1,3})\s?y/?o\b", re.I),
    re.compile(r"\bage[ds]?\s?:?\s?(?:is\s|of\s)?(\d{1,3})\b", re.I),
    re.compile(r"\b(?:i'?m|i am|he'?s|she'?s|he is|she is|is)\s(\d{1,3})\b(?=\s?(?:years?\b|yrs?\b|y/?o\b|$|[,.;،]|and\b|و))", re.I),
    re.compile(r"(?<![\d\w])(\d{1,3})\s?(?:سنة|سنه|سنين|سنوات|عام|عاما|عامًا)(?!\w)"),
    re.compile(r"(?<=\S)\s?\((\d{1,3})(?:\s?(?:years?|yrs?|y/?o|سنة|سنه))?\)", re.I),  # "Emily Chen (41)"
]
_AGE_NOT_BEFORE = re.compile(r"(?:خبرة|خبره|منذ|من|لمدة|مدة|قبل|بعد|كل|أكثر|اكثر|خلال|حوالي)\s?$")
_BIRTH = [
    re.compile(_ar("birth", r"(?:\s(?:في|فى|سنة|سنه|عام|بتاريخ|يوم|بسنة|بعام))?\s?:?"), re.I),
    re.compile(r"\b(?:born(?:\s(?:on|in))?|date of birth|birth ?date|d\.?o\.?b\.?|birthday(?:\s(?:is|on))?)\s?:?", re.I),
]
_NAME = [
    re.compile(_ar("name", r"(?:\s(?:هو|هي))?\s?:?\s?"), re.I),
    re.compile(r"\b(?:my name is|my name's|name is|i am called|i'?m called)\s", re.I),
]
_NAME_CAPS = re.compile(  # "I'm John", "He is Michael Brown", "call me Sam": a capital letter is required
    r"\b(?:I'?m|I am|i'm|i am|Im|[Hh]e is|[Ss]he is|[Hh]e's|[Ss]he's|[Tt]his is|[Mm]eet|[Cc]all me|"
    r"[Tt]hey call me)\s(?=[A-Z][a-z])"
)
_ANA = re.compile(r"(?<!\w)و?(أنا|انا|هو|هي)\s(?!من\s)")  # "أنا أحمد" (a name) or "أنا مهندس" (a job)
_JOB = [
    re.compile(_ar("job", r"(?:\s(?:هو|هي|كـ|في مجال|بمجال|في|فى|بوظيفة|بوظيفه))?\s?:?\s?"), re.I),
    re.compile(r"\b(?:i work as|works as|working as|work as|i'?m working as|employed as|job is|occupation is|profession is)\s(?:an?\s|the\s)?", re.I),
]
_JOB_A = re.compile(r"\b(?:i'?m|i am|he'?s|she'?s|he is|she is)\s(?:an?\s)", re.I)  # "I'm a teacher" if it reads like a job
_HOBBIES = [
    re.compile(_ar("hobbies", r"(?:\s(?:هي|هو))?\s?:?\s?"), re.I),
    re.compile(
        r"\b(?:my hobbies (?:are|include)|my hobby is|hobbies (?:are|include)|i (?:really )?(?:like|love|enjoy)|"
        r"(?:he|she|and|also) (?:really )?(?:likes|loves|enjoys)|(?<=[,،] )(?:likes|loves|enjoys)|in (?:my|his|her) (?:free|spare) time,? (?:i|he|she)"
        r"(?: (?:like|likes|love|loves|enjoy|enjoys))?)\s",
        re.I,
    ),
]
_CITY = [
    re.compile(_ar("city", r"(?:\s(?:في|فى|حاليا|حالياً))?\s?"), re.I),
    re.compile(r"(?<!\w)(?:أنا|انا|هو|هي|أصلي|اصلي|أصله|اصله|أصلها|اصلها)\s(?:من|مِن)\s"),
    re.compile(r"\b(?:i live in|i'?m living in|lives in|living in|based in|i'?m from|i am from|he'?s from|she'?s from|"
               r"he is from|she is from|comes from|come from|resides in|reside in)\s(?:the\s)?", re.I),
]
_NATIONALITY = [re.compile(_ar("nationality", r"\s?:?\s?"), re.I), re.compile(r"\bnationality is\s", re.I)]
_EDUCATION = [
    re.compile(_ar("education", r"(?:\s(?:من|في|فى|هو|هي))?\s?"), re.I),
    re.compile(r"\b(?:graduated (?:in|from|with)|studied|studying|i study|majoring in|major in|degree in|"
               r"bachelor'?s?(?: degree)? in|master'?s?(?: degree)? in|phd in)\s(?:an?\s|the\s)?", re.I),
]
_EMAIL = re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,6}")
_PHONE = re.compile(r"(?<![\w+])(\+?\d[\d \-().]{5,18}\d)(?![\w])")
_DATE_LIKE = re.compile(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}")
_CITY_B = ("بيروت", "بغداد", "بنغازي", "بيت", "بريطانيا", "بلجيكا", "برلين", "باريس", "بكين", "بورسعيد", "بنها",
           "بعلبك", "باكستان", "بلغاريا", "بولندا", "بنما", "بوسطن", "بورصة", "بيرزيت", "بانكوك")


# ------------------------------------------------------------------ taking words after a trigger
def _take(rest: str, stop: frozenset[str], max_words: int, end: re.Pattern[str] = _CLAUSE_END) -> str:
    """Words after a trigger, up to punctuation, a stop word, a number or ``max_words``."""
    if m := end.search(rest):
        rest = rest[: m.start()]
    words: list[str] = []
    for word in rest.split():
        folded = fold(word.strip(_TRIM))
        if not folded or word == "على" or folded in stop or (folded[0] == "و" and len(folded) > 2 and folded[1:] in stop):
            break
        if any(ch.isdigit() for ch in word):
            break
        words.append(word)
        if len(words) == max_words:
            break
    return " ".join(words).strip(_TRIM)


def _valid_name(text: str, need_capitals: bool) -> str | None:
    words = text.split()
    if not 1 <= len(words) <= 4 or len(text) > 60:
        return None
    if len(words) == 1 and len(words[0]) < 2:  # "E" left over from "E-mail" is not a name
        return None
    for word in words:
        folded = fold(word)
        if folded in _NAME_REJECT or word == "على" or any(ch.isdigit() for ch in word) or len(folded) < 2 and not has_latin(word):
            return None
        if need_capitals and has_latin(word) and not word[0].isupper():
            return None
    if need_capitals and fold(words[0]).startswith("ال") and len(words) == 1:
        return None  # a guessed one-word Arabic "name" with ال is almost always a noun ("التعلم")
    return tidy_name(text)


def _strip_ka(phrase: str) -> str:
    """ "كمهندس" -> "مهندس", "كالمعلم" -> "المعلم" (Arabic "as a"); "كاتب" stays."""
    words = phrase.split()
    if words and words[0].startswith("ك") and len(words[0]) > 4 and (words[0][1] == "م" or words[0][1:3] == "ال"):
        words[0] = words[0][1:]
    return " ".join(words)


def _strip_b(phrase: str) -> str:
    """ "بعمان" -> "عمان" (Arabic "in"), unless the place itself starts with ب (بيروت)."""
    words = phrase.split()
    if words and words[0].startswith("ب") and len(words[0]) > 3 and not words[0].startswith(_CITY_B):
        words[0] = words[0][1:]
    return " ".join(words)


# ------------------------------------------------------------------ free text
@dataclass
class _Found:
    values: dict[str, fields.Parsed] = field(default_factory=dict)
    first_hit: int | None = None  # where the earliest trigger starts: text before it may be a name

    def put(self, key: str, parsed: fields.Parsed | None, at: int) -> None:
        if parsed is None or key in self.values:
            return
        self.values[key] = parsed
        self.first_hit = at if self.first_hit is None else min(self.first_hit, at)


def _search_all(patterns: list[re.Pattern[str]], text: str, take: Callable[[re.Match[str]], fields.Parsed | None],
                found: _Found, key: str) -> None:
    for pattern in patterns:
        for tries, m in enumerate(pattern.finditer(text)):
            if tries == 20:  # bounded work even on a line full of trigger words
                break
            parsed = take(m)
            if parsed is not None:
                found.put(key, parsed, m.start())
                return


def _free(text: str) -> _Found:
    """Every field a sentence gives away. The first value for a field wins."""
    found = _Found()

    def after(m: re.Match[str]) -> str:
        return text[m.end():]

    # name
    _search_all(_NAME, text, lambda m: _as_name(_take(after(m), _NAME_STOP, 4), False), found, "name")
    _search_all([_NAME_CAPS], text, lambda m: _as_name(_take(after(m), _STOP, 4), True), found, "name")

    # age
    def age(m: re.Match[str]) -> fields.Parsed | None:
        if _AGE_NOT_BEFORE.search(text[max(0, m.start() - 12): m.start()]):
            return None
        value = int(m[1])
        return fields.Parsed(value) if 0 < value <= 120 else None

    # "Ali (45) and Omar is 41": the age that comes first is the one of the person the text starts with
    ages = [(m.start(), parsed) for pattern in _AGE for m in islice(pattern.finditer(text), 20) if (parsed := age(m))]
    if ages:
        at, first = min(ages, key=lambda hit: hit[0])
        found.put("age", first, at)

    # birth date (within the same sentence)
    def birth(m: re.Match[str]) -> fields.Parsed | None:
        rest = after(m)
        if end := _SENTENCE_END.search(rest):
            rest = rest[: end.start()]
        when = parse_date(rest[:40])
        return fields.Parsed(when) if when else None

    _search_all(_BIRTH, text, birth, found, "birth_date")

    # marital status
    if m := fields.MARITAL_RE.search(text):
        status = marital_of(m[0])
        if status:
            found.put("marital_status", fields.Parsed(status[0], feminine=status[1]), m.start())

    # job
    _search_all(_JOB, text, lambda m: _phrase(_strip_ka(_take(after(m), _STOP, 4))), found, "job")
    _search_all([_JOB_A], text, lambda m: _job_only(_take(after(m), _STOP, 4)), found, "job")

    # "أنا أحمد" is a name, "أنا مهندس" a job
    for m in _ANA.finditer(text):
        phrase = _take(after(m), _NAME_STOP, 4)
        if not phrase:
            continue
        if looks_like_job(phrase.split()[0]) or looks_like_job(phrase):
            found.put("job", fields.Parsed(phrase), m.start())
        elif m[1] in ("أنا", "انا") and (name := _valid_name(phrase, need_capitals=True)):
            found.put("name", fields.Parsed(name), m.start())  # only "I am ...": "هو ..." is too often not a name
        break

    if "job" not in found.values and found.values.keys() & _ABOUT_A_PERSON:
        _bare_job(text, found)

    # hobbies
    def hobbies(m: re.Match[str]) -> fields.Parsed | None:
        items = split_list(_strip_b(_take(after(m), _LIST_STOP, 20, _SENTENCE_END)))
        items = [re.sub(r"^to\s(?=\w)", "", item, flags=re.I) for item in items]  # "I like to read" -> "read"
        return fields.Parsed(items) if items else None

    _search_all(_HOBBIES, text, hobbies, found, "hobbies")

    # where they live, nationality, education
    _search_all(_CITY, text, lambda m: _phrase(_strip_b(_take(after(m), _STOP, 3))), found, "city")
    if "city" in found.values and place_kind(str(found.values["city"].value)) == "country":  # "أنا من الأردن"
        found.values.setdefault("country", found.values.pop("city"))
    _known_place(text, found)
    _search_all(_NATIONALITY, text, lambda m: _phrase(_take(after(m), _STOP, 2)), found, "nationality")
    _search_all(_EDUCATION, text, lambda m: _phrase(_take(after(m), _STOP - {fold("في"), "in"}, 6)), found, "education")

    # contact details anywhere
    if m := _EMAIL.search(text):
        found.put("email", fields.Parsed(m[0].lower()), m.start())
    for m in _PHONE.finditer(text):
        if parsed := _as_phone(m[1]):
            found.put("phone", parsed, m.start())
            break

    if found.values and _FEMININE.search(text):
        found.values.setdefault("_feminine", fields.Parsed(True))
    return found


# Words after which a job is someone else's: "زوجها مهندس", "أبوها طبيب", "مع مدير".
_RELATIVES = frozenset(fold(w) for w in (
    "زوج", "زوجها", "زوجته", "زوجي", "زوجتي", "أبو", "ابو", "أبوه", "ابوه", "أبوها", "ابوها", "أبي", "ابي", "والد",
    "والده", "والدها", "والدي", "أم", "ام", "أمه", "امه", "أمها", "امها", "أمي", "امي", "والدة", "والدته", "والدتها",
    "والدتي", "أخو", "اخو", "أخوه", "اخوه", "أخوها", "اخوها", "أخي", "اخي", "أخت", "اخت", "أخته", "اخته", "أختها",
    "اختها", "أختي", "اختي", "ابن", "ابنه", "ابنها", "ابني", "بنت", "بنته", "بنتها", "بنتي", "ابنة", "ابنته", "ابنتها",
    "صديق", "صديقه", "صديقها", "صديقي", "صديقة", "صديقته", "صديقتها", "صديقتي", "خطيب", "خطيبها", "خطيبة",
    "خطيبته", "مع", "عند", "عم", "عمه", "عمها", "خال", "خاله", "خالها", "جد", "جده", "جدها", "جار", "جاره", "جارها",
))
_WORD = re.compile(r"[\u0621-\u064A\u0640]+")
# A bare job word is only taken when the sentence is already about someone ("خالد مهندس عمره 30"),
# never on its own ("الطالب طالب بحقوقه").
_ABOUT_A_PERSON = frozenset({"name", "age", "birth_date", "marital_status"})


def _bare_job(text: str, found: _Found) -> None:
    """ "خالد مهندس عمره 30", "لينا 25 سنة معلمة من السلط": an Arabic job word standing alone in the
    sentence, with no "بشتغل" or comma to point at it. Only words on the job list count, as written
    (not "المدير"), and never right after a relative ("زوجها مهندس") or "مع"."""
    words = list(_WORD.finditer(text))
    for index, m in enumerate(words[:40]):
        word = fold(m[0])
        two = f"{word} {fold(words[index + 1][0])}" if index + 1 < len(words) else ""
        job = two if two in fields.JOBS_FOLDED else word if word in fields.JOBS_FOLDED else ""
        if not job:
            continue
        before = fold(words[index - 1][0]) if index else ""
        if before in _RELATIVES or before.removeprefix("و") in _RELATIVES:
            continue
        end = words[index + 1].end() if job == two else m.end()
        found.put("job", fields.Parsed(text[m.start(): end]), m.start())
        return


_PLACE_AFTER = re.compile(r"(?<!\w)(?:from|in|من|مِن|في|فى)\s(?=\S)", re.I)


def _known_place(text: str, found: _Found) -> None:
    """ "من الرياض", "ساكنة بعمّان", "a developer from Pune", "a teacher in Lyon": a well-known place after
    "from / in". Only places on the list count, so "from home" or "in Marketing" are never taken for a city."""
    for tries, m in enumerate(_PLACE_AFTER.finditer(text)):
        if tries == 30 or ("city" in found.values and "country" in found.values):
            return
        words = [w.strip(_TRIM) for w in text[m.end():].split()[:3]]
        for size in (3, 2, 1):
            phrase = " ".join(words[:size])
            if len(words) >= size and (kind := place_kind(phrase)):
                found.put(kind, fields.Parsed(phrase), m.start())
                break


# ------------------------------------------------------------------ relatives
# "... and his brother Omar is 41", "وأخوه خالد عمره 20": what follows is about someone else.
_KIN = {
    "male": ("brother", "son", "husband", "father", "dad", "grandfather", "grandson", "uncle", "nephew", "boyfriend"),
    "female": ("sister", "daughter", "wife", "mother", "mom", "mum", "grandmother", "granddaughter", "aunt", "niece",
               "girlfriend"),
    "": ("friend", "cousin", "colleague", "neighbour", "neighbor", "partner", "roommate", "child", "boss", "manager"),
}
_KIN_GENDER = {word: gender for gender, words in _KIN.items() for word in words}
_KIN_EN = re.compile(
    r"(?:[,;]?\s?\b(?:and|but|while)\s)?\b(?P<whose>my|his|her)\s(?:[a-z]+\s){0,2}?(?P<kin>" + "|".join(_KIN_GENDER) + r")\b,?\s",
    re.I)
_CAPITALS = r"[A-Z][\w'’\-]*(?:\s[A-Z][\w'’\-]*){0,2}"
_KIN_NAMED = re.compile(  # "Omar is 41", "Omar, 41", "Omar (41)", "Omar, who is 41": the details are Omar's
    _CAPITALS + r"(?=\s(?:is|was|works|aged|studies)\b|\s?,\s?(?:(?:who\s)?is\s|aged\s)?\d|\s?\(\d)")
_KIN_UNNAMED = re.compile(r"(?:is|was|works|aged|studies)\b|\d")
_PRONOUN = {"he": "male", "he's": "male", "his": "male", "she": "female", "she's": "female", "her": "female",
            "i": "me", "i'm": "me", "my": "me"}
_OWNER = {"his": "male", "her": "female", "my": "me"}
_STOP_HERE = re.compile(r"[.!?؟](?=\s|$)")
_KIN_AR = re.compile(r"(?<!\w)و?" + any_of([
    "زوجها", "زوجته", "زوجي", "زوجتي", "أبوه", "أبوها", "أبي", "والده", "والدها", "والدي", "أمه", "أمها", "أمي", "والدته",
    "والدتها", "والدتي", "أخوه", "أخوها", "أخي", "أخوي", "أخته", "أختها", "أختي", "ابنه", "ابنها", "ابني", "بنته", "بنتها",
    "بنتي", "ابنته", "ابنتها", "ابنتي", "صديقه", "صديقها", "صديقي", "صديقته", "صديقتها", "صديقتي", "خطيبها", "خطيبته",
    "خطيبي", "خطيبتي"]) + r"\s")
_KIN_AR_END = re.compile(  # where a clause about an Arabic relative stops: "وهو ...", a comma, "ساكن ..."
    r"[.!?؟](?=\s|$)|\s?[,،؛;]|\s(?=و(?:هو|هي|أنا|انا)\s)|\s(?=" + any_of(_AR["city"] + ["من"]) + r"\s)")
_PERSONAL = frozenset({"age", "birth_date", "job", "marital_status", "phone", "email"})


@dataclass
class _Kin:
    main: str  # the text without the relative
    theirs: str  # the relative's own text, "" when they have no name
    rest: str  # sentences after it that start with someone new


def _describes(text: str) -> bool:
    """Whether the text gives a personal detail, in a sentence or as a comma list."""
    found = _free(text)
    _segments(text, found)
    return bool(found.values.keys() & _PERSONAL)


def _relative(text: str) -> _Kin | None:
    """Take the first relative with details of their own out of a text about someone else."""
    for m in islice(_KIN_EN.finditer(text), 20):
        rest = text[m.end():]
        named = _KIN_NAMED.match(rest)
        if not named and not _KIN_UNNAMED.match(rest):
            continue  # "I live with my brother Omar": nothing said about Omar
        owner, theirs = _OWNER[m["whose"].lower()], _KIN_GENDER[m["kin"].lower()]
        stop = _STOP_HERE.search(rest)
        end = stop.end() if stop else len(rest)
        with_them = re.search(r"\bwith\s?$", text[: m.start()], re.I)
        for cut in re.finditer(r"[,;]?\s(?:(?:and|but|while)\s)?(?=([a-z']+)\b)", rest[:end], re.I):
            said_by = _PRONOUN.get(cut[1].lower())
            back = said_by == owner and (owner != theirs or not named)  # "my father is 60 and I am 30"
            if cut.start() and (back or (with_them and named and cut.start() >= named.end() and " and " in cut[0])):
                end = cut.start()
                break
        clause, after = rest[:end], rest[end:]
        if not _describes(clause):
            continue
        before = text[: m.start()]
        if with_them:
            before = re.sub(r"\s(?:lives?|living|is|am)\s?$", "", before[: with_them.start()], flags=re.I)
        main, extra, others = [before.rstrip(" ,;")], [], ""
        if stop and end == stop.end():
            sentences = _SENTENCES.split(after.strip(), maxsplit=50) if after.strip() else []
            for n, sentence in enumerate(sentences):
                if _about_someone(sentence):
                    others = " ".join(sentences[n:])
                    break
                said_by = _PRONOUN.get(sentence.split()[0].lower().strip(","))
                (extra if said_by == theirs and theirs != owner and not _KIN_EN.match(sentence) else main).append(sentence)
            if main[0] and len(main) > 1:
                main[0] += "."
        else:
            main.append(after.strip(" ,;"))
        return _Kin(" ".join(p for p in main if p).strip(), " ".join([clause, *extra]) if named else "", others)

    for m in islice(_KIN_AR.finditer(text), 20):
        rest = text[m.end():]
        words = [w.strip(_TRIM) for w in rest.split()[:3]]
        name = next((n for size in (3, 2, 1) if len(words) >= size and rest.startswith(" ".join(words[:size]))
                     and (n := _valid_name(" ".join(words[:size]), need_capitals=True))), None)
        stop = _STOP_HERE.search(rest)
        limit = stop.end() if stop else len(rest)
        end = limit
        listed = name and rest[len(name):].lstrip().startswith((",", "،", "("))  # "أخوه خالد، 20، طالب": all of it is his
        for cut in _KIN_AR_END.finditer(rest[:limit]):
            if cut.start() and _describes(rest[: cut.start()]) and not (listed and cut[0].strip() in (",", "،")) and not (
                    name and not cut[0].strip() and not rest[cut.end():].startswith("و")):  # "خالد عمره 20 من اربد"
                end = cut.start()
                break
        clause = rest[:end]
        if not _describes(clause) or (name and not _describes(clause[len(name):])):
            continue
        main = f"{text[: m.start()].rstrip(' ،,')} {rest[end:].strip()}".strip()
        return _Kin(main, clause if name else "", "")
    return None


# ------------------------------------------------------------------ one value per line, with no labels
def _bare_kind(text: str) -> str | None:
    """The kind of a line that is nothing but a value: "41", "Zarqa", "teacher", "a@b.com"."""
    text = text.strip(_TRIM)
    if not text or len(text) > 60 or len(text.split()) > 5:
        return None
    if m := re.fullmatch(r"(\d{1,3})(?:\s?(?:years?(?:\sold)?|yrs?|y/?o|سنة|سنه|عام))?", text, re.I):
        return "age" if 0 < int(m[1]) <= 120 else None
    if _EMAIL.fullmatch(text):
        return "email"
    if re.fullmatch(r"\+?[\d \-().]{7,20}", text) and _as_phone(text):
        return "phone"
    if (_DATE_LIKE.fullmatch(text) or re.search(r"\d{4}", text)) and parse_date(text):
        return "birth_date"
    if fold(text) in ("ذكر", "انثي", "male", "female"):
        return "gender"
    if fields.MARITAL_RE.fullmatch(text):
        return "marital_status"
    return place_kind(text) or ("job" if _job_line(text) else None)


def _bare_kinds(line: str) -> set[str] | None:
    """The kinds on a line made only of bare values ("Amman, Jordan | 079..."), or None."""
    parts = [part for part in _PARTS.split(line, maxsplit=_MAX_PARTS) if part.strip()]
    kinds = [_bare_kind(part) or _place_in_list(part, before) for before, part in zip(["", *parts], parts, strict=False)]
    return {k for k in kinds if k} if kinds and all(kinds) else None


def _join_bare_lines(block: list[str]) -> list[str]:
    """ "Omar Haddad / 41 / Zarqa", one under the other: put each person on one line, as a comma list.

    Only when the whole paragraph has that shape and each name has a phone, an e-mail, or two kinds of details
    under it, so a price list ("Tea / 2 / Coffee / 3") is not taken for people."""
    if len(block) < 2:
        return block
    groups: list[tuple[list[str], set[str]]] = []
    for raw in block:
        line = _BULLET.sub("", raw, count=1).strip() if not raw[:1].isdigit() else raw.strip()
        if kinds := _bare_kinds(line):
            if not groups:
                return block
            groups[-1][0].append(line)
            groups[-1][1].update(kinds)
        elif _valid_name(line.strip(_TRIM), need_capitals=True):
            groups.append(([line], set()))
        else:
            return block
    for _, kinds in groups:
        if not kinds & {"phone", "email"} and (len(kinds) < 2 or not kinds & {"age", "birth_date"}):
            return block
    return [", ".join(lines) for lines, _ in groups]


def _job_line(line: str) -> bool:
    """A line that is only a job: "طالب جامعي", "مهندس برمجيات", "software engineer". In Arabic it starts with
    the job word itself, so "عندي سؤال عن العامل" and "الطالب طالب بحقوقه" are not one."""
    if has_latin(line):
        # "Peter Fischer" ends like "teacher": a line of capitalised words needs a word from the job list
        return looks_like_job(line) if not line.istitle() and not line.isupper() else any(
            fold(w) in fields.JOBS_FOLDED for w in [line, *line.split()])
    words = fold(line).split()
    return bool(words) and (fold(line) in fields.JOBS_FOLDED or words[0] in fields.JOBS_FOLDED)


def _as_name(phrase: str, need_capitals: bool) -> fields.Parsed | None:
    name = _valid_name(phrase, need_capitals)
    return fields.Parsed(name) if name else None


def _phrase(phrase: str) -> fields.Parsed | None:
    phrase = phrase.strip(_TRIM)
    return fields.Parsed(phrase) if phrase else None


def _job_only(phrase: str) -> fields.Parsed | None:
    return fields.Parsed(phrase) if phrase and looks_like_job(phrase) else None


def _as_phone(candidate: str) -> fields.Parsed | None:
    candidate = candidate.strip()
    if _DATE_LIKE.fullmatch(candidate):
        return None
    digits = re.sub(r"\D", "", candidate)
    if len(digits) > 15 or len(digits) < 7:
        return None
    if len(digits) < 9 and not candidate.startswith(("+", "0")):
        return None
    return normalize("phone", candidate)


_MAX_PARTS = 24  # a line with more pieces than this is a list or a table row, not one description


def _place_in_list(part: str, before: str) -> str | None:
    """Jordan is a first name too, so in a list it is only the country right after a city: "Amman, Jordan"."""
    return "country" if fold(part) == "jordan" and place_kind(before) == "city" else place_kind(part)


def _segments(line: str, found: _Found) -> None:
    """ "أحمد، 25، مهندس، متزوج": short comma-separated parts that are a value on their own."""
    parts = [p.strip(_TRIM) for p in _PARTS.split(line, maxsplit=_MAX_PARTS)][:_MAX_PARTS]
    parts = [re.sub(r"^(?:و|and\s)", "", p) if len(p) > 3 else p for p in parts]
    if len([p for p in parts if p]) < 2:
        return
    for position, part in enumerate(parts):
        part = re.split(r"[.!?؟]\s", part, maxsplit=1)[0].strip(_TRIM)  # "a developer from Pune. Single." -> first sentence
        part = re.sub(r"^(?:is|was|works as|working as)\s(?=an?\s)", "", part, flags=re.I)  # "Mona, 33, is a doctor"
        part = re.sub(r"^(?:an?|the)\s", "", part, flags=re.I)  # "a software developer" -> "software developer"
        if not part:
            continue
        folded = fold(part)
        if re.fullmatch(r"\d{1,3}", part) and 0 < int(part) <= 120:
            found.put("age", fields.Parsed(int(part)), len(line))
        elif len(part) <= 30 and (_DATE_LIKE.fullmatch(part) or re.fullmatch(r"(?:19|20)\d{2}", part) or
                                  (re.search(r"\d{4}", part) and re.search(r"[^\W\d_]{3,}", part))):
            if when := parse_date(part):
                found.put("birth_date", fields.Parsed(when), len(line))
        elif folded in ("ذكر", "انثي", "male", "female"):
            found.put("gender", normalize("gender", part), len(line))
        elif len(part.split()) <= 3 and (status := marital_of(part)):
            found.put("marital_status", fields.Parsed(status[0], feminine=status[1]), len(line))
        elif kind := _place_in_list(part, parts[position - 1] if position else ""):  # "Emily Chen (41), dentist, married, Boston"
            found.put(kind, fields.Parsed(part), len(line))
        else:
            job = re.split(r"\s(?:from|in|at|based in|من|في|فى)\s", part, maxsplit=1, flags=re.I)[0]  # "developer from Pune"
            is_name = position == 0 and (job.istitle() or job.isupper()) and not _job_line(job)  # "Rami Nasser" ends like "teacher"
            if len(job.split()) <= 4 and looks_like_job(job) and not is_name and fold(job) not in _STOP:
                found.put("job", fields.Parsed(job), len(line))


def _name_at_start(line: str, found: _Found) -> None:
    """ "سارة عمرها 30 سنة" / "John Smith, 30, teacher": the words before the first clue are the name."""
    if "name" in found.values or not found.values:
        return
    cut = len(line)
    if found.first_hit is not None:
        cut = found.first_hit
    if m := re.search(r"[,،(:\-–—]|\s(?:is|was|هو|هي)\s", line[:cut]):
        cut = m.start()
    words = line[:cut].strip(_TRIM).split()
    # "الطالبة رزان أحمد", "المهندس سامي", "Dr. Ali": a title or job in front of the name
    while len(words) > 1 and (fold(words[0].strip(".")) in _TITLES | _GREETING_WORDS or (
            fold(words[0]).removeprefix("ال") in fields.JOBS_FOLDED)):  # on the list: "Peter" only ends like a job
        title = words.pop(0)
        if fold(title.strip(".")) not in _TITLES | _GREETING_WORDS:
            found.put("job", fields.Parsed(title.removeprefix("ال")), 0)
    while len(words) > 1 and fields.match_label(words[0]) == "name":  # "الاسم خالد حسن العمر 33"
        words.pop(0)
    while len(words) > 1 and fold(words[-1]) in ("and", "who", "و"):  # "Lina and works as a chef"
        words.pop()
    if name := _valid_name(" ".join(words), need_capitals=True):
        places = [fold(str(found.values[k].value)) for k in ("city", "country") if k in found.values]
        if fold(name) not in places:  # "Amman, Jordan | 079...": the place is not the person
            found.values["name"] = fields.Parsed(name)


# ------------------------------------------------------------------ labelled lines
def _custom_label(label: str) -> str | None:
    label = " ".join(label.strip(_TRIM).split())
    if not label or len(label) > 30 or len(label.split()) > 4 or any(ch.isdigit() for ch in label):
        return None
    if fold(label) in _NOT_LABELS or not re.search(r"[^\W\d_]", label):
        return None
    return label


def _someone_elses(label: str, inside: set[str]) -> bool:
    """ "Emergency phone: 079..." and "Work email: ..." are details of their own: read as this person's
    phone they would be dropped, or start a new person, as soon as there is a "Phone:" line too."""
    return inside <= {"phone", "email"} and any(
        fields.match_label(word) in ("phone", "email") for word in label.split())


# "Contact: Rami Nasser - 079...": a heading in front of someone's details, not their name
_HEADING = re.compile(r"^" + any_of([
    "contact", "contact person", "contact info", "contact details", "attn", "attention", "customer", "client", "employee",
    "candidate", "applicant", "student", "patient", "guest", "member", "participant", "person", "details", "info",
    "جهة الاتصال", "للتواصل", "للاتصال", "التواصل", "الموظف", "الموظفة", "العميل", "العميلة", "الزبون", "المريض", "المريضة",
    "الطالب", "الطالبة", "المتقدم", "المتقدمة", "المشترك", "المشتركة", "بيانات", "معلومات"]) + r"\s?[:：]\s?", re.I)


def _without_heading(line: str) -> str:
    rest = _HEADING.sub("", line, count=1)
    return rest if rest != line and _describes(rest) else line


def _pieces(line: str) -> list[str]:
    out: list[str] = []
    for piece in _SPLIT_PAIRS.split(line):
        colon = re.search(r"[:：]", piece)
        out += [piece[: colon.end()] + part if n == 0 else part
                for n, part in enumerate(_NEXT_LABEL.split(piece[colon.end():]))] if colon else [piece]
    return out


def _items(line: str) -> list[tuple[str | None, str]]:
    """Split a line into (field key or custom label, value) pairs, and (None, text) for free text."""
    out: list[tuple[str | None, str]] = []
    for piece in _pieces(line):
        if m := _PAIR.match(piece):
            key = fields.match_label(m[1])
            if key is None and (custom := _custom_label(m[1])) and (
                    not (inside := _free(m[2]).values) or _someone_elses(custom, set(inside))):
                key = custom
            if key is not None and not m[2].startswith("//"):
                value, rest = m[2].strip(), ""
                if key in _ONE_WORD_FIELDS and (cut := re.search(r"\s?[,،;؛]\s?", value)):
                    value, rest = value[: cut.start()], value[cut.end():]  # "Email: a@b.com, phone +34 ..."
                out.append((key, value))
                if rest.strip():
                    out.append((None, rest))
                continue
        if (m := _DASH_PAIR.match(piece)) and (key := fields.match_label(m[1])):
            out.append((key, m[2].strip()))
            continue
        out.append((None, piece))
    return out


def _parse(key: str, value: str) -> fields.Parsed | None:
    return normalize(key, value) if key in fields.BY_KEY else (fields.Parsed(value[:500]) if value.strip() else None)


# ------------------------------------------------------------------ putting people together
_IDENTITY = frozenset({"age", "birth_date", "phone", "email"})  # one person has one of each
_DETAILS = frozenset({"job", "city", "marital_status", "gender", "nationality"})


@dataclass
class _Builder:
    people: list[Person] = field(default_factory=list)
    current: Person = field(default_factory=Person)
    lines: list[str] = field(default_factory=list)
    pending: str | None = None  # a label written alone on its line: its value is on the next line(s)
    relatives: list[Person] = field(default_factory=list)  # named in the current person's text: rows right after them
    side: set[int] = field(default_factory=set)  # the id() of every relative's row

    def flush(self) -> None:
        if self.current.values:
            self.current.source = "\n".join(self.lines)[:2000]
            self.people.append(self.current)
        self.people += self.relatives
        self.current, self.lines, self.pending, self.relatives = Person(), [], None, []

    def _relative_row(self, text: str, relatives: int, place: int) -> None:
        theirs = _Builder()
        theirs.line(text, relatives)
        theirs.flush()
        self.relatives[place:place] = theirs.people  # in the order the text names them
        self.side |= {id(p) for p in theirs.people} | theirs.side

    def set(self, key: str, parsed: fields.Parsed, overwrite: bool = True) -> None:
        person = self.current
        if key == "_feminine":
            person.feminine = True
            return
        if key in MULTI and person.has(key):
            old = person.values[key]
            new = parsed.value
            if isinstance(old, list) and isinstance(new, list):
                person.values[key] = old + [v for v in new if v not in old]
            elif isinstance(old, str) and isinstance(new, str):
                person.values[key] = f"{old}; {new}"
            return
        if person.has(key) and not overwrite:
            if key in _IDENTITY and person.values[key] != parsed.value:  # never drop one without saying so
                person.issues.setdefault(key, f"The text also says {parsed.value}")
            return
        person.values[key] = parsed.value
        if parsed.issue:
            person.issues[key] = parsed.issue
        if parsed.feminine or (key == "gender" and parsed.value == "female"):
            person.feminine = True

    def line(self, raw: str, relatives: int = 12) -> None:
        """Read one line. relatives: how many "his brother Omar is 41" to look for, so no line can take long."""
        line = _without_heading(_BULLET.sub("", raw, count=1).strip())
        if not line:
            return
        if relatives and _items(line)[0][0] is None and (kin := _relative(line)):  # not inside "Notes: his brother is 41"
            before, place = len(self.people), len(self.relatives)
            if kin.main:
                self.line(kin.main, relatives - 1)
            if kin.theirs:
                self._relative_row(kin.theirs, relatives - 1, place if len(self.people) == before else 0)
            if kin.main and len(self.people) == before and self.lines:
                self.lines[-1] = raw  # the row shows the text as it was written
            if kin.rest:
                self.line(kin.rest, relatives - 1)
            return
        sentences = [line] if _PAIR.match(line) else _SENTENCES.split(line, maxsplit=200)
        for n, sentence in enumerate(sentences[1:], start=1):
            if _about_someone(sentence):  # "Tom is 40. Anna is 35 and works as a nurse.": a line for each of them
                self.line(" ".join(sentences[:n]), relatives)
                self.line(" ".join(sentences[n:]), relatives)
                return
        items = _items(line)
        labelled = [(k, v) for k, v in items if k is not None]
        free_text = " ".join(v for k, v in items if k is None)
        found = _free(free_text) if free_text else _Found()
        if free_text:
            _segments(free_text, found)  # "...، معلمة، مطلقة، هواياتي: ..." has comma parts beside its label
        if free_text and items[0][0] is None and not any(k == "name" for k, _ in labelled):
            _name_at_start(items[0][1], found)  # the line starts with free text: "Maria Lopez is 27 ... Email: ..."
        if free_text and not labelled:
            short = free_text.strip(_TRIM)
            if not found.values and not self.pending and len(short.split()) <= 4 and _job_line(short):
                found.put("job", fields.Parsed(short), 0)  # a job written alone on its line: "طالب جامعي"

        # A value on the line after its label ("الهوايات:" then "- القراءة").
        if self.pending and not labelled and not (set(found.values) - {"_feminine"}):
            self._continue_pending(line)
            self.lines.append(raw)
            return

        # A field this person already has means the line is about the next person.
        repeats = any(self.current.has(k) for k, v in labelled if k not in MULTI and v)
        if "name" in found.values and self.current.has("name"):
            repeats = not _same_name(str(found.values["name"].value), str(self.current.values["name"])) or (
                self._someone_else(found))
        elif "name" not in found.values and not labelled and not self.current.has("name"):
            clash = self._clashes(found)  # "25, doctor" and then "30, teacher": two people nobody named
            repeats = len(clash) > 1 and bool(clash & _IDENTITY)
        if repeats:
            self.flush()

        self.pending = None
        for key, value in labelled:
            if not value:
                self.pending = key
                continue
            if parsed := _parse(key, value):
                self.set(key, parsed)
        for key, parsed in found.values.items():
            self.set(key, parsed, overwrite=False)
        self.lines.append(raw)

    def _clashes(self, found: _Found) -> set[str]:
        """The single-valued fields where a line contradicts the current person."""
        return {key for key, parsed in found.values.items() if key in _IDENTITY | _DETAILS and self.current.has(key)
                and str(self.current.values[key]).lower() != str(parsed.value).lower()}

    def _someone_else(self, found: _Found) -> bool:
        """Two people can share a name: "Sara Khalil, 27, 0791..." and "Sara Khalil, 45, 0792..."."""
        clash = self._clashes(found)
        name = str(found.values["name"].value)
        full_name = len(name.split()) > 1 and fold(name) == fold(str(self.current.values["name"]))
        return bool(clash & _IDENTITY) or len(clash) > 1 or (bool(clash) and full_name)

    def _continue_pending(self, line: str) -> None:
        key = self.pending
        if key is None:
            return
        single = key in fields.BY_KEY and key not in MULTI
        if single and self.current.has(key):
            self.pending = None
            return
        old = self.current.values.get(key)
        if key not in fields.BY_KEY and isinstance(old, str) and old:
            self.current.values[key] = f"{old}; {line}"[:500]  # a custom label over several lines
        elif parsed := _parse(key, line):
            self.set(key, parsed)
        if single:
            self.pending = None


def _about_someone(sentence: str) -> bool:
    """A sentence that starts with a name and says something only people have."""
    if _PAIR.match(sentence):
        return False
    found = _free(sentence)
    if "name" in found.values or not found.values.keys() & {"age", "birth_date", "job", "marital_status"}:
        return False
    _name_at_start(sentence, found)
    return "name" in found.values


def _same_name(a: str, b: str) -> bool:
    """ "Sara" and "Sara Ahmed" are the same person; "Sara" and "Omar" aren't."""
    a, b = fold(a), fold(b)
    return a == b or a.startswith(b + " ") or b.startswith(a + " ")


def _blocks(lines: list[str]) -> list[list[str]]:
    blocks: list[list[str]] = [[]]
    for line in lines:
        if not line.strip() or _SEPARATOR.fullmatch(line):
            if blocks[-1]:
                blocks.append([])
        else:
            blocks[-1].append(line)
    return [b for b in blocks if b]


def _from_text(lines: list[str]) -> list[Person]:
    builder = _Builder()
    for block in _blocks(lines):
        for line in _join_bare_lines(block):
            builder.line(line)
        builder.flush()
    return [p for p in _merge_orphans(builder.people, builder.side) if not set(p.values) <= _WEAK]


# A paragraph that only names a place or "likes" something ("The meeting is in London", "I love this
# product") isn't about a person. Rows need at least one detail that only people have.
_WEAK = {"city", "country", "hobbies", "notes"}


def _merge_orphans(people: list[Person], side: set[int]) -> list[Person]:
    """A paragraph with no name ("Hobbies: chess" after a blank line) belongs to the person above it, and not to
    a relative that person's text mentions (side)."""
    out: list[Person] = []
    above: Person | None = None
    for person in people:
        if above and not person.has("name") and not (set(person.values) & set(above.values)):
            above.values.update(person.values)
            above.issues.update(person.issues)
            above.feminine = above.feminine or person.feminine
            above.source = f"{above.source}\n\n{person.source}"[:2000]
        else:
            out.append(person)
            if id(person) not in side or above is None:
                above = person
    return out


# ------------------------------------------------------------------ pasted tables
def _from_table(lines: list[str]) -> list[Person] | None:
    """CSV, tab-separated (pasted from Excel) or Markdown tables whose header row names the fields."""
    lines = [line for line in lines if line.strip()]
    if len(lines) < 2:
        return None
    for skip in range(min(3, len(lines) - 1)):
        body = lines[skip:]
        if all(line.startswith("|") for line in body):
            body = [line.strip().strip("|") for line in body if not re.fullmatch(r"[\s|:\-]+", line)]
            delimiters = ["|"]
        else:
            delimiters = ["\t", ",", ";", "|", "،"]
        for delimiter in delimiters:
            rows = list(csv.reader(io.StringIO("\n".join(body)), delimiter=delimiter, skipinitialspace=True))
            if len(rows) < 2:
                continue
            header = [h.strip() for h in rows[0]]
            if len(header) < 2:
                continue
            keys = [fields.match_label(h) for h in header]
            known = sum(k is not None for k in keys)
            if known < 2 and not ("name" in keys and all(_custom_label(h) or h in ("", "#") for h in header)):
                continue  # one known column is enough when it is the name and the others read like titles
            if sum(len(r) == len(header) for r in rows[1:]) < 0.8 * (len(rows) - 1):
                continue
            return _table_people(header, keys, rows[1:])
    return None


def _table_people(header: list[str], keys: list[str | None], rows: list[list[str]]) -> list[Person]:
    used: set[str] = set()
    columns: list[str | None] = []
    for title, key in zip(header, keys, strict=True):
        key = key if key and key not in used else _custom_label(title)
        if key in used:
            key = None
        if key:
            used.add(key)
        columns.append(key)
    people = []
    for row in rows:
        builder = _Builder()
        for key, cell in zip(columns, row, strict=False):  # short rows: missing cells stay empty
            cell = cell.strip()
            if key == "name" and (m := _FAMILY_FIRST.fullmatch(cell)) and "surname" not in columns:
                cell = f"{m[2]} {m[1]}"  # "Lee, Sam" is Sam Lee
            if key and (parsed := _parse(key, cell)):
                builder.set(key, parsed)
        builder.lines.append(", ".join(row))
        builder.flush()
        people.extend(builder.people)
    return people


# ------------------------------------------------------------------ entry point
def extract(text: str, today: date | None = None) -> Table:
    """Read every person described in ``text`` (Arabic, English or both) into a table."""
    text = clean(text)
    lines = [_CHAT.sub("", line, count=1) for line in text.split("\n")]
    with reading_order(text):
        people = (_from_table(lines) or _from_text(lines))[:MAX_PEOPLE]
    for person in people:
        check(person, today)
    return Table(people, build_columns(people), "ar" if is_arabic(text) else "en")
