from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from config import COLORS
from i18n import tr
from modules.files.backup import slot_display_name
from ui.styles import STYLES

DIALOG_STYLES = f"""
QDialog {{ background-color: {COLORS['bg_main']}; }}
QLabel {{ background: transparent; }}
QScrollArea {{ border: 1px solid #262C37; border-radius: 10px; background-color: {COLORS['bg_sidebar']}; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{
    background: transparent;
    color: {COLORS['text_secondary']};
    padding: 9px 18px;
    border-bottom: 2px solid transparent;
    font-weight: 600;
}}
QTabBar::tab:selected {{
    color: {COLORS['text_primary']};
    border-bottom: 2px solid {COLORS['accent']};
}}
QComboBox {{
    background-color: {COLORS['bg_card']};
    border: 1px solid #303744;
    border-radius: 8px;
    padding: 5px 10px;
    min-width: 160px;
}}
QComboBox:hover {{ border-color: {COLORS['accent']}; }}
QComboBox QAbstractItemView {{
    background-color: {COLORS['bg_card']};
    selection-background-color: {COLORS['accent']};
}}
"""

CODE_STYLE = (
    "color: {text}; font-size: 40px; font-weight: 800; letter-spacing: 8px;"
    " padding: 14px; background-color: {card}; border-radius: 12px;"
)

INPUT_STYLE = (
    "QLineEdit {{ font-size: 22px; font-weight: 700; letter-spacing: 8px;"
    " background-color: {card}; border: 1px solid #303744; border-radius: 10px;"
    " padding: 8px 16px; }}"
    "QLineEdit:focus {{ border-color: {accent}; }}"
)

HINT_STYLE = "color: {muted}; font-size: 12px;"


