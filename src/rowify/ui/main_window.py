"""The main window: text on the left, the table it becomes on the right, export at the top."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import (
    QEasingCurve,
    QObject,
    QPropertyAnimation,
    QRunnable,
    Qt,
    QThread,
    QThreadPool,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import QAction, QDesktopServices, QDragEnterEvent, QDropEvent, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QFileDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QStackedLayout,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from ..core import FORMATS, SUPPORTED, ReadError, Table, extract, read_text, save
from ..core.export import defuse
from . import theme
from .icons import app_icon, icon
from .model import PeopleModel

SAMPLE = """الاسم: أحمد محمد
العمر: 28
تاريخ الميلاد: 12/03/1997
الحالة الاجتماعية: متزوج
العمل: مهندس برمجيات
الهوايات: القراءة، السباحة وكرة القدم

سارة عمرها 31 سنة ومتزوجة، بتشتغل دكتورة، ساكنة بعمان، من مواليد 5 آذار 1994. بتحب الرسم والطبخ.

مرحبا، اسمي عمر خالد وعمري 25 سنة، أعمل كمحاسب وأنا أعزب. هواياتي السفر والتصوير.

Hi, my name is John Smith. I'm 34 years old and I work as a software engineer.
I'm married and I love hiking, chess and photography.

Name: Maria Lopez, Age: 27, Status: single, Job: Nurse, City: Madrid, Email: maria@example.com
"""

_FILTERS = {
    "xlsx": "Excel workbook (*.xlsx)",
    "csv": "CSV (*.csv)",
    "json": "JSON (*.json)",
    "html": "Web page (*.html)",
    "pdf": "PDF (*.pdf)",
    "md": "Markdown (*.md)",
}


def dark_title_bar(window: QWidget) -> None:
    """Ask Windows 10/11 for a dark title bar to match the app."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        value = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(int(window.winId()), 20, ctypes.byref(value), ctypes.sizeof(value))
    except Exception:  # nosec B110 (older Windows has no dark title bar: keep the default)
        pass


# ------------------------------------------------------------------ background reading
class _Signals(QObject):
    done = Signal(int, object)  # (request number, Table or Exception)


class _ExtractJob(QRunnable):
    """Reads the text off the UI thread, so typing never stutters on long input."""

    def __init__(self, number: int, text: str, signals: _Signals) -> None:
        super().__init__()
        self.number, self.text, self.signals = number, text, signals

    def run(self) -> None:
        try:
            result: object = extract(self.text)
        except Exception as e:  # never let a worker thread die silently
            result = e
        self.signals.done.emit(self.number, result)


# ------------------------------------------------------------------ small widgets
class TextBox(QPlainTextEdit):
    """The input box. Files dropped on it are read and their text added."""

    files_dropped = Signal(list)

    def __init__(self) -> None:
        super().__init__()
        self.setAcceptDrops(True)
        self.setPlaceholderText(
            "Paste or type text about people here, in Arabic or English, or drop a file (.txt, .docx, .pdf, .csv).\n\n"
            "الصق هنا أي نص فيه معلومات عن أشخاص: الاسم، العمر، تاريخ الميلاد، العمل، الهوايات، الحالة الاجتماعية…\n\n"
            "Name: Sara, Age: 30, Job: Teacher, Hobbies: reading and chess\n"
            "اسمي أحمد وعمري 25 سنة، أعمل مهندس ومتزوج."
        )

    def dragEnterEvent(self, e: QDragEnterEvent) -> None:
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
        else:
            super().dragEnterEvent(e)

    def dragMoveEvent(self, e) -> None:  # noqa: ANN001 - Qt event
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
        else:
            super().dragMoveEvent(e)

    def dropEvent(self, e: QDropEvent) -> None:
        paths = [Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()]
        if paths:
            e.acceptProposedAction()
            self.files_dropped.emit(paths)
        else:
            super().dropEvent(e)


class Chip(QLabel):
    def __init__(self, kind: str = "") -> None:
        super().__init__()
        self.setObjectName("chip")
        self.setProperty("kind", kind)


