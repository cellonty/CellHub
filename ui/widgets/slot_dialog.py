from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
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
from ui.icons import icon, icon_size
from ui.styles import build_styles


def build_slot_styles() -> str:
    c = COLORS
    return f"""
#slotCard {{
    background-color: {c['bg_sidebar']};
    border: 1px solid {c['border']};
    border-radius: 12px;
}}
#slotCard[suggested="true"] {{
    background-color: {c['accent_soft']};
    border: 1px solid {c['accent']};
}}
#slotName {{
    color: {c['text_primary']};
    font-size: 14px;
    font-weight: 650;
}}
#slotStatus {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#slotStatusWarn {{
    color: {c['warning']};
    font-size: 12px;
    font-weight: 600;
}}
#slotBadge {{
    background-color: {c['accent']};
    color: {c['on_accent']};
    border-radius: 7px;
    padding: 3px 9px;
    font-size: 9px;
    font-weight: 800;
    letter-spacing: 0.6px;
}}
QPushButton#useButton {{
    background-color: {c['accent']};
    color: {c['on_accent']};
    border: none;
    border-radius: 8px;
    padding: 7px 16px;
    font-size: 12px;
    font-weight: 650;
}}
QPushButton#useButton:hover {{ background-color: {c['accent_hover']}; }}
QPushButton#cancelButton {{
    background-color: {c['bg_card']};
    color: {c['text_primary']};
    border: 1px solid {c['border_strong']};
    border-radius: 9px;
    padding: 8px 18px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#cancelButton:hover {{
    background-color: {c['bg_hover']};
    border-color: {c['accent']};
}}
"""


class SlotDialog(QDialog):
    slot_selected = Signal(str)

    def __init__(self, map_name: str, slots: list[str], states: dict, suggested: str, parent=None):
        super().__init__(parent)
        self._map_name = map_name
        self._states = states
        self._suggested = suggested
        self.setWindowTitle(tr("slots.title"))
        self.resize(660, 580)
        self.setMinimumWidth(560)
        self.setStyleSheet(build_styles() + build_slot_styles())

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(8)

        title = QLabel(tr("slots.map", name=map_name))
        title.setWordWrap(True)
        title.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 18px; font-weight: 800;"
        )
        root.addWidget(title)

        hint = QLabel(tr("slots.hint"))
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 12px;")
        root.addWidget(hint)
        root.addSpacing(8)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        list_layout = QVBoxLayout(container)
        list_layout.setContentsMargins(0, 0, 6, 0)
        list_layout.setSpacing(8)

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
        cancel_btn.setObjectName("cancelButton")
        cancel_btn.setMinimumHeight(36)
        cancel_btn.setCursor(Qt.PointingHandCursor)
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

        row = QFrame()
        row.setObjectName("slotCard")
        row.setProperty("suggested", "true" if slot == self._suggested else "false")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(16, 11, 12, 11)
        layout.setSpacing(12)

        text = QVBoxLayout()
        text.setSpacing(2)
        name = QLabel(slot_display_name(slot))
        name.setObjectName("slotName")
        text.addWidget(name)

        if label:
            status = QLabel(label)
            status.setObjectName("slotStatusWarn" if tone == "warn" else "slotStatus")
        else:
            status = QLabel(tr("slots.free"))
            status.setObjectName("slotStatus")
        text.addWidget(status)
        layout.addLayout(text, 1)

        if slot == self._suggested:
            badge = QLabel(tr("slots.recommended"))
            badge.setObjectName("slotBadge")
            layout.addWidget(badge, 0, Qt.AlignVCenter)

        use_btn = QPushButton(tr("slots.use"))
        use_btn.setObjectName("useButton")
        use_btn.setIcon(icon("check_white"))
        use_btn.setIconSize(icon_size(14))
        use_btn.setMinimumHeight(32)
        use_btn.setCursor(Qt.PointingHandCursor)
        use_btn.clicked.connect(lambda _checked=False, s=slot: self._choose(s))
        layout.addWidget(use_btn)
        return row

    def _choose(self, slot: str) -> None:
        self.slot_selected.emit(slot)
        self.accept()
