# Rowify

[![CI](https://github.com/SaiSkipper/rowify/actions/workflows/ci.yml/badge.svg)](https://github.com/SaiSkipper/rowify/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-blue)

**Messy text about people in, a clean table out.** Paste notes, forms, chat messages or whole
documents, in Arabic or English, and Rowify pulls out each person's name, age, date of birth, job,
hobbies, marital status and more into a table you can fix by hand and save as **Excel, CSV, JSON,
HTML, PDF or Markdown**.

![Rowify reading Arabic and English text into one table](docs/table.png)

## Why it exists

Data entry is still one of the most common jobs given to an assistant: someone sends a pile of
sign-up forms, CVs or WhatsApp messages, and somebody types them into Excel one by one. Rowify does
that in a second, flags anything that looks wrong, and keeps a human in charge of the final table.

## What it understands

| You write | Rowify reads |
|---|---|
| `الاسم: أحمد` / `Name: Ann, Age: 30, Job: Teacher` | labelled fields, one per line or many per line |
| `اسمي عمر وعمري 25 سنة، أعمل كمحاسب وأنا أعزب` | free sentences in Arabic (formal or Levantine) |
| `Maria Lopez is 27, single, works as a nurse. She lives in Madrid.` | free sentences in English |
| `1. أحمد، 25، مهندس، متزوج` | short comma lists, with or without numbering |
| CSV, tab-separated (pasted from Excel), Markdown tables, Word tables | tables with a header row |
| `12/03/1997`, `1997-03-12`, `5 آذار 1994`, `March 3rd, 1998`, `مواليد ١٩٩٥` | dates in many forms, Arabic month names (both the Egyptian and Levantine sets) and Arabic digits |
| `03/25/1998` beside `04/05/1999` | one date that can only be month first decides for the whole text |
| `[12/20/26, 9:14 PM] Omar: الاسم: خالد العمر: 33` | details on one line, also in a copied WhatsApp message |
| `Ali is 45 and his brother Omar is 41.` / `محمد عمره 25 وأخوه خالد عمره 20` | a relative's details as their own row, never mixed into the first person |
| `Omar Haddad`, `41`, `Zarqa` under each other | bare values on their own lines |

It also:

- **starts a new person** at a blank line or a repeated label, and joins a stray paragraph to the person above it;
- **keeps two people who share a name** apart when their age, phone, email or birth date differ, and flags a second value it could not place;
- **keeps labels it doesn't know** ("فصيلة الدم: O+", "Favourite colour: green") as extra columns;
- **fills in the age** from a date of birth, and **flags** an age that doesn't match it, impossible ages, bad emails and short phone numbers;
- shows feminine forms where the text uses them (متزوجة، عزباء), and handles `غير متزوج` / `not married`;
- lets you **switch the table** between Arabic and English titles and values with one click.

## The app

- Type or paste on the left; the table updates as you type (reading runs off the UI thread).
- Drop `.txt`, `.docx`, `.pdf` or `.csv` files onto the text box, or use **Open** (Ctrl+O).
- Double-click any cell to fix it. What you type is read the same way as the text (type `متزوجة` or `1 Jan 2000`).
- **Export** to any format, or all of them into a folder at once. **Copy table** puts it on the clipboard, ready for Excel or Google Sheets.

The Excel file is properly built, not just dumped:

- numbers and dates are real number and date cells;
- the header is styled and frozen, with filters on;
- Arabic sheets read right to left;
- flagged cells are highlighted and carry a note saying why;
- a **Summary** sheet gives the head count, the average, youngest and oldest age, and the most common jobs, hobbies and cities.

## Command line

The same engine runs without a window, for scripts and automation:

```powershell
rowify people.txt -o people.xlsx
rowify notes.docx cv.pdf -o everyone.csv --lang en
Get-Content people.txt | rowify - -o people.json
rowify people.txt              # no -o: prints a preview and the headline numbers
```

The exit code is `0` when people were found, `2` when none were, and `1` on errors.

## Download for Windows

**[Download Rowify-windows.zip](https://github.com/SaiSkipper/rowify/releases/latest/download/Rowify-windows.zip)**,
extract it and start `Rowify.exe`. Python is not needed.

The program is built from this code by [GitHub Actions](.github/workflows/release.yml), but it is not signed with a
paid certificate. Windows may warn about it, and Smart App Control refuses to start it. If so, use Python as below.

## Install and run

Python 3.10 or newer.

```powershell
git clone https://github.com/SaiSkipper/rowify.git
cd rowify
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
.venv\Scripts\python.exe -m rowify          # the app
.venv\Scripts\python.exe -m pytest -q       # the tests
```

## How it works

```
src/rowify/
  core/            no UI here; PDF output is the only part that needs Qt
    text.py        cleans input: digits, Arabic diacritics, invisible marks, spacing, size limits
    dates.py       reads dates in Arabic and English into YYYY-MM-DD / YYYY-MM / YYYY
    fields.py      the known fields: titles, the labels people write, cleaning and display of values
    extract.py     finds people: pasted tables first, then labelled lines, sentences and comma lists
    table.py       the result: people, columns, warnings, and editing a cell
    export.py      Excel, CSV, JSON, HTML, Markdown and PDF
    readers.py     text, Word and PDF input with size checks
  ui/              the PySide6 window (live reading, editable table, export)
  cli.py           the command line
```

Reading text is deliberately **rule-based, not an AI model**. It runs offline and instantly, it gives the
same answer every time, and every rule is covered by a test. That makes it easy to see why a value
landed in a column. Values stay typed (an age is a number, hobbies are a list, marital status is a
key such as `married`) and only become Arabic or English text when shown or saved.

## Tests

169 tests cover:

- accuracy: 32 hand-written texts (Arabic, English and mixed, 12 of them kept back and never tuned
  on) where every field of every person is checked, plus texts about nobody that must give no rows.
  Rowify gets all of them right;
- each way of writing that the table above lists;
- dates, labels and lists;
- every export format, read back and checked;
- Word, PDF and encoding input;
- the command line and the window itself.

Hostile input (huge whitespace runs, thousands of repeated trigger words, zip bombs, broken PDFs)
is part of the suite and has to finish in well under a second each. CI runs the suite on Windows
and Linux with Python 3.10, 3.12 and 3.14.

See [SECURITY.md](SECURITY.md) for what Rowify does to keep files and exports safe.

## License

MIT
