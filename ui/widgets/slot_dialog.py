from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from config import COLORS
from i18n import tr
from modules.files.backup import slot_display_name
from ui.styles import STYLES

DIALOG_STYLES = f"""
QDialog {{ background-color: {COLORS['bg_main']}; }}
QLabel {{ color: {COLORS['text_primary']}; background: transparent; }}
QScrollArea {{ border: none; background: transparent; }}
QPushButton {{ background-color: {COLORS['accent']}; color: #FFFFFF; border: none;
               border-radius: 6px; padding: 8px 18px; font-size: 12px; font-weight: 600; }}
QPushButton:hover {{ background-color: {COLORS['accent_hover']}; }}
QPushButton#secondary {{ background-color: {COLORS['bg_card']}; color: {COLORS['text_primary']};
                          border: 1px solid #3A3A42; }}
QPushButton#secondary:hover {{ background-color: {COLORS['bg_hover']}; }}
QScrollBar:vertical {{ background-color: {COLORS['bg_main']}; width: 10px; border-radius: 5px; }}
QScrollBar::handle:vertical {{ background-color: {COLORS['bg_card']}; border-radius: 5px; }}
"""


class SlotDialog(QDialog):
    slot_selected = Signal(str)

    def __init__(self, map_name: str, slots: list[str], states: dict, suggested: str, parent=None):
        super().__init__(parent)
        self._map_name = map_name
        self._states = states
        self._suggested = suggested
        self.setWindowTitle(tr("slots.title"))
        self.resize(640, 560)
        self.setMinimumWidth(560)
        self.setStyleSheet(DIALOG_STYLES + STYLES)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        title = QLabel(tr("slots.map", name=map_name))
        title.setWordWrap(True)
        title.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 15px; font-weight: 700;"
        )
        root.addWidget(title)

        hint = QLabel(tr("slots.hint"))
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 11px;")
        root.addWidget(hint)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        list_layout = QVBoxLayout(container)
        list_layout.setContentsMargins(0, 0, 0, 0)
        list_layout.setSpacing(6)

        ordered = sorted(
            slots,
            key=lambda slot: (0 if slot == suggested else 1, slot_display_name(slot).lower()),
        )
        for slot in ordered:
            list_layout.addWidget(self._row(slot))
        list_layout.addStretch()
        scroll.setWidget(container)
        scroll.setMinimumHeight(300)
        root.addWidget(scroll, 1)

        bottom = QHBoxLayout()
        bottom.addStretch()
        cancel_btn = QPushButton(tr("slots.cancel"))
        cancel_btn.setObjectName("secondary")
        cancel_btn.setMinimumHeight(34)
        cancel_btn.clicked.connect(self.reject)
        bottom.addWidget(cancel_btn)
        root.addLayout(bottom)

    def _row(self, slot: str) -> QWidget:
        state = self._states.get(slot)
        label = ""
        tone = "muted"
        if isinstance(state, dict):
            label = str(state.get("label") or "")
            tone = str(state.get("tone") or "muted")
        elif state:
            label = str(state)
            tone = "warn"

        row = QWidget()
        row.setObjectName("slotRow")
        row.setStyleSheet(
            f"#slotRow {{ background-color: {COLORS['bg_card']}; border-radius: 10px;"
            f" border: 1px solid {COLORS['accent']}; }}"
            if slot == self._suggested
            else f"#slotRow {{ background-color: {COLORS['bg_sidebar']}; border-radius: 10px;"
            f" border: 1px solid #262C37; }}"
        )
        layout = QHBoxLayout(row)
        layout.setContentsMargins(14, 10, 12, 10)
        layout.setSpacing(12)

        text = QVBoxLayout()
        text.setSpacing(2)
        name = QLabel(slot_display_name(slot))
        name.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 13px; font-weight: 600;"
        )
        text.addWidget(name)

        if label:
            color = COLORS["warning"] if tone == "warn" else COLORS["text_secondary"]
            status = QLabel(label)
            status.setStyleSheet(f"color: {color}; font-size: 11px;")
        else:
            status = QLabel(tr("slots.free"))
            status.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 11px;")
        text.addWidget(status)
        layout.addLayout(text, 1)

        if slot == self._suggested:
            badge = QLabel(tr("slots.recommended"))
            badge.setStyleSheet(
                f"color: {COLORS['accent_hover']}; font-size: 10px; font-weight: 700;"
            )
            layout.addWidget(badge, 0, Qt.AlignVCenter)

        use_btn = QPushButton(tr("slots.use"))
        use_btn.setMinimumHeight(30)
        use_btn.setCursor(Qt.PointingHandCursor)
        use_btn.clicked.connect(lambda _checked=False, s=slot: self._choose(s))
        layout.addWidget(use_btn)
        return row

    def _choose(self, slot: str) -> None:
        self.slot_selected.emit(slot)
        self.accept()
