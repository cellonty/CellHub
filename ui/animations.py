from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGraphicsOpacityEffect, QWidget

EASE_OUT = QEasingCurve.Type.OutCubic
EASE_IN_OUT = QEasingCurve.Type.InOutCubic


def _keep(widget: QWidget, effect, animation) -> None:
    store = getattr(widget, "_animations", None)
    if store is None:
        store = []
        setattr(widget, "_animations", store)
    store.append(effect)
    store.append(animation)


def fade_in(widget: QWidget, duration: int = 240, delay: int = 0) -> None:
    if widget is None:
        return
    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(0.0)
    widget.setGraphicsEffect(effect)
    animation = QPropertyAnimation(effect, b"opacity", widget)
    animation.setDuration(duration)
    animation.setStartValue(0.0)
    animation.setEndValue(1.0)
    animation.setEasingCurve(EASE_OUT)

    def finish() -> None:
        widget.setGraphicsEffect(None)

    animation.finished.connect(finish)
    _keep(widget, effect, animation)
    if delay > 0:
        QTimer.singleShot(delay, animation.start)
    else:
        animation.start()


def fade_swap(widget: QWidget, duration: int = 180) -> None:
    if widget is None:
        return
    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(0.25)
    widget.setGraphicsEffect(effect)
    animation = QPropertyAnimation(effect, b"opacity", widget)
    animation.setDuration(duration)
    animation.setStartValue(0.25)
    animation.setEndValue(1.0)
    animation.setEasingCurve(EASE_OUT)

    def finish() -> None:
        widget.setGraphicsEffect(None)

    animation.finished.connect(finish)
    _keep(widget, effect, animation)
    animation.start()


def animate_progress(bar, value: float, duration: int = 240) -> None:
    if bar is None:
        return
    target = int(max(0, min(100, value)))
    if bar.value() == target:
        return
    animation = getattr(bar, "_progress_animation", None)
    if animation is None:
        animation = QPropertyAnimation(bar, b"value", bar)
        animation.setDuration(duration)
        animation.setEasingCurve(EASE_OUT)
        bar._progress_animation = animation
    animation.stop()
    animation.setStartValue(bar.value())
    animation.setEndValue(target)
    animation.start()


def slide_in_dialog(dialog, offset: int = 20, duration: int = 240) -> None:
    if dialog is None:
        return
    effect = QGraphicsOpacityEffect(dialog)
    effect.setOpacity(0.0)
    dialog.setGraphicsEffect(effect)
    opacity = QPropertyAnimation(effect, b"opacity", dialog)
    opacity.setDuration(duration)
    opacity.setStartValue(0.0)
    opacity.setEndValue(1.0)
    opacity.setEasingCurve(EASE_OUT)

    def finish() -> None:
        dialog.setGraphicsEffect(None)

    opacity.finished.connect(finish)
    _keep(dialog, effect, opacity)
    opacity.start()

    geometry = dialog.geometry()
    target = geometry.translated(0, 0)
    start = geometry.translated(0, offset)
    dialog.setGeometry(start)
    move = QPropertyAnimation(dialog, b"geometry", dialog)
    move.setDuration(duration)
    move.setStartValue(start)
    move.setEndValue(target)
    move.setEasingCurve(EASE_OUT)
    _keep(dialog, effect, move)
    move.start()


def pulse(widget: QWidget, duration: int = 520) -> None:
    if widget is None:
        return
    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(1.0)
    widget.setGraphicsEffect(effect)
    animation = QPropertyAnimation(effect, b"opacity", widget)
    animation.setDuration(duration)
    animation.setStartValue(1.0)
    animation.setKeyValueAt(0.5, 0.45)
    animation.setEndValue(1.0)
    animation.setEasingCurve(EASE_IN_OUT)

    def finish() -> None:
        widget.setGraphicsEffect(None)

    animation.finished.connect(finish)
    _keep(widget, effect, animation)
    animation.start()


def mix_color(start: str, end: str, progress: float) -> QColor:
    first = QColor(start)
    second = QColor(end)
    ratio = max(0.0, min(1.0, progress))
    return QColor(
        int(first.red() + (second.red() - first.red()) * ratio),
        int(first.green() + (second.green() - first.green()) * ratio),
        int(first.blue() + (second.blue() - first.blue()) * ratio),
    )