class MapChoiceRow(QWidget):
    def __init__(
        self, entry: dict, slots: list[str], checked: bool = True, parent: QWidget | None = None
    ):
        super().__init__(parent)
        self.entry = entry
        self.setStyleSheet(
            f"MapChoiceRow {{ background-color: {COLORS['bg_card']}; border-radius: 8px; }}"
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(10)

        self.checkbox = QCheckBox(str(entry.get("name") or entry.get("id")))
        self.checkbox.setChecked(checked)
        self.checkbox.setStyleSheet(
            f"QCheckBox {{ color: {COLORS['text_primary']}; font-size: 13px; font-weight: 600; }}"
        )
        layout.addWidget(self.checkbox, 1)

        self.slot_combo = QComboBox()
        self.slot_combo.addItem(tr("room.slot.auto"), "")
        for slot in slots:
            self.slot_combo.addItem(slot_display_name(slot), slot)
        preset = str(entry.get("slot") or "")
        index = self.slot_combo.findData(preset)
        if index >= 0:
            self.slot_combo.setCurrentIndex(index)
        self.slot_combo.currentIndexChanged.connect(self._sync_enabled)
        layout.addWidget(self.slot_combo)
        self._sync_enabled()

    def _sync_enabled(self, *_args) -> None:
        self.slot_combo.setEnabled(self.checkbox.isChecked())
        self.checkbox.toggled.connect(self.slot_combo.setEnabled)

    def is_checked(self) -> bool:
        return self.checkbox.isChecked()

    def selected_slot(self) -> str:
        return str(self.slot_combo.currentData() or "")


class RoomDialog(QDialog):
    create_requested = Signal()
    join_requested = Signal(str)
    join_address_requested = Signal(str)
    install_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(tr("room.title"))
        self.resize(700, 620)
        self.setStyleSheet(STYLES + DIALOG_STYLES)
        self._host_rows: list[MapChoiceRow] = []
        self._join_rows: list[MapChoiceRow] = []
        self._build()

    def _hint(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setWordWrap(True)
        label.setStyleSheet(HINT_STYLE.format(muted=COLORS["text_secondary"]))
        return label

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_host_tab(), tr("room.tab.host"))
        self.tabs.addTab(self._build_join_tab(), tr("room.tab.join"))
        root.addWidget(self.tabs, 1)

        footer = QHBoxLayout()
        footer.addStretch()
        close_btn = QPushButton(tr("room.close"))
        close_btn.setObjectName("secondary")
        close_btn.setMinimumHeight(36)
        close_btn.clicked.connect(self.reject)
        footer.addWidget(close_btn)
        root.addLayout(footer)

    def _build_host_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(10)

        layout.addWidget(self._hint(tr("room.host.hint")))

        self.code_label = QLabel("----")
        self.code_label.setAlignment(Qt.AlignCenter)
        self.code_label.setStyleSheet(
            CODE_STYLE.format(text=COLORS["text_primary"], card=COLORS["bg_card"])
        )
        layout.addWidget(self.code_label)

        code_row = QHBoxLayout()
        self.create_btn = QPushButton(tr("room.create"))
        self.create_btn.setMinimumHeight(36)
        self.create_btn.clicked.connect(self.create_requested.emit)
        code_row.addWidget(self.create_btn)

        self.copy_btn = QPushButton(tr("room.copy"))
        self.copy_btn.setObjectName("secondary")
        self.copy_btn.setMinimumHeight(36)
        self.copy_btn.clicked.connect(self._copy_code)
        self.copy_btn.setEnabled(False)
        code_row.addWidget(self.copy_btn)
        code_row.addStretch()
        layout.addLayout(code_row)

        self.host_status = QLabel(tr("room.host.idle"))
        self.host_status.setWordWrap(True)
        self.host_status.setStyleSheet(HINT_STYLE.format(muted=COLORS["text_secondary"]))
        layout.addWidget(self.host_status)

        self.host_address = QLabel("")
        self.host_address.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 11px;")
        self.host_address.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.host_address)

        layout.addWidget(QLabel(tr("room.shared_maps")))
        self.host_scroll, self.host_container, self.host_layout = self._make_scroll()
        layout.addWidget(self.host_scroll, 1)

        players_row = QHBoxLayout()
        players_row.addWidget(QLabel(tr("room.players")))
        self.players_label = QLabel("")
        self.players_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 12px;"
        )
        players_row.addWidget(self.players_label, 1)
        layout.addLayout(players_row)
        return page

    def _build_join_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(10)

        layout.addWidget(self._hint(tr("room.join.hint")))

        code_row = QHBoxLayout()
        self.code_input = QLineEdit()
        self.code_input.setPlaceholderText(tr("room.code.placeholder"))
        self.code_input.setMinimumHeight(44)
        self.code_input.setMaxLength(4)
        self.code_input.setAlignment(Qt.AlignCenter)
        self.code_input.setStyleSheet(
            INPUT_STYLE.format(card=COLORS["bg_card"], accent=COLORS["accent"])
        )
        self.code_input.textChanged.connect(self._sanitize_code)
        self.code_input.returnPressed.connect(self._emit_join)
        code_row.addWidget(self.code_input, 1)

        self.join_btn = QPushButton(tr("room.connect"))
        self.join_btn.setMinimumHeight(44)
        self.join_btn.clicked.connect(self._emit_join)
        code_row.addWidget(self.join_btn)
        layout.addLayout(code_row)

        self.address_row = QWidget()
        address_layout = QHBoxLayout(self.address_row)
        address_layout.setContentsMargins(0, 0, 0, 0)
        self.address_input = QLineEdit()
        self.address_input.setPlaceholderText(tr("room.address.placeholder"))
        self.address_input.setMinimumHeight(36)
        self.address_input.returnPressed.connect(self._emit_address)
        address_layout.addWidget(self.address_input, 1)
        self.address_btn = QPushButton(tr("room.connect"))
        self.address_btn.setObjectName("secondary")
        self.address_btn.setMinimumHeight(36)
        self.address_btn.clicked.connect(self._emit_address)
        address_layout.addWidget(self.address_btn)
        self.address_row.hide()
        layout.addWidget(self.address_row)

        self.join_status = QLabel(tr("room.join.idle"))
        self.join_status.setWordWrap(True)
        self.join_status.setStyleSheet(HINT_STYLE.format(muted=COLORS["text_secondary"]))
        layout.addWidget(self.join_status)

        self.warning_label = QLabel("")
        self.warning_label.setWordWrap(True)
        self.warning_label.setStyleSheet(f"color: {COLORS['warning']}; font-size: 12px;")
        self.warning_label.hide()
        layout.addWidget(self.warning_label)

        self.join_scroll, self.join_container, self.join_layout = self._make_scroll()
        layout.addWidget(self.join_scroll, 1)

        self.install_btn = QPushButton(tr("room.install"))
        self.install_btn.setMinimumHeight(38)
        self.install_btn.setEnabled(False)
        self.install_btn.clicked.connect(self.install_requested.emit)
        layout.addWidget(self.install_btn)
        return page

    @staticmethod
    def _make_scroll() -> tuple[QScrollArea, QWidget, QVBoxLayout]:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        layout.addStretch()
        scroll.setWidget(container)
        return scroll, container, layout

    @staticmethod
    def _clear_layout(layout: QVBoxLayout, rows: list[MapChoiceRow]) -> None:
        for row in rows:
            layout.removeWidget(row)
            row.hide()
            row.deleteLater()
        rows.clear()

    def set_host_maps(self, entries: list[dict], slots: list[str]) -> None:
        self._clear_layout(self.host_layout, self._host_rows)
        for entry in entries:
            row = MapChoiceRow(entry, slots, checked=True)
            self.host_layout.insertWidget(self.host_layout.count() - 1, row)
            self._host_rows.append(row)

    def host_selection(self) -> list[tuple[str, str]]:
        return [
            (str(row.entry.get("id")), row.selected_slot())
            for row in self._host_rows
            if row.is_checked()
        ]

    def _sanitize_code(self, text: str) -> None:
        from modules.room import CODE_ALPHABET

        clean = "".join(ch for ch in text.upper() if ch in CODE_ALPHABET)[:4]
        if clean != text:
            self.code_input.setText(clean)

    def _emit_join(self) -> None:
        code = self.code_input.text().strip()
        if code:
            self.join_requested.emit(code)

    def _emit_address(self) -> None:
        address = self.address_input.text().strip()
        if address:
            self.join_address_requested.emit(address)

    def _copy_code(self) -> None:
        clipboard = QGuiApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self.code_label.text())
        self.copy_btn.setText(tr("room.copied"))
        self.copy_btn.setEnabled(False)

    def set_host_code(self, code: str, address: str = "") -> None:
        self.code_label.setText(code)
        self.copy_btn.setEnabled(True)
        self.copy_btn.setText(tr("room.copy"))
        self.host_status.setText(tr("room.host.running"))
        if address:
            self.host_address.setText(tr("room.host.address", address=address))

    def set_host_error(self, message: str) -> None:
        self.host_status.setText(message)
        self.copy_btn.setEnabled(False)

    def set_players(self, players: dict) -> None:
        if not players:
            self.players_label.setText(tr("room.no_players"))
            return
        parts = [f"{name} · {state}" for name, state in sorted(players.items())]
        self.players_label.setText(", ".join(parts))

    def set_join_status(self, message: str, offer_address: bool = False) -> None:
        self.join_status.setText(message)
        if offer_address:
            self.address_row.show()
        else:
            self.address_row.hide()

    def set_room_maps(self, maps: list[dict], slots: list[str]) -> None:
        self._clear_layout(self.join_layout, self._join_rows)
        for entry in maps:
            row = MapChoiceRow(entry, slots, checked=True)
            self.join_layout.insertWidget(self.join_layout.count() - 1, row)
            self._join_rows.append(row)

        occupied = sum(1 for entry in maps if entry.get("occupied"))
        if occupied:
            self.warning_label.setText(tr("room.warning.replace", count=occupied))
            self.warning_label.show()
        else:
            self.warning_label.hide()
        self.install_btn.setEnabled(bool(maps))

    def join_selection(self) -> list[tuple[str, str]]:
        return [
            (str(row.entry.get("id")), row.selected_slot())
            for row in self._join_rows
            if row.is_checked()
        ]

    def set_install_enabled(self, enabled: bool) -> None:
        self.install_btn.setEnabled(enabled)

    def set_installing(self, text: str) -> None:
        self.install_btn.setText(text)
        self.install_btn.setEnabled(False)

    def reset_install(self) -> None:
        self.install_btn.setText(tr("room.install"))
        self.install_btn.setEnabled(True)
