"""UI for the read-only slot diagnostics report."""
from __future__ import annotations

from PySide6.QtCore import Qt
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


def build_report_styles() -> str:
    c = COLORS
    return f"""
#reportDialog {{
    background-color: {c['bg_main']};
    border: 1px solid {c['border_strong']};
    border-radius: 14px;
}}
#reportTitle {{
    color: {c['text_primary']};
    font-size: 20px;
    font-weight: 800;
}}
#reportSubtitle {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#summaryCard {{
    background-color: {c['bg_card']};
    border: 1px solid {c['border']};
    border-radius: 12px;
}}
#summaryNumber {{
    color: {c['text_primary']};
    font-size: 22px;
    font-weight: 800;
}}
#summaryNumber[state="warning"] {{ color: {c['warning']}; }}
#summaryNumber[state="success"] {{ color: {c['success']}; }}
#summaryCaption {{
    color: {c['text_secondary']};
    font-size: 11px;
}}
#reportCard {{
    background-color: {c['bg_card']};
    border: 1px solid {c['border']};
    border-radius: 10px;
}}
#reportCard[state="ok"] {{ border-left: 3px solid {c['success']}; }}
#reportCard[state="warning"] {{ border-left: 3px solid {c['warning']}; }}
#reportCard[state="error"] {{ border-left: 3px solid {c['error']}; }}
#reportSlotName {{
    color: {c['text_primary']};
    font-size: 13px;
    font-weight: 700;
}}
#reportDetails {{
    color: {c['text_secondary']};
    font-size: 12px;
}}
#reportStatus {{
    border-radius: 7px;
    padding: 3px 9px;
    font-size: 10px;
    font-weight: 800;
    background-color: {c['bg_hover']};
    color: {c['text_secondary']};
}}
#reportStatus[tone="success"] {{ background-color: {c['success_soft']}; color: {c['success']}; }}
#reportStatus[tone="warning"] {{ background-color: {c['warning_soft']}; color: {c['warning']}; }}
#reportStatus[tone="error"] {{ background-color: {c['error_soft']}; color: {c['error']}; }}
#reportEmpty {{
    color: {c['text_secondary']};
    font-size: 13px;
}}
#pageFooter {{
    background-color: {c['bg_sidebar']};
    border-top: 1px solid {c['border']};
    border-bottom-left-radius: 14px;
    border-bottom-right-radius: 14px;
}}
"""


STATUS_META = {
    "ok": ("report.status.ok", "success"),
    "replaced": ("report.status.replaced", "warning"),
    "missing_map": ("report.status.missing_map", "error"),
    "orphan_backup": ("report.status.orphan_backup", "warning"),
    "corrupt_backup": ("report.status.corrupt_backup", "error"),
    "stale_backup": ("report.status.stale_backup", "warning"),
    "missing_backup": ("report.status.missing_backup", "error"),
    "unverified_backup": ("report.status.unverified_backup", "muted"),
}


def status_label(status: str) -> tuple[str, str]:
    key, tone = STATUS_META.get(status, ("", "muted"))
    return (tr(key) if key else "", tone)


class ReportRow(QFrame):
    def __init__(self, title: str, details: str, status: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("reportCard")
        key, tone = status_label(status)
        state = "ok" if tone == "success" else ("warning" if tone == "warning" else ("error" if tone == "error" else "neutral"))
        self.setProperty("state", state)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 9, 14, 9)
        layout.setSpacing(12)
        text = QVBoxLayout()
        text.setSpacing(2)
        title_label = QLabel(title)
        title_label.setObjectName("reportSlotName")
        text.addWidget(title_label)
        detail_label = QLabel(details)
        detail_label.setObjectName("reportDetails")
        detail_label.setWordWrap(True)
        text.addWidget(detail_label)
        layout.addLayout(text, 1)
        if key:
            badge = QLabel(key)
            badge.setObjectName("reportStatus")
            badge.setProperty("tone", tone if tone != "muted" else "warning")
            layout.addWidget(badge, 0, Qt.AlignVCenter)


