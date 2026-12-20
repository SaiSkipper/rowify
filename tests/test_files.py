"""Saving in every format, reading every input type, and the command line."""

import codecs
import csv
import json
import zipfile
from datetime import date

import pytest
from openpyxl import load_workbook

from rowify.cli import main
from rowify.core import FORMATS, ReadError, extract, read_text, save
from rowify.core.readers import MAX_BYTES, decode

TODAY = date(2026, 12, 8)
TEXT = (
    "الاسم: أحمد محمد\nالعمر: 28\nتاريخ الميلاد: 12/03/1997\nالحالة الاجتماعية: متزوج\nالهوايات: القراءة والسباحة\n"
    "الهاتف: +962 79 123 4567\n\n"
    'الاسم: سارة\nالعمر: 70\nتاريخ الميلاد: 1999-01-01\nملاحظات: =HYPERLINK("http://evil.example","click")\n'
)


@pytest.fixture
def table():
    return extract(TEXT, TODAY)


# ------------------------------------------------------------------ saving
def test_excel_is_typed_styled_and_safe(table, tmp_path):
    path = save(table, tmp_path / "people.xlsx")
    book = load_workbook(path)
    sheet = book.worksheets[0]
    assert sheet.sheet_view.rightToLeft  # Arabic sheet reads right to left
    assert [c.value for c in sheet[1]][:3] == ["الاسم", "العمر", "تاريخ الميلاد"]
    assert sheet["B2"].value == 28  # a number, not text
    assert sheet["C2"].value.date() == date(1997, 3, 12)  # a real date
    formula_cell = [c for c in sheet[3] if c.value and "HYPERLINK" in str(c.value)][0]
    assert formula_cell.data_type == "s"  # stored as text: Excel won't run it
    assert sheet["B3"].comment is not None  # age 70 doesn't match 1999: flagged with a note
    assert sheet.freeze_panes == "A2"
    assert book.worksheets[1].title == "ملخص"


def test_excel_in_english(table, tmp_path):
    sheet = load_workbook(save(table, tmp_path / "p.xlsx", lang="en")).worksheets[0]
    assert not sheet.sheet_view.rightToLeft
    assert sheet["A1"].value == "Name"
    assert "Married" in [c.value for c in sheet[2]]


def test_csv_opens_in_excel_and_defuses_formulas(table, tmp_path):
    path = save(table, tmp_path / "people.csv")
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")  # BOM: Excel reads the Arabic correctly
    rows = list(csv.reader(path.open(encoding="utf-8-sig")))
    assert rows[1][0] == "أحمد محمد"
    assert "+962791234567" in rows[1]  # a phone number is left alone
    assert any(v.startswith("'=HYPERLINK") for v in rows[2])


def test_json_keeps_numbers_and_lists(table, tmp_path):
    data = json.loads(save(table, tmp_path / "people.json").read_text(encoding="utf-8"))
    assert data[0]["العمر"] == 28
    assert data[0]["الهوايات"] == ["القراءة", "السباحة"]


def test_html_escapes_everything(tmp_path):
    table = extract("Name: Eve\nNotes: <script>alert(1)</script> <img src=x onerror=alert(2)>", TODAY)
    page = save(table, tmp_path / "p.html").read_text(encoding="utf-8")
    assert "<script>alert" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &lt;img" in page
    assert "default-src 'none'" in page  # the page can't load anything from outside


def test_phone_numbers_keep_their_plus_in_an_arabic_page(table):
    # In a right-to-left table "+962..." would show as "...962+": numbers and e-mails are kept left to right.
    from rowify.core.export import to_html

    phone = table.people[0].values["phone"]
    assert f'<bdi dir="ltr">{phone}</bdi>' in to_html(table, "ar")
    assert f"\u200e{phone}" in to_html(table, "ar", for_pdf=True)  # Qt's rich text has no <bdi>
    assert "<bdi" not in to_html(table, "en") and "\u200e" not in to_html(table, "en", for_pdf=True)
    assert "<bdi" not in to_html(table, "ar").split("<tbody>")[1].split("أحمد")[0]  # Arabic text is left as it is


def test_markdown_escapes_pipes(tmp_path):
    table = extract("Name: A | B\nAge: 3", TODAY)
    assert "A \\| B" in save(table, tmp_path / "p.md").read_text(encoding="utf-8")


def test_pdf_is_written(table, tmp_path):
    path = save(table, tmp_path / "people.pdf")
    assert path.read_bytes().startswith(b"%PDF")
    assert path.stat().st_size > 1000


def test_every_format_and_bad_ones(table, tmp_path):
    for fmt in FORMATS:
        assert save(table, tmp_path / f"x.{fmt}").exists()
    with pytest.raises(ValueError):
        save(table, tmp_path / "x.exe")


# ------------------------------------------------------------------ reading
def test_text_encodings():
    assert decode("الاسم".encode("utf-16")) == "الاسم"
    assert decode("الاسم".encode("cp1256")) == "الاسم"
    assert decode(codecs.BOM_UTF8 + b"Name") == "Name"


def test_word_document_with_a_table(tmp_path):
    import docx

    document = docx.Document()
    document.add_paragraph("بيانات الموظفين")
    grid = document.add_table(rows=2, cols=2)
    for (r, c), text in {(0, 0): "الاسم", (0, 1): "العمر", (1, 0): "هدى", (1, 1): "29"}.items():
        grid.cell(r, c).text = text
    document.save(tmp_path / "people.docx")
    table = extract(read_text(tmp_path / "people.docx"), TODAY)
    assert table.rows() == [["هدى", "29"]]


def test_pdf_input_round_trip(table, tmp_path):
    english = extract("Name: Leo Brown\nAge: 19\nJob: Student", TODAY)
    path = save(english, tmp_path / "people.pdf")
    text = read_text(path)
    assert "Leo Brown" in text


def test_refuses_unknown_big_and_bomb_files(tmp_path):
    with pytest.raises(ReadError, match="can't read"):
        read_text(tmp_path / "virus.exe")
    big = tmp_path / "big.txt"
    with big.open("wb") as f:
        f.truncate(MAX_BYTES + 1)
    with pytest.raises(ReadError, match="too big"):
        read_text(big)
    bomb = tmp_path / "bomb.docx"
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", b"0" * (210 * 1024 * 1024))
    with pytest.raises(ReadError, match="unpacks"):
        read_text(bomb)
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"not a pdf")
    with pytest.raises(ReadError, match="damaged"):
        read_text(broken)


# ------------------------------------------------------------------ command line
def test_cli_saves_a_file(tmp_path, capsys):
    source = tmp_path / "in.txt"
    source.write_text("Name: Kim\nAge: 33\n\nName: Lee\nAge: 41", encoding="utf-8")
    assert main([str(source), "-o", str(tmp_path / "out.csv")]) == 0
    assert "Saved 2 people" in capsys.readouterr().out
    assert (tmp_path / "out.csv").exists()


def test_cli_preview_and_errors(tmp_path, capsys):
    source = tmp_path / "in.txt"
    source.write_text("اسمي رنا وعمري 24", encoding="utf-8")
    assert main([str(source), "--lang", "en"]) == 0
    assert "Name\tAge" in capsys.readouterr().out
    empty = tmp_path / "empty.txt"
    empty.write_text("nothing here", encoding="utf-8")
    assert main([str(empty)]) == 2
    assert main([str(tmp_path / "missing.txt")]) == 1
