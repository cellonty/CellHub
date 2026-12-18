from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPoint, QParallelAnimationGroup, QPropertyAnimation, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGraphicsOpacityEffect, QWidget

EASE_OUT = QEasingCurve.Type.OutCubic
EASE_IN_OUT = QEasingCurve.Type.InOutCubic


def _keep(widget: QWidget, effect, animation) -> None:
    store = getattr(widget, "_animations", None)
    if store is None:
        store = []
        widget._animations = store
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


def reveal_page(widget: QWidget, duration: int = 180) -> None:
    """Brief slide/fade transition for pages opened inside the main window."""
    if widget is None:
        return
    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(0.0)
    widget.setGraphicsEffect(effect)

    start = widget.pos() + QPoint(18, 0)
    end = widget.pos()
    widget.move(start)

    opacity = QPropertyAnimation(effect, b"opacity", widget)
    opacity.setDuration(duration)
    opacity.setStartValue(0.0)
    opacity.setEndValue(1.0)
    opacity.setEasingCurve(EASE_OUT)

    slide = QPropertyAnimation(widget, b"pos", widget)
    slide.setDuration(duration)
    slide.setStartValue(start)
    slide.setEndValue(end)
    slide.setEasingCurve(EASE_OUT)

    group = QParallelAnimationGroup(widget)
    group.addAnimation(opacity)
    group.addAnimation(slide)

    def finish() -> None:
        widget.setGraphicsEffect(None)
        widget.move(end)

    group.finished.connect(finish)
    _keep(widget, effect, group)
    group.start()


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