class Toast(QFrame):
    """A short message at the bottom of the window, with an optional button."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("toast")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 10, 10)
        layout.setSpacing(12)
        self.label = QLabel()
        self.button = QPushButton()
        self.button.setObjectName("ghostButton")
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self.label)
        layout.addWidget(self.button)
        self._action = None
        self.button.clicked.connect(lambda: self._action and self._action())
        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._fade = QPropertyAnimation(self._effect, b"opacity", self)
        self._fade.setDuration(260)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hide = QTimer(self, singleShot=True, interval=4500)
        self._hide.timeout.connect(self._fade_out)
        self.hide()

    def show_message(self, text: str, button: str = "", action=None) -> None:  # noqa: ANN001
        self.label.setText(text)
        self.button.setText(button)
        self.button.setVisible(bool(button))
        self._action = action
        self.adjustSize()
        parent = self.parentWidget()
        self.move((parent.width() - self.width()) // 2, parent.height() - self.height() - 26)
        self.raise_()
        self.show()
        self._fade.stop()
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.start()
        self._hide.start()

    def _fade_out(self) -> None:
        self._fade.stop()
        self._fade.setStartValue(1.0)
        self._fade.setEndValue(0.0)
        self._fade.finished.connect(self.hide, Qt.ConnectionType.SingleShotConnection)
        self._fade.start()


# ------------------------------------------------------------------ the window
class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Rowify")
        self.setWindowIcon(app_icon())
        self.resize(1320, 820)
        self.setMinimumSize(980, 620)

        self.model = PeopleModel()
        self.model.edited.connect(self._update_stats)
        self.lang: str | None = None  # None: follow the text's language
        self._request = 0
        self._signals = _Signals()
        self._signals.done.connect(self._on_extracted)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self._debounce = QTimer(self, singleShot=True, interval=350)
        self._debounce.timeout.connect(self._extract)

        root = QWidget(objectName="root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(24, 18, 24, 22)
        outer.setSpacing(16)
        outer.addLayout(self._header())

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._input_panel())
        splitter.addWidget(self._table_panel())
        splitter.setSizes([480, 820])
        outer.addWidget(splitter, 1)

        self.toast = Toast(root)
        self._shortcuts()
        self._update_stats()

    # ------------------------------------------------------------------ layout
    def _header(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(12)
        logo = QLabel()
        logo.setPixmap(app_icon().pixmap(40, 40))
        titles = QVBoxLayout()
        titles.setSpacing(0)
        titles.addWidget(QLabel("Rowify", objectName="brand"))
        titles.addWidget(QLabel("Messy text about people in, a clean table out.", objectName="brandSub"))
        row.addWidget(logo)
        row.addLayout(titles)
        row.addStretch(1)

        row.addWidget(QLabel("Table language", objectName="muted"))
        segments = QHBoxLayout()
        segments.setSpacing(0)
        self._lang_group = QButtonGroup(self)
        for i, (code, text) in enumerate((("auto", "Auto"), ("ar", "عربي"), ("en", "English"))):
            button = QPushButton(text, objectName="segment", checkable=True)
            button.setProperty("first", i == 0)
            button.setProperty("last", i == 2)
            button.setProperty("code", code)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setChecked(code == "auto")
            self._lang_group.addButton(button)
            segments.addWidget(button)
        row.addLayout(segments)
        self._lang_group.buttonClicked.connect(self._on_lang)
        row.addSpacing(10)

        self.copy_button = QPushButton(" Copy table", icon=icon("copy", theme.TEXT))
        self.copy_button.setToolTip("Copy as rows and columns, ready to paste into Excel (Ctrl+Shift+C)")
        self.copy_button.clicked.connect(self._copy)
        row.addWidget(self.copy_button)

        self.export_button = QPushButton(" Export", objectName="primaryButton", icon=icon("export", "#06231b"))
        self.export_button.setCursor(Qt.CursorShape.PointingHandCursor)
        menu = QMenu(self)
        for fmt, label in FORMATS.items():
            action = menu.addAction(f"{label}  (.{fmt})")
            action.triggered.connect(lambda _=False, f=fmt: self._export(f))
        menu.addSeparator()
        menu.addAction("All formats into a folder…").triggered.connect(self._export_all)
        self.export_button.setMenu(menu)
        row.addWidget(self.export_button)
        return row

    def _panel(self) -> tuple[QFrame, QVBoxLayout]:
        frame = QFrame(objectName="panel")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(12)
        return frame, layout

    def _input_panel(self) -> QFrame:
        frame, layout = self._panel()
        top = QHBoxLayout()
        top.addWidget(QLabel("Your text", objectName="panelTitle"))
        top.addStretch(1)
        for name, text, slot, tip in (
            ("open", "Open", self._open, "Open .txt, .docx, .pdf or .csv files (Ctrl+O)"),
            ("paste", "Paste", self._paste, "Paste from the clipboard"),
            ("sample", "Sample", self._sample, "Fill in an example to see what Rowify does"),
            ("clear", "", self._clear, "Clear the text"),
        ):
            button = QPushButton(f" {text}" if text else "", objectName="ghostButton", icon=icon(name, theme.MUTED))
            button.setToolTip(tip)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(slot)
            top.addWidget(button)
        layout.addLayout(top)

        self.text = TextBox()
        self.text.textChanged.connect(self._debounce.start)
        self.text.files_dropped.connect(self._load_files)
        layout.addWidget(self.text, 1)

        self.status = QLabel("", objectName="subtle")
        layout.addWidget(self.status)
        return frame

    def _table_panel(self) -> QFrame:
        frame, layout = self._panel()
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(QLabel("Table", objectName="panelTitle"))
        top.addSpacing(6)
        self.people_chip = Chip("good")
        self.columns_chip = Chip()
        self.warn_chip = Chip("warn")
        self.warn_chip.setToolTip("Values that look wrong are highlighted. Click to jump to the first one.")
        self.warn_chip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.warn_chip.mousePressEvent = lambda _e: self._first_issue()
        for chip in (self.people_chip, self.columns_chip, self.warn_chip):
            top.addWidget(chip)
        top.addStretch(1)
        top.addWidget(QLabel("Double-click a cell to fix it", objectName="subtle"))
        layout.addLayout(top)

        self.view = QTableView()
        self.view.setModel(self.model)
        self.view.setAlternatingRowColors(True)
        self.view.setShowGrid(False)
        self.view.setWordWrap(False)
        self.view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.view.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed
                                  | QAbstractItemView.EditTrigger.AnyKeyPressed)
        self.view.verticalHeader().setDefaultSectionSize(38)
        self.view.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self.view.horizontalHeader().setHighlightSections(False)
        self.view.horizontalHeader().setStretchLastSection(True)
        self.view.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeading | Qt.AlignmentFlag.AlignVCenter)

        empty = QWidget(objectName="empty")
        empty_layout = QVBoxLayout(empty)
        empty_layout.addStretch(1)
        art = QLabel()
        art.setPixmap(icon("table", theme.SUBTLE, 56).pixmap(56, 56))
        art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("Your table appears here", objectName="emptyTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint = QLabel("Paste text on the left, drop a file, or click <b>Sample</b> to try it.")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for widget in (art, title, hint):
            empty_layout.addWidget(widget)
        empty_layout.addStretch(1)

        self.stack = QStackedLayout()
        self.stack.addWidget(empty)
        self.stack.addWidget(self.view)
        layout.addLayout(self.stack, 1)
        return frame

    def _shortcuts(self) -> None:
        for keys, slot in ((QKeySequence.StandardKey.Open, self._open), ("Ctrl+S", lambda: self._export("xlsx")),
                           ("Ctrl+Shift+C", self._copy)):
            action = QAction(self)
            action.setShortcut(QKeySequence(keys))
            action.triggered.connect(slot)
            self.addAction(action)

    # ------------------------------------------------------------------ reading
    def _extract(self) -> None:
        self._request += 1
        text = self.text.toPlainText()
        if not text.strip():
            self._show(Table([], []))
            self.status.setText("")
            return
        self.status.setText("Reading…")
        self._pool.start(_ExtractJob(self._request, text, self._signals))

    def _on_extracted(self, number: int, result: object) -> None:
        if number != self._request:
            return  # the text changed again since: a newer result is on its way
        if isinstance(result, Exception):
            self.status.setText(f"Something went wrong reading this text ({type(result).__name__}).")
            return
        if not isinstance(result, Table):
            return
        self._show(result)
        chars = len(self.text.toPlainText())
        self.status.setText(f"{chars:,} characters · edits you make in the table are kept until you change the text")

    def _show(self, table: Table) -> None:
        self.model.set_table(table, self._table_lang(table))
        self._apply_direction()
        header = self.view.horizontalHeader()
        self.view.resizeColumnsToContents()
        for column in range(self.model.columnCount()):
            header.resizeSection(column, min(max(header.sectionSize(column) + 18, 90), 340))
        self._update_stats()

    def _table_lang(self, table: Table) -> str:
        return self.lang or table.language

    def _apply_direction(self) -> None:
        rtl = self.model.lang == "ar"
        self.view.setLayoutDirection(Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight)
        side = Qt.AlignmentFlag.AlignRight if rtl else Qt.AlignmentFlag.AlignLeft
        self.view.horizontalHeader().setDefaultAlignment(side | Qt.AlignmentFlag.AlignVCenter)

    def _update_stats(self) -> None:
        table = self.model.table
        people, columns, issues = len(table.people), len(table.columns), table.issue_count()
        self.people_chip.setText(f"{people} {'person' if people == 1 else 'people'}")
        self.columns_chip.setText(f"{columns} columns")
        self.warn_chip.setText(f"⚠ {issues} to check")
        self.warn_chip.setVisible(issues > 0)
        self.stack.setCurrentIndex(1 if people else 0)
        self.export_button.setEnabled(people > 0)
        self.copy_button.setEnabled(people > 0)

    def _first_issue(self) -> None:
        for r, person in enumerate(self.model.table.people):
            for c, column in enumerate(self.model.table.columns):
                if column.key in person.issues:
                    index = self.model.index(r, c)
                    self.view.setCurrentIndex(index)
                    self.view.scrollTo(index)
                    return

    def _on_lang(self, button: QPushButton) -> None:
        code = button.property("code")
        self.lang = None if code == "auto" else code
        self.model.set_lang(self._table_lang(self.model.table))
        self._apply_direction()

    # ------------------------------------------------------------------ input actions
    def _open(self) -> None:
        patterns = " ".join(f"*{s}" for s in SUPPORTED)
        files, _ = QFileDialog.getOpenFileNames(self, "Open files", "", f"Text, Word, PDF, CSV ({patterns})")
        if files:
            self._load_files([Path(f) for f in files])

    def _load_files(self, paths: list[Path]) -> None:
        texts, problems = [], []
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for path in paths:
                try:
                    texts.append(read_text(path))
                except ReadError as e:
                    problems.append(str(e))
        finally:
            QApplication.restoreOverrideCursor()
        if texts:
            current = self.text.toPlainText().strip()
            self.text.setPlainText("\n\n".join(([current] if current else []) + texts))
        if problems:
            self.toast.show_message(problems[0])
        elif texts:
            self.toast.show_message(f"Added {len(texts)} file{'s' if len(texts) > 1 else ''}")

    def _paste(self) -> None:
        clip = QGuiApplication.clipboard().text()
        if clip:
            self.text.setFocus()
            self.text.insertPlainText(clip)

    def _sample(self) -> None:
        self.text.setPlainText(SAMPLE)

    def _clear(self) -> None:
        self.text.clear()

    # ------------------------------------------------------------------ output actions
    def _default_dir(self) -> Path:
        for folder in (Path.home() / "Documents", Path.home()):
            if folder.is_dir():
                return folder
        return Path.cwd()

    def _export(self, fmt: str) -> None:
        if not self.model.table.people:
            return
        suggested = str(self._default_dir() / f"people.{fmt}")
        path, _ = QFileDialog.getSaveFileName(self, "Save table", suggested, _FILTERS[fmt])
        if not path:
            return
        path = Path(path)
        if path.suffix.lower() != f".{fmt}":
            path = path.with_name(path.name + f".{fmt}")
        self._save([(path, fmt)])

    def _export_all(self) -> None:
        if not self.model.table.people:
            return
        folder = QFileDialog.getExistingDirectory(self, "Choose a folder", str(self._default_dir()))
        if folder:
            self._save([(Path(folder) / f"people.{fmt}", fmt) for fmt in FORMATS])

    def _save(self, targets: list[tuple[Path, str]]) -> None:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for path, fmt in targets:
                save(self.model.table, path, self.model.lang, fmt)
        except OSError as e:
            self.toast.show_message(f"Couldn't save: {e.strerror or e}. Is the file open in another program?")
            return
        finally:
            QApplication.restoreOverrideCursor()
        first = targets[0][0]
        what = first.name if len(targets) == 1 else f"{len(targets)} files"
        self.toast.show_message(f"Saved {what}", "Show in folder", lambda: _reveal(first))

    def _copy(self) -> None:
        table = self.model.table
        if not table.people:
            return
        lines = ["\t".join(defuse(t) for t in table.titles(self.model.lang))]
        lines += ["\t".join(defuse(v.replace("\t", " ")) for v in row) for row in table.rows(self.model.lang)]
        QGuiApplication.clipboard().setText("\n".join(lines))
        self.toast.show_message("Copied. Paste it straight into Excel or Google Sheets.")

    def showEvent(self, event) -> None:  # noqa: ANN001 - Qt event
        super().showEvent(event)
        dark_title_bar(self)


def _reveal(path: Path) -> None:
    if sys.platform == "win32" and path.exists():
        import subprocess  # nosec B404

        # Full path to Explorer, and a list of arguments with no shell: nothing in the file name can run.
        explorer = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "explorer.exe"
        subprocess.Popen([str(explorer), "/select,", str(path.resolve())])  # nosec B603
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))


def _show_errors(app: QApplication) -> None:
    """Show an unexpected error in the window: the Windows download has no console to print one to."""
    showing = False

    def show(kind, error, trace) -> None:
        nonlocal showing
        if sys.stderr:
            sys.__excepthook__(kind, error, trace)
        if not showing and QThread.currentThread() is app.thread():  # one at a time, and only from the window's thread
            showing = True
            QMessageBox.critical(None, "Something went wrong",
                                 f"That did not work because of an unexpected error:\n\n{kind.__name__}: {error}")
            showing = False

    sys.excepthook = show


def run() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Rowify")
    _show_errors(app)
    app.setStyle("Fusion")
    app.setStyleSheet(theme.STYLE_SHEET)
    app.setWindowIcon(app_icon())
    window = MainWindow()
    window.show()
    return app.exec()

