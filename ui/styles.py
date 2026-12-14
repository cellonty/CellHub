from config import COLORS

STYLES = f"""
QMainWindow, QWidget {{
    background-color: {COLORS['bg_main']};
    color: {COLORS['text_primary']};
    font-family: "Segoe UI Variable Text", "Inter", "Segoe UI", sans-serif;
    font-size: 13px;
}}

#sidebar {{
    background-color: {COLORS['bg_sidebar']};
    border-right: 1px solid {COLORS['bg_card']};
}}

#topbar {{
    background-color: {COLORS['bg_sidebar']};
    border-bottom: 1px solid {COLORS['bg_card']};
}}

QPushButton {{
    background-color: {COLORS['accent']};
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: 600;
    font-size: 13px;
}}
QPushButton:hover {{
    background-color: {COLORS['accent_hover']};
}}
QPushButton:pressed {{
    background-color: #0063C1;
}}
QPushButton:disabled {{
    background-color: {COLORS['bg_hover']};
    color: {COLORS['text_secondary']};
}}

QPushButton#secondaryBtn {{
    background-color: {COLORS['bg_card']};
    color: {COLORS['text_primary']};
    border: 1px solid #34343B;
}}
QPushButton#secondaryBtn:hover {{
    background-color: {COLORS['bg_hover']};
    border-color: {COLORS['accent']};
}}

QLineEdit {{
    background-color: {COLORS['bg_card']};
    color: {COLORS['text_primary']};
    border: 1px solid #2E2E35;
    border-radius: 18px;
    padding: 8px 16px;
    font-size: 13px;
    selection-background-color: {COLORS['accent']};
}}
QLineEdit:hover {{
    border-color: #3A3A42;
}}
QLineEdit:focus {{
    border-color: {COLORS['accent']};
    background-color: #24242A;
}}

QComboBox {{
    background-color: {COLORS['bg_card']};
    color: {COLORS['text_primary']};
    border: 1px solid #2E2E35;
    border-radius: 18px;
    padding: 6px 14px;
    font-size: 13px;
}}
QComboBox:hover {{
    background-color: {COLORS['bg_hover']};
    border-color: #3A3A42;
}}
QComboBox::drop-down {{
    border: none;
    width: 24px;
}}
QComboBox QAbstractItemView {{
    background-color: {COLORS['bg_card']};
    color: {COLORS['text_primary']};
    border: 1px solid #34343B;
    border-radius: 8px;
    padding: 4px;
    outline: none;
    selection-background-color: {COLORS['accent']};
    selection-color: #FFFFFF;
}}
QComboBox QAbstractItemView::item {{
    min-height: 26px;
    padding: 2px 8px;
    border-radius: 5px;
}}

QCheckBox {{
    color: {COLORS['text_primary']};
    spacing: 8px;
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #3A3A42;
    background-color: {COLORS['bg_card']};
}}
QCheckBox::indicator:hover {{
    border-color: {COLORS['accent']};
}}
QCheckBox::indicator:checked {{
    background-color: {COLORS['accent']};
    border-color: {COLORS['accent']};
}}

QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background-color: #33333A;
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
    background-color: #33333A;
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
    background-color: #24242A;
    color: {COLORS['text_primary']};
    border: 1px solid #34343B;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 12px;
}}

QStatusBar {{
    background-color: {COLORS['bg_sidebar']};
    color: {COLORS['text_primary']};
    border-top: 1px solid {COLORS['bg_card']};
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
