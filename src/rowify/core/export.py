"""Save a table as Excel, CSV, JSON, HTML, Markdown or PDF.

Every format is safe to open: cells that a spreadsheet would run as a formula are written as
plain text, HTML is escaped (and the page may not load anything from outside), and illegal
characters are removed.
"""

from __future__ import annotations

import csv
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

from .dates import to_date
from .table import Table

FORMATS: dict[str, str] = {
    "xlsx": "Excel workbook",
    "csv": "CSV (opens in Excel)",
    "json": "JSON",
    "html": "Web page",
    "pdf": "PDF",
    "md": "Markdown",
}

_FORMULA_START = ("=", "@", "\t", "\r")
_NUMBERISH = re.compile(r"[+\-]?[\d\s.()\-+]*")
_CONTROL = re.compile(r"[\000-\010\013\014\016-\037]")  # characters Excel files can't hold


def save(table: Table, path: Path | str, lang: str | None = None, fmt: str | None = None) -> Path:
    """Write ``table`` to ``path``; the format comes from ``fmt`` or the file extension."""
    path = Path(path)
    fmt = (fmt or path.suffix.lstrip(".")).lower()
    if fmt not in FORMATS:
        raise ValueError(f"Can't save as .{fmt}. Choose one of: {', '.join(FORMATS)}")
    lang = lang or table.language
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = {"xlsx": _xlsx, "csv": _csv, "json": _json, "html": _html, "pdf": _pdf, "md": _markdown}[fmt]
    writer(table, path, lang)
    return path


def defuse(text: str) -> str:
    """Stop a spreadsheet from running a cell as a formula ("=HYPERLINK(...)"). Phone numbers stay as they are."""
    if text.startswith(_FORMULA_START) or (text[:1] in "+-" and not _NUMBERISH.fullmatch(text)):
        return "'" + text
    return text


# ------------------------------------------------------------------ Excel
def _xlsx(table: Table, path: Path, lang: str) -> None:
    from openpyxl import Workbook
    from openpyxl.comments import Comment
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    rtl = lang == "ar"
    header_fill = PatternFill("solid", fgColor="1F6F5C")
    stripe = PatternFill("solid", fgColor="F2F7F5")
    warn = PatternFill("solid", fgColor="FFF1D6")
    line = Side(style="thin", color="D5DED9")
    border = Border(bottom=line)
    align = Alignment(horizontal="right" if rtl else "left", vertical="top", wrap_text=True)

    book = Workbook()
    sheet = book.active
    sheet.title = "الأشخاص" if rtl else "People"
    sheet.sheet_view.rightToLeft = rtl

    titles = table.titles(lang)
    sheet.append([_cell_text(t) for t in titles])
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
    sheet.row_dimensions[1].height = 24

    widths = [len(t) + 4 for t in titles]
    for r, person in enumerate(table.people):
        for c, column in enumerate(table.columns):
            value = person.values.get(column.key)
            cell = sheet.cell(row=r + 2, column=c + 1)
            if column.key == "age" and isinstance(value, int):
                cell.value = value
            elif column.key == "birth_date" and isinstance(value, str) and (when := to_date(value)):
                cell.value = when
                cell.number_format = "yyyy-mm-dd"
            else:
                text = _cell_text(table.text(r, column.key, lang))
                if text:
                    cell.value = text
                    cell.data_type = "s"  # never a formula, whatever the text starts with
            cell.alignment = align
            cell.border = border
            if r % 2:
                cell.fill = stripe
            if issue := person.issues.get(column.key):
                cell.fill = warn
                cell.comment = Comment(issue, "Rowify")
            widths[c] = max(widths[c], min(len(table.text(r, column.key, lang)) + 2, 50))

    for c, width in enumerate(widths):
        sheet.column_dimensions[get_column_letter(c + 1)].width = width
    sheet.freeze_panes = "A2"
    if table.people and table.columns:
        sheet.auto_filter.ref = f"A1:{get_column_letter(len(table.columns))}{len(table.people) + 1}"

    _summary_sheet(book, table, lang)
    book.properties.creator = "Rowify"
    book.save(path)


