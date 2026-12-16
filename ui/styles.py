from config import COLORS

STYLES = f"""
QMainWindow, QWidget {{
    background-color: {COLORS['bg_main']};
    color: {COLORS['text_primary']};
    font-family: "Segoe UI Variable Text", "Inter", "Segoe UI", sans-serif;
    font-size: 13px;
}}

QPushButton {{
    background-color: {COLORS['accent']};
    color: #FFFFFF;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 9px 16px;
    font-weight: 650;
    font-size: 13px;
}}
QPushButton:hover {{ background-color: {COLORS['accent_hover']}; }}
QPushButton:pressed {{ background-color: #2568C8; }}
QPushButton:disabled {{ background-color: {COLORS['bg_hover']}; color: {COLORS['text_secondary']}; }}
QPushButton:focus-visible {{ border: 1px solid #A8CCFF; }}

QPushButton#secondaryBtn, QPushButton#secondary {{
    background-color: {COLORS['bg_card']};
    color: {COLORS['text_primary']};
    border: 1px solid #333A47;
}}
QPushButton#secondaryBtn:hover, QPushButton#secondary:hover {{
    background-color: {COLORS['bg_hover']}; border-color: {COLORS['accent']};
}}

QLineEdit {{
    background-color: {COLORS['bg_card']}; color: {COLORS['text_primary']};
    border: 1px solid #303744; border-radius: 10px; padding: 9px 14px;
    font-size: 13px; selection-background-color: {COLORS['accent']};
}}
QLineEdit:hover {{ border-color: #465163; }}
QLineEdit:focus {{ border-color: {COLORS['accent']}; background-color: #242A35; }}

QComboBox {{
    background-color: {COLORS['bg_card']}; color: {COLORS['text_primary']};
    border: 1px solid #303744; border-radius: 10px; padding: 8px 14px; font-size: 13px;
}}
QComboBox:hover {{ background-color: {COLORS['bg_hover']}; border-color: #465163; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{
    background-color: {COLORS['bg_card']}; color: {COLORS['text_primary']};
    border: 1px solid #333A47; border-radius: 8px; padding: 4px; outline: none;
    selection-background-color: {COLORS['accent']}; selection-color: #FFFFFF;
}}
QComboBox QAbstractItemView::item {{
    min-height: 26px; padding: 2px 8px; border-radius: 5px;
}}

QCheckBox {{ color: {COLORS['text_primary']}; spacing: 9px; }}
QCheckBox::indicator {{
    width: 18px; height: 18px; border-radius: 5px;
    border: 1px solid #465163; background-color: {COLORS['bg_card']};
}}
QCheckBox::indicator:hover {{ border-color: {COLORS['accent']}; }}
QCheckBox::indicator:checked {{ background-color: {COLORS['accent']}; border-color: {COLORS['accent']}; }}

#sidebar {{
    background-color: {COLORS['bg_sidebar']};
    border-right: 1px solid #262C37;
}}

#topbar {{
    background-color: {COLORS['bg_sidebar']};
    border-bottom: 1px solid #262C37;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background-color: #384050;
    border-radius: 5px;
    min-height: 32px;
}}
QScrollBar::handle:vertical:hover {{
    background-color: {COLORS['accent']};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}

QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background-color: #384050;
    border-radius: 5px;
    min-width: 32px;
}}
QScrollBar::handle:horizontal:hover {{
    background-color: {COLORS['accent']};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: transparent;
}}

QLabel {{
    color: {COLORS['text_primary']};
    background: transparent;
}}
QLabel#secondaryLabel {{
    color: {COLORS['text_secondary']};
}}

QFrame {{
    border: none;
}}

QTabWidget::pane {{
    border: none;
    background-color: {COLORS['bg_main']};
}}
QTabBar::tab {{
    background-color: {COLORS['bg_sidebar']};
    color: {COLORS['text_secondary']};
    padding: 8px 16px;
    border: none;
}}
QTabBar::tab:selected {{
    background-color: {COLORS['bg_main']};
    color: {COLORS['text_primary']};
    border-bottom: 3px solid {COLORS['accent']};
}}
QTabBar::tab:hover {{
    background-color: {COLORS['bg_hover']};
}}

QProgressBar {{
    background-color: {COLORS['bg_hover']};
    border: none;
    border-radius: 3px;
    height: 5px;
}}
QProgressBar::chunk {{
    background-color: {COLORS['accent']};
    border-radius: 3px;
}}

QDialog {{
    background-color: {COLORS['bg_main']};
}}

QToolTip {{
    background-color: #242A35;
    color: {COLORS['text_primary']};
    border: 1px solid #333A47;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 12px;
}}

QStatusBar {{
    background-color: {COLORS['bg_sidebar']};
    color: {COLORS['text_primary']};
    border-top: 1px solid #262C37;
}}

QMessageBox {{
    background-color: {COLORS['bg_main']};
}}
QMessageBox QLabel {{
    color: {COLORS['text_primary']};
}}
QMessageBox QPushButton {{
    min-width: 80px;
}}
"""