class SlotReportDialog(QDialog):
    def __init__(self, report: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("reportDialog")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMinimumSize(760, 560)
        self.setStyleSheet(build_report_styles())
        self.report = report
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(26, 22, 26, 14)
        layout.setSpacing(10)

        title_row = QHBoxLayout()
        title = QLabel(tr("report.title"))
        title.setObjectName("reportTitle")
        title_row.addWidget(title)
        title_row.addStretch()
        close = QPushButton("✕")
        close.setObjectName("secondaryBtn")
        close.setFixedSize(32, 30)
        close.setCursor(Qt.PointingHandCursor)
        close.clicked.connect(self.close)
        title_row.addWidget(close)
        layout.addLayout(title_row)
        subtitle = QLabel(tr("report.subtitle"))
        subtitle.setObjectName("reportSubtitle")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)

        counts = self.report.get("counts") or {}
        summary = QHBoxLayout()
        summary.setSpacing(10)
        for number, caption, state in (
            (str(counts.get("slots", 0)), tr("report.caption.slots"), "neutral"),
            (str(counts.get("active", 0)), tr("report.caption.active"), "success"),
            (str(counts.get("backed_up", 0)), tr("report.caption.backups"), "success"),
            (str(counts.get("problems", 0)), tr("report.caption.problems"), "warning" if counts.get("problems") else "success"),
        ):
            card = QFrame()
            card.setObjectName("summaryCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(14, 10, 14, 10)
            card_layout.setSpacing(1)
            value = QLabel(number)
            value.setObjectName("summaryNumber")
            value.setProperty("state", state)
            card_layout.addWidget(value)
            cap = QLabel(caption)
            cap.setObjectName("summaryCaption")
            card_layout.addWidget(cap)
            summary.addWidget(card, 1)
        layout.addLayout(summary)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        holder = QWidget()
        holder.setStyleSheet("background: transparent;")
        rows = QVBoxLayout(holder)
        rows.setContentsMargins(0, 4, 0, 4)
        rows.setSpacing(8)

        issues = self.report.get("map_issues") or []
        if not self.report.get("game_found"):
            empty = QLabel(tr("report.no_game"))
            empty.setObjectName("reportEmpty")
            empty.setWordWrap(True)
            rows.addWidget(empty)
        for issue in issues:
            rows.addWidget(
                ReportRow(
                    str(issue.get("name") or issue.get("id") or ""),
                    tr("report.row.map_details", slot=slot_display_name(str(issue.get("slot") or "—"))),
                    str(issue.get("status") or "missing_map"),
                )
            )
        slot_rows = self.report.get("slots") or []
        visible_slots = [row for row in slot_rows if row.get("status") or row.get("active")]
        for row in visible_slots:
            title = slot_display_name(str(row.get("slot") or ""))
            map_name = str(row.get("map") or "")
            status = str(row.get("status") or "")
            if status == "ok" or status == "":
                if row.get("active"):
                    details = tr("report.row.active", map=map_name)
                    status = "ok"
                else:
                    details = tr("report.row.free")
            elif status == "replaced":
                details = tr(
                    "report.row.replaced",
                    map=map_name or tr("report.row.unknown_map"),
                    slot=title,
                )
            elif status == "corrupt_backup":
                details = tr("report.row.corrupt_backup")
            elif status == "stale_backup":
                details = tr("report.row.stale_backup", map=map_name)
            elif status == "missing_backup":
                details = tr("report.row.missing_backup", map=map_name or tr("report.row.unknown_map"))
            elif status == "orphan_backup":
                details = tr("report.row.orphan_backup")
            elif status == "unverified_backup":
                details = tr("report.row.unverified_backup", map=map_name)
            else:
                details = ""
            rows.addWidget(ReportRow(title, details, status))
        if self.report.get("game_found") and not issues and not visible_slots:
            empty = QLabel(tr("report.all_clean"))
            empty.setObjectName("reportEmpty")
            empty.setWordWrap(True)
            rows.addWidget(empty)
        rows.addStretch()
        scroll.setWidget(holder)
        layout.addWidget(scroll, 1)
        root.addWidget(content, 1)

        footer = QWidget()
        footer.setObjectName("pageFooter")
        foot = QHBoxLayout(footer)
        foot.setContentsMargins(26, 10, 26, 12)
        foot.addStretch()
        close_btn = QPushButton(tr("report.close"))
        close_btn.setObjectName("primaryButton")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(self.close)
        foot.addWidget(close_btn)
        root.addWidget(footer)
