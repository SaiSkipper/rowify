"""Command line: read files (or standard input) and save the table, for scripts and automation.

    rowify people.txt -o people.xlsx
    rowify notes.docx cv.pdf -o all.csv --lang en
    type people.txt | rowify - -o people.json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .core import FORMATS, SUPPORTED, ReadError, extract, read_text, save
from .core.export import summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rowify",
        description="Turn text about people (Arabic or English) into a clean table.",
        epilog=f"Reads: {', '.join(SUPPORTED)}.  Writes: {', '.join('.' + f for f in FORMATS)}.",
    )
    parser.add_argument("inputs", nargs="+", help="files to read, or - for standard input")
    parser.add_argument("-o", "--output", help="where to save; the extension picks the format. Without it, prints a preview")
    parser.add_argument("-f", "--format", choices=sorted(FORMATS), help="save in this format whatever the extension")
    parser.add_argument("-l", "--lang", choices=["ar", "en"], help="language of column titles and values (default: the input's)")
    parser.add_argument("--version", action="version", version=f"rowify {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")  # Arabic in a Windows console

    texts = []
    for name in args.inputs:
        try:
            texts.append(sys.stdin.read() if name == "-" else read_text(Path(name)))
        except ReadError as e:
            print(f"rowify: {e}", file=sys.stderr)
            return 1
    table = extract("\n\n".join(texts))
    lang = args.lang or table.language
    if not table.people:
        print("rowify: found no people in the input", file=sys.stderr)
        return 2

    if args.output:
        try:
            path = save(table, args.output, lang, args.format)
        except (ValueError, OSError) as e:
            print(f"rowify: {e}", file=sys.stderr)
            return 1
        print(f"Saved {len(table.people)} {'person' if len(table.people) == 1 else 'people'} to {path}")
    else:
        print("\t".join(table.titles(lang)))
        for row in table.rows(lang):
            print("\t".join(row))
        print()
        for label, value in summary(table, lang)[:4]:
            print(f"{label}: {value}")
    issues = table.issue_count()
    if issues:
        print(f"{issues} value(s) look wrong; open the file to see them highlighted.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
