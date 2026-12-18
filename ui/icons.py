from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap

from config import resource_path


def icon_path(name: str) -> Path:
    return resource_path("assets", "icons", f"{name}.png")


def icon(name: str) -> QIcon:
    path = icon_path(name)
    if not path.exists():
        return QIcon()
    return QIcon(str(path))


def pair_icon(off_name: str, on_name: str) -> QIcon:
    result = QIcon()
    for name, state in ((off_name, QIcon.State.Off), (on_name, QIcon.State.On)):
        path = icon_path(name)
        if path.exists():
            result.addFile(str(path), QSize(), QIcon.Mode.Normal, state)
    return result


def pixmap(name: str, size: int = 16) -> QPixmap:
    path = icon_path(name)
    if not path.exists():
        return QPixmap()
    return QPixmap(str(path)).scaled(
        size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation
    )


def image_tag(name: str, size: int = 14) -> str:
    path = icon_path(name)
    if not path.exists():
        return ""
    return f"<img src='{path.as_uri()}' width='{size}' height='{size}'/>"


def icon_size(size: int = 18) -> QSize:
    return QSize(size, size)
