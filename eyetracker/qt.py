"""Тонкая прослойка совместимости PyQt6 / PyQt5 / PySide6.

Окна программы должны выглядеть как остальные программы рабочего стола: стиль, цветовая схема,
шрифты, значки и диалоги выбора файлов берутся из системы. Для этого используется системная
привязка Qt той же версии, что и у рабочего стола, — тогда Qt подключает модули интеграции
рабочего стола (в KDE Plasma 6 — стиль Breeze и KDEPlasmaPlatformTheme6, которые есть только для Qt 6):

* KDE Plasma 6 — системный PyQt6 (пакет python3-pyqt6), иначе PyQt5;
* остальные окружения — системный PyQt5 (пакет python3-pyqt5; на Radxa OS/KDE Plasma 5 библиотеки
  Qt5 уже загружены рабочим столом), затем PyQt6;
* PySide6 из PyPI — запасной вариант (несёт свою копию Qt и не видит модулей интеграции).

Выбор можно задать: EYETRACKER_QT=pyqt6|pyqt5|pyside6.
"""
from __future__ import annotations

import os


def _plasma6() -> bool:
    try:
        return int(os.environ.get("KDE_SESSION_VERSION", "0")) >= 6
    except ValueError:
        return False


def _order() -> list:
    forced = os.environ.get("EYETRACKER_QT", "").lower()
    if forced in ("pyqt6", "pyqt5", "pyside6"):
        return [forced]
    return ["pyqt6", "pyqt5", "pyside6"] if _plasma6() else ["pyqt5", "pyqt6", "pyside6"]


QT_API = ""
_errors = []
for _api in _order():
    try:
        if _api == "pyqt6":
            from PyQt6 import QtCore, QtGui, QtWidgets, QtNetwork  # noqa: F401
            from PyQt6.QtCore import pyqtSignal as Signal, pyqtSlot as Slot  # noqa: F401
        elif _api == "pyqt5":
            from PyQt5 import QtCore, QtGui, QtWidgets, QtNetwork  # noqa: F401
            from PyQt5.QtCore import pyqtSignal as Signal, pyqtSlot as Slot  # noqa: F401
        else:
            from PySide6 import QtCore, QtGui, QtWidgets, QtNetwork  # noqa: F401
            from PySide6.QtCore import Signal, Slot  # noqa: F401
        QT_API = _api
        break
    except ImportError as exc:
        _errors.append(f"{_api}: {exc}")
if not QT_API:
    raise ImportError("Qt bindings not found (" + "; ".join(_errors) + ")")

Qt = QtCore.Qt
QShortcut = getattr(QtGui, "QShortcut", None) or QtWidgets.QShortcut
QAction = getattr(QtGui, "QAction", None) or QtWidgets.QAction


def exec_(obj, *args):
    """exec() / exec_() в зависимости от привязки."""
    fn = getattr(obj, "exec", None) or getattr(obj, "exec_")
    return fn(*args)
