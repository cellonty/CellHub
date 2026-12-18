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


def build_help_styles() -> str:
    c = COLORS
    return f"""
#helpPage {{
    background-color: {c['bg_main']};
}}
#helpSearch {{
    min-height: 38px;
    padding: 0 14px;
    border-radius: 10px;
}}
#helpSection {{
    color: {c['text_muted']};
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 1.4px;
    margin-top: 10px;
}}
#faqCard {{
    background-color: {c['bg_card']};
    border: 1px solid {c['border']};
    border-radius: 12px;
}}
#faqQuestion {{
    color: {c['text_primary']};
    font-size: 13px;
    font-weight: 700;
}}
#faqAnswer {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#helpEmpty {{
    color: {c['text_secondary']};
    font-size: 13px;
    padding: 32px;
}}
"""


class FaqEntry(QFrame):
    def __init__(self, question: str, answer: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("faqCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(6)

        self.question_label = QLabel(question)
        self.question_label.setObjectName("faqQuestion")
        self.question_label.setWordWrap(True)
        layout.addWidget(self.question_label)

        self.answer_label = QLabel(answer)
        self.answer_label.setObjectName("faqAnswer")
        self.answer_label.setWordWrap(True)
        self.answer_label.setTextFormat(Qt.RichText)
        self.answer_label.setOpenExternalLinks(True)
        layout.addWidget(self.answer_label)

    def matches(self, query: str) -> bool:
        if not query:
            return True
        haystack = f"{self.question_label.text()} {self.answer_label.text()}".lower()
        return query in haystack


class HelpTab(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("helpPage")
        self._entries: list[FaqEntry] = []
        self._section_labels: list[tuple[QLabel, list[FaqEntry]]] = []
        self._build()
        self.refresh_theme()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QWidget()
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(24, 18, 24, 10)
        header_layout.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("helpSearch")
        self.search_input.setPlaceholderText(tr("help.search"))
        self.search_input.setMinimumHeight(38)
        self.search_input.setMaximumWidth(420)
        self.search_input.textChanged.connect(self._apply_filter)
        header_layout.addWidget(self.search_input)
        layout.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        self.content = QVBoxLayout(container)
        self.content.setContentsMargins(24, 4, 24, 24)
        self.content.setSpacing(10)

        for section_key, items in FAQ:
            section_label = QLabel(tr(section_key))
            section_label.setObjectName("helpSection")
            self.content.addWidget(section_label)
            section_entries = []
            for question_key, answer_key in items:
                entry = FaqEntry(tr(question_key), tr(answer_key))
                self.content.addWidget(entry)
                self._entries.append(entry)
                section_entries.append(entry)
            self._section_labels.append((section_label, section_entries))

        self.empty_label = QLabel(tr("help.nothing_found"))
        self.empty_label.setObjectName("helpEmpty")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.hide()
        self.content.addWidget(self.empty_label)
        self.content.addStretch()

        scroll.setWidget(container)
        layout.addWidget(scroll, 1)

    def refresh_theme(self) -> None:
        self.setStyleSheet(build_help_styles())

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
