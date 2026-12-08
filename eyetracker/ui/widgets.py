"""Вспомогательные виджеты."""
from __future__ import annotations

from typing import Optional

import numpy as np

from ..i18n import tr
from ..qt import Qt, QtCore, QtGui, QtWidgets, Signal
from . import kde


def bgr_to_pixmap(img: np.ndarray) -> QtGui.QPixmap:
    img = np.ascontiguousarray(img)
    h, w = img.shape[:2]
    qimg = QtGui.QImage(img.tobytes(), w, h, 3 * w, QtGui.QImage.Format.Format_BGR888)
    return QtGui.QPixmap.fromImage(qimg.copy())


class FrameView(QtWidgets.QLabel):
    """Изображение с камеры; пока кадров нет — заглушка со значком и пояснением."""

    def __init__(self, parent=None, min_w: int = 0, min_h: int = 0):
        super().__init__(parent)
        g = kde.grid_unit()
        self.setMinimumSize(min_w or g * 20, min_h or g * 15)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Expanding)
        self.setBackgroundRole(QtGui.QPalette.ColorRole.Base)
        self.setAutoFillBackground(True)
        self.setAccessibleName(tr("Изображение с камеры"))
        self._has_frame = False
        self._placeholder()

    def _placeholder(self) -> None:
        pm = kde.icon("camera-off", "camera-web", "camera-photo").pixmap(kde.ICON_HUGE, kde.ICON_HUGE)
        self.setPixmap(pm)
        self.setToolTip(tr("Нет изображения с камеры"))

    def show_frame(self, img: Optional[np.ndarray]) -> None:
        if img is None:
            return
        self._has_frame = True
        self.setToolTip("")
        pm = bgr_to_pixmap(img)
        self.setPixmap(pm.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation))


class ColorButton(QtWidgets.QPushButton):
    """Кнопка выбора цвета: образец цвета на кнопке (как KColorButton)."""

    changed = Signal(str)

    def __init__(self, color: str = "#ff0000", title: str = "", parent=None):
        super().__init__(parent)
        self._title = title
        self._color = color
        self.clicked.connect(self._pick)
        self.set_color(color)

    def color(self) -> str:
        return self._color

    def set_color(self, color: str) -> None:
        self._color = QtGui.QColor(color).name()
        size = QtCore.QSize(kde.grid_unit() * 3, kde.grid_unit() - 4)
        pm = QtGui.QPixmap(size)
        pm.fill(QtGui.QColor(self._color))
        p = QtGui.QPainter(pm)
        p.setPen(self.palette().color(QtGui.QPalette.ColorRole.Text))
        p.drawRect(0, 0, size.width() - 1, size.height() - 1)
        p.end()
        self.setIcon(QtGui.QIcon(pm))
        self.setIconSize(size)
        self.setAccessibleName(self._color)
        self.setToolTip(self._color)

    def _pick(self) -> None:
        col = QtWidgets.QColorDialog.getColor(QtGui.QColor(self._color), self, self._title)
        if col.isValid():
            self.set_color(col.name())
            self.changed.emit(self._color)


def dspin(lo: float, hi: float, step: float = 1.0, decimals: int = 1, suffix: str = "") -> QtWidgets.QDoubleSpinBox:
    w = QtWidgets.QDoubleSpinBox()
    w.setRange(lo, hi)
    w.setSingleStep(step)
    w.setDecimals(decimals)
    if suffix:
        w.setSuffix(suffix)
    return w


def ispin(lo: int, hi: int, suffix: str = "") -> QtWidgets.QSpinBox:
    w = QtWidgets.QSpinBox()
    w.setRange(lo, hi)
    if suffix:
        w.setSuffix(suffix)
    return w


def hint(text: str) -> QtWidgets.QLabel:
    return kde.explanation(text)
