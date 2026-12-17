from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from config import COLORS
from i18n import tr

FAQ = [
    (
        "help.section.game",
        [
            ("help.game.q1", "help.game.a1"),
            ("help.game.q2", "help.game.a2"),
            ("help.game.q3", "help.game.a3"),
            ("help.game.q4", "help.game.a4"),
        ],
    ),
    (
        "help.section.problems",
        [
            ("help.problem.q1", "help.problem.a1"),
            ("help.problem.q2", "help.problem.a2"),
            ("help.problem.q3", "help.problem.a3"),
            ("help.problem.q4", "help.problem.a4"),
            ("help.problem.q5", "help.problem.a5"),
        ],
    ),
    (
        "help.section.data",
        [
            ("help.data.q1", "help.data.a1"),
            ("help.data.q2", "help.data.a2"),
            ("help.data.q3", "help.data.a3"),
        ],
    ),
]


class FaqEntry(QFrame):
    def __init__(self, question: str, answer: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setStyleSheet(
            f"FaqEntry {{ background-color: {COLORS['bg_card']}; border-radius: 10px; }}"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(6)

        self.question_label = QLabel(question)
        self.question_label.setWordWrap(True)
        self.question_label.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 13px; font-weight: 700;"
        )
        layout.addWidget(self.question_label)

        self.answer_label = QLabel(answer)
        self.answer_label.setWordWrap(True)
        self.answer_label.setTextFormat(Qt.RichText)
        self.answer_label.setOpenExternalLinks(True)
        self.answer_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 12px; line-height: 150%;"
        )
        layout.addWidget(self.answer_label)

    def matches(self, query: str) -> bool:
        if not query:
            return True
        haystack = f"{self.question_label.text()} {self.answer_label.text()}".lower()
        return query in haystack


class HelpTab(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._entries: list[FaqEntry] = []
        self._section_labels: list[tuple[QLabel, list[FaqEntry]]] = []
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QWidget()
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(22, 18, 22, 10)
        header_layout.setSpacing(10)

        title = QLabel(tr("help.title"))
        title.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 20px; font-weight: 800;"
        )
        header_layout.addWidget(title)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(tr("help.search"))
        self.search_input.setMinimumHeight(36)
        self.search_input.setMaximumWidth(420)
        self.search_input.textChanged.connect(self._apply_filter)
        header_layout.addWidget(self.search_input)
        layout.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        self.content = QVBoxLayout(container)
        self.content.setContentsMargins(22, 6, 22, 22)
        self.content.setSpacing(10)

        for section_key, items in FAQ:
            section_label = QLabel(tr(section_key))
            section_label.setStyleSheet(
                f"color: {COLORS['text_primary']}; font-size: 14px; font-weight: 700;"
                " margin-top: 8px;"
            )
            self.content.addWidget(section_label)
            section_entries = []
            for question_key, answer_key in items:
                entry = FaqEntry(tr(question_key), tr(answer_key))
                self.content.addWidget(entry)
                self._entries.append(entry)
                section_entries.append(entry)
            self._section_labels.append((section_label, section_entries))

        self.empty_label = QLabel(tr("help.nothing_found"))
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 12px; padding: 24px;"
        )
        self.empty_label.hide()
        self.content.addWidget(self.empty_label)
        self.content.addStretch()

        scroll.setWidget(container)
        layout.addWidget(scroll, 1)

    def _apply_filter(self) -> None:
        query = self.search_input.text().strip().lower()
        visible_total = 0
        for entry in self._entries:
            visible = entry.matches(query)
            entry.setVisible(visible)
            visible_total += int(visible)
        for section_label, entries in self._section_labels:
            section_label.setVisible(any(entry.isVisible() for entry in entries))
        self.empty_label.setVisible(visible_total == 0)
