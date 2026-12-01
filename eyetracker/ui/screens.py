"""Отслеживание подключённых мониторов (Qt): подключение, отключение, смена разрешения и расположения."""
from __future__ import annotations

from typing import List, Optional

from ..monitors import ScreenInfo, layout_signature, screen_key, screen_label
from ..qt import QtCore, QtGui, Signal


def _text(screen, attr: str) -> str:
    fn = getattr(screen, attr, None)
    try:
        return (fn() or "").strip() if fn else ""
    except Exception:  # noqa: BLE001
        return ""


def describe(screen) -> ScreenInfo:
    name, maker, model, serial = (_text(screen, a) for a in ("name", "manufacturer", "model", "serialNumber"))
    g = screen.geometry()
    primary = QtGui.QGuiApplication.primaryScreen() is screen
    return ScreenInfo(screen_key(name, maker, model, serial), name, screen_label(name, maker, model),
                      g.width(), g.height(), g.x(), g.y(), primary)


def current_screens() -> List[ScreenInfo]:
    out, seen = [], {}
    for scr in QtGui.QGuiApplication.screens():
        info = describe(scr)
        # одинаковые мониторы без серийного номера в разных разъёмах различаются по имени разъёма;
        # на случай полного совпадения добавляем порядковый номер
        n = seen.get(info.key, 0)
        seen[info.key] = n + 1
        if n:
            info.key = f"{info.key}#{n + 1}"
        out.append(info)
    return out


def qscreen_for(key: str) -> Optional[object]:
    for scr, info in zip(QtGui.QGuiApplication.screens(), current_screens()):
        if info.key == key:
            return scr
    return None


class ScreenWatcher(QtCore.QObject):
    """Сигнал changed(список ScreenInfo) после любого изменения состава или расположения мониторов."""
    changed = Signal(object)

    def __init__(self, parent=None, debounce_ms: int = 1500):
        super().__init__(parent)
        self._timer = QtCore.QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(debounce_ms)       # при подключении монитора приходит серия событий
        self._timer.timeout.connect(self._emit)
        self.signature = layout_signature(current_screens())
        app = QtGui.QGuiApplication.instance()
        app.screenAdded.connect(self._screen_added)
        app.screenRemoved.connect(lambda *_: self._timer.start())
        app.primaryScreenChanged.connect(lambda *_: self._timer.start())
        for scr in app.screens():
            self._watch(scr)

    def _watch(self, scr) -> None:
        scr.geometryChanged.connect(lambda *_: self._timer.start())

    def _screen_added(self, scr) -> None:
        self._watch(scr)
        self._timer.start()

    def _emit(self) -> None:
        screens = current_screens()
        sig = layout_signature(screens)
        if sig != self.signature:
            self.signature = sig
            self.changed.emit(screens)
