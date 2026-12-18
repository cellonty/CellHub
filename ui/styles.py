from __future__ import annotations

from config import COLORS, resource_path


def _asset(name: str) -> str:
    return resource_path("assets", name).as_posix()


def build_styles() -> str:
    c = COLORS
    check_icon = _asset("check.png")
    return f"""
QMainWindow, QDialog {{
    background-color: {c['bg_main']};
}}
QWidget {{
    color: {c['text_primary']};
    font-family: "Segoe UI Variable Text", "Inter", "Segoe UI", sans-serif;
    font-size: 13px;
}}
QLabel {{
    background: transparent;
    color: {c['text_primary']};
}}

QPushButton {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {c['accent_hover']}, stop:1 {c['accent']});
    color: {c['on_accent']};
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 9px 18px;
    font-weight: 650;
    font-size: 13px;
}}
QPushButton:hover {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #8FBBFF, stop:1 {c['accent_hover']});
}}
QPushButton:pressed {{ background: {c['accent_pressed']}; }}
QPushButton:disabled {{ background-color: {c['bg_hover']}; color: {c['text_muted']}; }}
QPushButton:focus {{ outline: none; }}

QPushButton#secondaryBtn, QPushButton#secondary {{
    background-color: {c['bg_card']};
    color: {c['text_primary']};
    border: 1px solid {c['border_strong']};
}}
QPushButton#secondaryBtn:hover, QPushButton#secondary:hover {{
    background-color: {c['bg_hover']};
    border-color: {c['accent']};
}}

QPushButton#ghostBtn {{
    background-color: transparent;
    color: {c['text_secondary']};
    border: 1px solid {c['border']};
}}
QPushButton#ghostBtn:hover {{
    background-color: {c['bg_hover']};
    color: {c['text_primary']};
    border-color: {c['border_strong']};
}}

QPushButton#dangerBtn {{
    background-color: transparent;
    color: {c['error']};
    border: 1px solid {c['border']};
}}
QPushButton#dangerBtn:hover {{
    background-color: {c['error_soft']};
    border-color: {c['error']};
}}

QLineEdit, QComboBox {{
    background-color: {c['bg_input']};
    color: {c['text_primary']};
    border: 1px solid {c['border']};
    border-radius: 10px;
    padding: 8px 12px;
    font-size: 13px;
    selection-background-color: {c['accent']};
    selection-color: {c['on_accent']};
}}
QLineEdit:hover, QComboBox:hover {{ border-color: {c['border_strong']}; }}
QLineEdit:focus, QComboBox:focus {{ border-color: {c['accent']}; }}
QLineEdit:read-only {{ color: {c['text_secondary']}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView {{
    background-color: {c['bg_card']};
    color: {c['text_primary']};
    border: 1px solid {c['border_strong']};
    border-radius: 10px;
    padding: 4px;
    outline: none;
    selection-background-color: {c['accent_soft']};
    selection-color: {c['text_primary']};
}}
QComboBox QAbstractItemView::item {{
    min-height: 28px;
    padding: 4px 10px;
    border-radius: 6px;
}}

QCheckBox {{
    color: {c['text_primary']};
    spacing: 10px;
}}
QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 5px;
    border: 1px solid {c['border_strong']};
    background-color: {c['bg_input']};
}}
QCheckBox::indicator:hover {{ border-color: {c['accent']}; }}
QCheckBox::indicator:checked {{
    background-color: {c['accent']};
    border-color: {c['accent']};
    image: url({check_icon});
}}

QScrollArea {{ background: transparent; border: none; }}

QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background-color: {c['scrollbar']};
    border-radius: 5px;
    min-height: 36px;
}}
QScrollBar::handle:vertical:hover {{ background-color: {c['accent']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}

QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background-color: {c['scrollbar']};
    border-radius: 5px;
    min-width: 36px;
}}
QScrollBar::handle:horizontal:hover {{ background-color: {c['accent']}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}

QProgressBar {{
    background-color: {c['bg_hover']};
    border: none;
    border-radius: 3px;
}}
QProgressBar::chunk {{
    background-color: {c['accent']};
    border-radius: 3px;
}}
QPushButton#downloadsDock {{
    background-color: {c['bg_sidebar']};
    color: {c['text_secondary']};
    border: 1px solid {c['border']};
    border-left: none;
    border-right: none;
    padding: 8px 18px;
    text-align: left;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#downloadsDock:hover {{
    background-color: {c['bg_hover']};
    color: {c['text_primary']};
}}
QPushButton#downloadsDock[active="true"] {{
    color: {c['link']};
    border-top-color: {c['accent']};
}}

QToolTip {{
    background-color: {c['bg_card_alt']};
    color: {c['text_primary']};
    border: 1px solid {c['border_strong']};
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
}}

QMessageBox {{ background-color: {c['bg_main']}; }}
QMessageBox QLabel {{ color: {c['text_primary']}; }}
QMessageBox QPushButton {{ min-width: 96px; }}

QMenu {{
    background-color: {c['bg_card']};
    color: {c['text_primary']};
    border: 1px solid {c['border_strong']};
    border-radius: 10px;
    padding: 6px;
}}
"""
