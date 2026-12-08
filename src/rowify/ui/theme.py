"""Colours and the Qt style sheet. Change the look of the whole app here."""

from __future__ import annotations

BG = "#0E1113"
PANEL = "#14181B"
CARD = "#191E22"
CARD_HOVER = "#20272C"
BORDER = "#262E34"
TEXT = "#E8EEF0"
MUTED = "#8C989E"
SUBTLE = "#5C676D"
ACCENT = "#2DD4A7"
ACCENT_2 = "#22B8CF"
WARNING = "#FFB547"
WARN_BG = "#3A2E17"
DANGER = "#FF5C6C"

FONT = "Segoe UI Variable Text, Segoe UI, Inter, Tahoma, sans-serif"

STYLE_SHEET = f"""
* {{ font-family: {FONT}; color: {TEXT}; font-size: 10pt; outline: none; }}
QMainWindow, #root {{ background: {BG}; }}
QToolTip {{ background: {CARD}; color: {TEXT}; border: 1px solid {BORDER}; padding: 6px 8px; border-radius: 6px; }}

#brand {{ font-size: 17pt; font-weight: 800; }}
#brandSub {{ color: {MUTED}; font-size: 9.5pt; }}
#panelTitle {{ font-size: 11.5pt; font-weight: 700; }}
#muted {{ color: {MUTED}; }}
#subtle {{ color: {SUBTLE}; font-size: 9pt; }}

#panel {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 16px; }}

QPlainTextEdit {{
    background: transparent; border: none; font-size: 11pt; padding: 4px;
    selection-background-color: #1d5c4c; selection-color: {TEXT};
}}

QPushButton {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; padding: 7px 13px; font-weight: 600;
}}
QPushButton:hover {{ background: {CARD_HOVER}; border-color: #34404a; }}
QPushButton:pressed {{ background: {PANEL}; }}
QPushButton:disabled {{ color: {SUBTLE}; }}
QPushButton::menu-indicator {{ image: none; width: 0; }}
#primaryButton {{
    border: none; border-radius: 12px; padding: 9px 20px; font-size: 10.5pt; font-weight: 700; color: #06231b;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {ACCENT}, stop:1 {ACCENT_2});
}}
#primaryButton:hover {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #4ee3bb, stop:1 #45c8db); }}
#primaryButton:disabled {{ background: {CARD}; color: {SUBTLE}; }}
#ghostButton {{ background: transparent; border: none; color: {MUTED}; padding: 6px 10px; }}
#ghostButton:hover {{ color: {TEXT}; background: {CARD}; }}

#segment {{ background: transparent; border: 1px solid {BORDER}; padding: 6px 14px; border-radius: 0; color: {MUTED}; }}
#segment:checked {{ background: {CARD_HOVER}; color: {TEXT}; }}
#segment[first="true"] {{ border-top-left-radius: 10px; border-bottom-left-radius: 10px; border-right: none; }}
#segment[last="true"] {{ border-top-right-radius: 10px; border-bottom-right-radius: 10px; }}

#chip {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 11px; padding: 4px 11px; color: {MUTED}; font-weight: 600; }}
#chip[kind="good"] {{ color: {ACCENT}; border-color: #1f4a40; background: #13241f; }}
#chip[kind="warn"] {{ color: {WARNING}; border-color: #4d3c1c; background: #2a2216; }}

QMenu {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 8px 22px 8px 14px; border-radius: 6px; }}
QMenu::item:selected {{ background: {CARD_HOVER}; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 5px 8px; }}

QTableView {{
    background: {PANEL}; border: none; gridline-color: {BORDER};
    selection-background-color: #1d3a33; selection-color: {TEXT}; alternate-background-color: #161b1e;
}}
QTableView QLineEdit {{ background: {CARD}; border: 1px solid {ACCENT}; border-radius: 4px; padding: 2px 6px; }}
QHeaderView {{ background: {PANEL}; }}
QHeaderView::section {{
    background: {PANEL}; color: {MUTED}; border: none; border-bottom: 1px solid {BORDER};
    padding: 9px 10px; font-weight: 700; font-size: 9pt;
}}
QHeaderView::section:vertical {{ color: {SUBTLE}; padding: 0 8px; border-bottom: none; font-weight: 600; }}
QTableCornerButton::section {{ background: {PANEL}; border: none; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {BORDER}; border-radius: 4px; min-width: 30px; }}
QScrollBar::handle:hover {{ background: #34404a; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ width: 0; height: 0; background: none; }}

QSplitter::handle {{ background: transparent; width: 14px; }}

#toast {{ background: {CARD_HOVER}; border: 1px solid {BORDER}; border-radius: 12px; }}
#toast QLabel {{ font-weight: 600; }}
#dropOverlay {{ background: rgba(45, 212, 167, 28); border: 2px dashed {ACCENT}; border-radius: 16px; }}
#dropOverlay QLabel {{ font-size: 14pt; font-weight: 700; color: {ACCENT}; }}
#empty QLabel {{ color: {MUTED}; }}
#emptyTitle {{ font-size: 13pt; font-weight: 700; color: {TEXT}; }}
"""