def _summary_sheet(book, table: Table, lang: str) -> None:
    from openpyxl.styles import Font

    ar = lang == "ar"
    sheet = book.create_sheet("ملخص" if ar else "Summary")
    sheet.sheet_view.rightToLeft = ar
    bold = Font(bold=True)
    for label, value in summary(table, lang):
        sheet.append([_cell_text(label), _cell_text(value) if isinstance(value, str) else value])
        if value == "":
            sheet.cell(row=sheet.max_row, column=1).font = bold
        for cell in sheet[sheet.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = "s"
    sheet.column_dimensions["A"].width = 28
    sheet.column_dimensions["B"].width = 18


def summary(table: Table, lang: str) -> list[tuple[str, object]]:
    """Headline numbers: how many people, average age, and the most common values."""
    ar = lang == "ar"
    rows: list[tuple[str, object]] = [("عدد الأشخاص" if ar else "People", len(table.people))]
    ages = [p.values["age"] for p in table.people if isinstance(p.values.get("age"), int) and "age" not in p.issues]
    if ages:
        rows += [
            ("متوسط العمر" if ar else "Average age", round(sum(ages) / len(ages), 1)),
            ("أصغر عمر" if ar else "Youngest", min(ages)),
            ("أكبر عمر" if ar else "Oldest", max(ages)),
        ]
    for key, title_ar, title_en in (
        ("marital_status", "الحالة الاجتماعية", "Marital status"),
        ("job", "أكثر الأعمال", "Most common jobs"),
        ("hobbies", "أكثر الهوايات", "Most common hobbies"),
        ("city", "المدن", "Cities"),
    ):
        counts: Counter[str] = Counter()
        for r, person in enumerate(table.people):
            value = person.values.get(key)
            items = value if isinstance(value, list) else [table.text(r, key, lang)] if value else []
            counts.update(str(i) for i in items)
        if counts:
            rows.append(("", ""))
            rows.append((title_ar if ar else title_en, ""))
            rows += counts.most_common(5)
    return rows


def _cell_text(text: str) -> str:
    return _CONTROL.sub("", text)[:32_000]


# ------------------------------------------------------------------ CSV, JSON, Markdown
def _csv(table: Table, path: Path, lang: str) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:  # the BOM makes Excel read Arabic correctly
        writer = csv.writer(f)
        writer.writerow([defuse(t) for t in table.titles(lang)])
        for row in table.rows(lang):
            writer.writerow([defuse(v) for v in row])


def records(table: Table, lang: str) -> list[dict[str, object]]:
    """Each person as a dict of column title -> value (numbers stay numbers, lists stay lists)."""
    out = []
    for r, person in enumerate(table.people):
        item: dict[str, object] = {}
        for column in table.columns:
            value = person.values.get(column.key)
            if value in (None, "", []):
                continue
            if column.key == "age" and isinstance(value, int):
                item[column.title(lang)] = value
            elif isinstance(value, list):
                item[column.title(lang)] = [str(v) for v in value]
            else:
                item[column.title(lang)] = table.text(r, column.key, lang)
        out.append(item)
    return out


def _json(table: Table, path: Path, lang: str) -> None:
    path.write_text(json.dumps(records(table, lang), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _markdown(table: Table, path: Path, lang: str) -> None:
    def cell(text: str) -> str:
        return html.escape(text, quote=False).replace("|", "\\|").replace("\n", " ")

    lines = ["| " + " | ".join(cell(t) for t in table.titles(lang)) + " |",
             "|" + "---|" * len(table.columns)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in table.rows(lang)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ HTML and PDF
_ARABIC_LETTER = re.compile(r"[\u0600-\u06FF]")


def _cell_html(value: str, rtl: bool, for_pdf: bool) -> str:
    """Escaped cell text. In a right-to-left table a phone number or e-mail is kept left to right, or
    "+962 79..." would show as "...79 962+"."""
    text = html.escape(value)
    if not rtl or not value or _ARABIC_LETTER.search(value) or not re.search(r"[\d@]", value):
        return text
    return f"\u200e{text}" if for_pdf else f'<bdi dir="ltr">{text}</bdi>'


def to_html(table: Table, lang: str, for_pdf: bool = False) -> str:
    """A complete, self-contained page. Every value is escaped, so text can't become markup."""
    rtl = lang == "ar"
    title = "الأشخاص" if rtl else "People"
    head = "".join(f"<th>{html.escape(t)}</th>" for t in table.titles(lang))
    body = []
    for r, row in enumerate(table.rows(lang)):
        cells = []
        for c, value in enumerate(row):
            issue = table.people[r].issues.get(table.columns[c].key)
            attrs = f' class="warn" title="{html.escape(issue)}"' if issue else ""
            cells.append(f"<td{attrs}>{_cell_html(value, rtl, for_pdf)}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")
    n = len(table.people)
    count = f"عدد الأشخاص: {n}" if rtl else f"{n} {'person' if n == 1 else 'people'}"
    align = ' align="right"' if rtl else ""
    if for_pdf:  # Qt's rich text understands a small subset of CSS
        style = ("table { border-collapse: collapse; } th { background: #1F6F5C; color: white; padding: 6px; } "
                 "td { padding: 6px; border-bottom: 1px solid #D5DED9; } td.warn { background: #FFF1D6; } "
                 "h1 { color: #1F6F5C; }")
    else:
        style = (
            "body { font-family: 'Segoe UI', Tahoma, Arial, sans-serif; margin: 32px; color: #1d2421; background: #fafcfb; }"
            "h1 { color: #1F6F5C; margin: 0 0 4px; } p { color: #6b7772; margin: 0 0 20px; }"
            "table { border-collapse: collapse; width: 100%; background: white; box-shadow: 0 1px 3px #0001; }"
            "th { background: #1F6F5C; color: white; text-align: start; padding: 10px 12px; position: sticky; top: 0; }"
            "td { padding: 9px 12px; border-bottom: 1px solid #e4ebe8; vertical-align: top; }"
            "tr:nth-child(even) td { background: #f4f8f6; } td.warn { background: #FFF1D6; }"
        )
    return (
        f'<!DOCTYPE html>\n<html lang="{lang}" dir="{"rtl" if rtl else "ltr"}">\n<head>\n<meta charset="utf-8">\n'
        "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'\">\n"
        f"<title>{title}</title>\n<style>{style}</style>\n</head>\n<body>\n"
        f'<h1{align}>{title}</h1>\n<p{align}>{count}</p>\n<table width="100%" dir="{"rtl" if rtl else "ltr"}">\n'
        f"<thead><tr>{head}</tr></thead>\n<tbody>\n" + "\n".join(body) + "\n</tbody>\n</table>\n</body>\n</html>\n"
    )


def _html(table: Table, path: Path, lang: str) -> None:
    path.write_text(to_html(table, lang), encoding="utf-8")


def _pdf(table: Table, path: Path, lang: str) -> None:
    """Qt lays the page out, so Arabic letters join and read right to left like they should."""
    from PySide6.QtCore import QMarginsF, QSizeF, Qt
    from PySide6.QtGui import QFont, QPageLayout, QPageSize, QPdfWriter, QTextDocument, QTextOption

    _qt_app()
    writer = QPdfWriter(str(path))
    writer.setResolution(96)
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Landscape,
                                     QMarginsF(12, 12, 12, 12), QPageLayout.Unit.Millimeter))
    writer.setTitle("الأشخاص" if lang == "ar" else "People")
    writer.setCreator("Rowify")

    document = QTextDocument()
    document.setDefaultFont(QFont("Segoe UI" if sys.platform == "win32" else "DejaVu Sans", 9))
    if lang == "ar":
        option = QTextOption()
        option.setTextDirection(Qt.LayoutDirection.RightToLeft)
        option.setAlignment(Qt.AlignmentFlag.AlignRight)
        document.setDefaultTextOption(option)
    document.setHtml(to_html(table, lang, for_pdf=True))
    page = writer.pageLayout().paintRectPixels(writer.resolution())
    document.setPageSize(QSizeF(page.width(), page.height()))
    document.print_(writer)


def _qt_app():
    """PDF layout needs a Qt application object; the CLI has none, so make a hidden one.

    It's a full ``QApplication`` so that windows opened later in the same process still work.
    """
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        import os

        if sys.platform.startswith("linux") and not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        app = QApplication(["rowify"])
    return app
