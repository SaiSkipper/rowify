"""Get the text out of a file: plain text (any common encoding), Word, PDF, CSV.

Files are size-checked before they're opened, and Word files (which are zip archives) are
checked for how big they'd become when unpacked, so a crafted file can't fill memory.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

from .text import MAX_CHARS

MAX_BYTES = 25 * 1024 * 1024
MAX_UNPACKED = 200 * 1024 * 1024
MAX_PDF_PAGES = 300
TEXT_TYPES = (".txt", ".md", ".csv", ".tsv", ".text", ".log")
SUPPORTED = TEXT_TYPES + (".docx", ".pdf")


class ReadError(Exception):
    """A file that can't be read, with a message fit to show the user."""


def read_text(path: Path | str) -> str:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise ReadError(f"Rowify can't read {suffix or 'files without an extension'} files. "
                        f"Use one of: {', '.join(SUPPORTED)}")
    try:
        size = path.stat().st_size
    except OSError as e:
        raise ReadError(f"Couldn't open {path.name}: {e.strerror or e}") from None
    if size > MAX_BYTES:
        raise ReadError(f"{path.name} is too big ({size // (1024 * 1024)} MB). The limit is {MAX_BYTES // (1024 * 1024)} MB.")
    try:
        if suffix == ".docx":
            return _docx(path)
        if suffix == ".pdf":
            return _pdf(path)
        return decode(path.read_bytes())
    except ReadError:
        raise
    except Exception as e:  # a damaged file: say so instead of crashing
        raise ReadError(f"Couldn't read {path.name}. Is it damaged? ({type(e).__name__})") from None


def decode(data: bytes) -> str:
    """Text in UTF-8, UTF-16 or the older Windows Arabic encoding, whichever it is."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    for encoding in ("utf-8-sig", "cp1256"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def _docx(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        if sum(info.file_size for info in archive.infolist()) > MAX_UNPACKED:
            raise ReadError(f"{path.name} unpacks to more than {MAX_UNPACKED // (1024 * 1024)} MB, so it won't be opened.")
    import docx  # python-docx parses with external entities turned off

    document = docx.Document(str(path))
    parts = [p.text for p in document.paragraphs]
    for table in document.tables:  # Word tables become tab-separated rows, which Rowify reads as a table
        parts.append("")
        for row in table.rows:
            parts.append("\t".join(cell.text.replace("\n", " ").strip() for cell in row.cells))
    return "\n".join(parts)


def _pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    if reader.is_encrypted:
        raise ReadError(f"{path.name} is password-protected. Open it, save an unprotected copy, and try that.")
    pages, total = [], 0
    for page in reader.pages[:MAX_PDF_PAGES]:
        text = (page.extract_text() or "").replace("\t", " ")  # PDF word gaps come out as tabs
        pages.append(text)
        total += len(text)
        if total > MAX_CHARS:  # the rest would be cut off anyway: stop reading
            break
    text = "\n\n".join(pages)
    if not text.strip():
        raise ReadError(f"{path.name} has no text to read. It's probably a scanned image.")
    return text
