"""What Rowify.exe runs: the app, or, with --check FOLDER, a quick try-out of the packed program.

The release workflow runs the check before it publishes, because a packed program can miss a file
that is there when the same code runs from its folder.
"""

import sys
import traceback
from pathlib import Path


def check(folder: Path) -> None:
    import docx
    from PySide6.QtWidgets import QApplication

    from rowify.core import FORMATS, extract, read_text, save
    from rowify.ui.main_window import MainWindow

    app = QApplication([])
    document = docx.Document()
    document.add_paragraph("Sara Haddad, 31, sara@example.com, Amman. أحمد خليل عمره 25 سنة من إربد")
    document.save(folder / "people.docx")
    table = extract(read_text(folder / "people.docx"))
    if len(table.people) != 2:
        raise RuntimeError(f"read {len(table.people)} people instead of 2")
    for kind in FORMATS:
        if not save(table, str(folder / f"people.{kind}"), "ar", kind).stat().st_size:
            raise RuntimeError(f"the {kind} file is empty")
    window = MainWindow()
    window.show()
    app.processEvents()
    window.close()


def main() -> int:
    if sys.argv[1:2] != ["--check"]:
        from rowify.app import main as start

        return start()
    folder = Path(sys.argv[2])
    folder.mkdir(parents=True, exist_ok=True)
    try:
        check(folder)
    except BaseException:  # a packed window has no console, so the reason goes to a file
        (folder / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        return 1
    (folder / "ok.txt").write_text("ok", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
