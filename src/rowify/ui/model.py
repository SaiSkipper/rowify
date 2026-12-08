"""Connects a Rowify ``Table`` to Qt's table view: shows values, warnings and lets cells be edited."""

from __future__ import annotations

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QPersistentModelIndex, Qt, Signal
from PySide6.QtGui import QBrush, QColor

from ..core import Table
from . import theme

_Index = QModelIndex | QPersistentModelIndex


class PeopleModel(QAbstractTableModel):
    edited = Signal()  # a cell changed: counts and warnings may have changed too

    def __init__(self) -> None:
        super().__init__()
        self.table = Table([], [])
        self.lang = "en"

    def set_table(self, table: Table, lang: str) -> None:
        self.beginResetModel()
        self.table, self.lang = table, lang
        self.endResetModel()

    def set_lang(self, lang: str) -> None:
        self.lang = lang
        if self.rowCount():
            self.dataChanged.emit(self.index(0, 0), self.index(self.rowCount() - 1, self.columnCount() - 1))
        self.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, max(0, self.columnCount() - 1))

    # ------------------------------------------------------------------ Qt model interface
    def rowCount(self, parent: _Index = QModelIndex()) -> int:  # noqa: B008 - Qt's own signature
        return 0 if parent.isValid() else len(self.table.people)

    def columnCount(self, parent: _Index = QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(self.table.columns)

    def data(self, index: _Index, role: int = Qt.ItemDataRole.DisplayRole) -> object:
        if not index.isValid():
            return None
        row, key = index.row(), self.table.columns[index.column()].key
        issue = self.table.people[row].issues.get(key)
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            return self.table.text(row, key, self.lang)
        if role == Qt.ItemDataRole.ToolTipRole:
            return f"⚠ {issue}" if issue else None
        if role == Qt.ItemDataRole.BackgroundRole and issue:
            return QBrush(QColor(theme.WARN_BG))
        if role == Qt.ItemDataRole.ForegroundRole and issue:
            return QBrush(QColor(theme.WARNING))
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeading)
        return None

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole) -> object:
        if orientation == Qt.Orientation.Horizontal:
            if role == Qt.ItemDataRole.DisplayRole and section < len(self.table.columns):
                return self.table.columns[section].title(self.lang)
            if role == Qt.ItemDataRole.ToolTipRole and section < len(self.table.columns):
                column = self.table.columns[section]
                return "A label from your text" if column.custom else None
        elif role == Qt.ItemDataRole.DisplayRole:
            return str(section + 1)
        elif role == Qt.ItemDataRole.ToolTipRole and section < len(self.table.people):
            return "Read from:\n" + self.table.people[section].source[:600]
        return None

    def flags(self, index: _Index) -> Qt.ItemFlag:
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEditable

    def setData(self, index: _Index, value: object, role: int = Qt.ItemDataRole.EditRole) -> bool:
        if not index.isValid() or role != Qt.ItemDataRole.EditRole:
            return False
        row = index.row()
        self.table.set_text(row, self.table.columns[index.column()].key, str(value))
        # The age can follow a new birth date, so refresh the whole row.
        self.dataChanged.emit(self.index(row, 0), self.index(row, self.columnCount() - 1))
        self.edited.emit()
        return True
