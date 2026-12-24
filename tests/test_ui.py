"""The window end to end: type text, get a table, edit a cell, copy, switch language."""

import pytest

pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QEventLoop, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from rowify.ui.main_window import MainWindow  # noqa: E402


def wait_for(condition, ms: int = 5000) -> None:
    loop = QEventLoop()
    timer = QTimer(interval=20)
    timer.timeout.connect(lambda: condition() and loop.quit())
    timer.start()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()
    timer.stop()


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app):
    w = MainWindow()
    w.show()
    yield w
    w.close()


def test_typing_text_builds_the_table(window):
    window.text.setPlainText("Name: Ann\nAge: 30\n\nName: Bob\nAge: 41\nNotes: =1+1")
    wait_for(lambda: window.model.rowCount() == 2)
    assert window.model.rowCount() == 2
    assert window.people_chip.text() == "2 people"
    assert window.export_button.isEnabled()


def test_editing_a_cell_updates_counts(window):
    window.text.setPlainText("Name: Ann\nAge: 30\nDate of birth: 1990-01-01")
    wait_for(lambda: window.model.rowCount() == 1)
    assert window.warn_chip.isVisibleTo(window)  # 30 doesn't match 1990
    age = window.model.index(0, [c.key for c in window.model.table.columns].index("age"))
    window.model.setData(age, "36")
    assert not window.warn_chip.isVisibleTo(window)


def test_copy_is_safe_to_paste_into_excel(window):
    window.text.setPlainText("Name: Eve\nNotes: =HYPERLINK(1)")
    wait_for(lambda: window.model.rowCount() == 1)
    window._copy()
    assert "'=HYPERLINK(1)" in QGuiApplication.clipboard().text()


def test_language_switch_and_clear(window):
    window.text.setPlainText("الاسم: هدى\nالحالة الاجتماعية: متزوجة")
    wait_for(lambda: window.model.rowCount() == 1)
    assert window.model.headerData(0, Qt.Orientation.Horizontal) == "الاسم"
    window._lang_group.buttons()[2].click()  # English
    assert window.model.data(window.model.index(0, 1)) == "Married"
    window._clear()
    wait_for(lambda: window.model.rowCount() == 0)
    assert not window.export_button.isEnabled()


def test_an_unexpected_error_is_shown_once(monkeypatch):
    import sys

    from PySide6.QtWidgets import QApplication, QMessageBox

    from rowify.ui.main_window import _show_errors

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)  # put back afterwards
    _show_errors(app)
    shown = []

    def critical(parent, title, text):
        shown.append(text)
        sys.excepthook(ValueError, ValueError("odd file"), None)  # it repeats while the message is open

    monkeypatch.setattr(QMessageBox, "critical", critical)
    sys.excepthook(ValueError, ValueError("odd file"), None)
    assert len(shown) == 1 and "ValueError: odd file" in shown[0]
