"""Render the app with the sample text and save screenshots to docs/ (used in the README).

    python scripts/screenshots.py
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # nothing pops up on screen
if sys.platform == "win32":
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")  # the offscreen backend doesn't find fonts itself
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from rowify.ui import theme  # noqa: E402
from rowify.ui.main_window import MainWindow  # noqa: E402


def wait(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs"
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(theme.STYLE_SHEET)
    window = MainWindow()
    window.resize(1440, 860)
    window.show()
    wait(300)
    window.grab().save(str(out / "empty.png"))
    window._sample()
    wait(1500)
    window.grab().save(str(out / "table.png"))
    window._lang_group.buttons()[2].click()
    wait(300)
    window.grab().save(str(out / "table-english.png"))
    print("saved to", out)


if __name__ == "__main__":
    main()
