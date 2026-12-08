# Security

## Reporting a problem

Please open a [private security advisory](https://github.com/SaiSkipper/rowify/security/advisories/new)
instead of a public issue. I'll reply as soon as I can.

## What Rowify does to stay safe

- **Everything stays on your computer.** Rowify has no network code at all: nothing you paste or open is
  uploaded anywhere.
- **Spreadsheet formulas can't sneak in.** A value such as `=HYPERLINK(...)` is written to Excel as plain
  text, and to CSV (and the clipboard) with a leading `'`, so opening the file never runs it.
  Phone numbers like `+962 79...` are left alone.
- **HTML exports are escaped** and carry a Content-Security-Policy that stops the page loading anything
  from outside, so text can't turn into scripts or tracking images.
- **Files are checked before they're opened.** Inputs over 25 MB are refused, Word files (zip archives)
  that would unpack to more than 200 MB are refused, PDFs are read for at most 300 pages, and only
  `.txt .md .csv .tsv .text .log .docx .pdf` are accepted. Word files are parsed with external XML
  entities turned off.
- **No runaway patterns.** Input is capped at 2 million characters (4,000 per line), every pattern is
  bounded, and the tests feed in hostile input to prove each run finishes in well under a second.
- **No shell.** The one external command (showing a saved file in Explorer) is started with an argument
  list, so nothing in a file name can run.
