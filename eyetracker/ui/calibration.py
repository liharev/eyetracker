"""Калибровка зоны «взгляд на экран»: пользователь по очереди смотрит на 5 точек экрана."""
from __future__ import annotations

import statistics
from typing import Dict, List, Optional, Tuple

from ..i18n import tr
from ..qt import Qt, QtCore, QtGui, QtWidgets, Signal
from ..vision.gaze import GazeZone
from . import kde

# Доли ширины/высоты экрана
POINTS = [(0.5, 0.5), (0.06, 0.06), (0.94, 0.06), (0.94, 0.94), (0.06, 0.94)]
SETTLE_MS = 1300
COLLECT_MS = 2000
MIN_SAMPLES = 3


class CalibrationWindow(QtWidgets.QWidget):
    calibrated = Signal(object)

    def __init__(self, engine, margin: float, screen=None, title: str = ""):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.engine = engine
        self.margin = margin
        self.target_screen = screen
        self.title = title
        self.setCursor(Qt.CursorShape.BlankCursor)
        self.idx = -1
        self.phase = "intro"
        self.samples: List[Tuple[float, float]] = []
        self.results: List[Tuple[float, float]] = []
        # оценки взгляда на других ускорителях (параллельно, на тех же кадрах): {ускоритель: [...]}
        self.samples_alt: Dict[str, List[Tuple[float, float]]] = {}
        self.results_alt: Dict[str, List[Tuple[float, float]]] = {}
        self._last_alt: Dict[str, float] = {}
        self.error = ""
        self._collect_from = 0.0
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._poll)

    def start(self) -> None:
        self.engine.calibration_mode = True
        screen = self.target_screen or QtGui.QGuiApplication.primaryScreen()
        self.create()
        if self.windowHandle() is not None:
            self.windowHandle().setScreen(screen)
        self.setGeometry(screen.geometry())
        self.showFullScreen()
        self.raise_()
        self.activateWindow()
        QtCore.QTimer.singleShot(2500, self._next_point)

    def keyPressEvent(self, ev):  # noqa: N802
        if ev.key() == Qt.Key.Key_Escape:
            self._finish(None, tr("Калибровка отменена"))

    def _next_point(self) -> None:
        if self.phase == "done":
            return
        self.idx += 1
        if self.idx >= len(POINTS):
            try:
                zone = GazeZone.from_points(self.results, self.margin)
                zone.backend = getattr(self.engine, "active_backend", "")
                for b, pts in self.results_alt.items():
                    if len(pts) == len(POINTS):          # ускоритель видел все точки — у него своя зона
                        zone.alt[b] = GazeZone.from_points(pts, self.margin)
                self._finish(zone, "")
            except ValueError as exc:
                self._finish(None, str(exc))
            return
        self.phase = "settle"
        self.samples = []
        self.samples_alt = {}
        self.update()
        QtCore.QTimer.singleShot(SETTLE_MS, self._begin_collect)

    def _begin_collect(self) -> None:
        if self.phase == "done":
            return
        self.phase = "collect"
        self._collect_from = QtCore.QDateTime.currentMSecsSinceEpoch()
        latest = self.engine.latest_gaze()
        self._last_t = latest[0] if latest else -1.0
        self._last_alt = {b: t for b, (t, _) in self._alt().items()}
        self._timer.start(50)
        QtCore.QTimer.singleShot(COLLECT_MS, self._end_collect)
        self.update()

    def _poll(self) -> None:
        latest = self.engine.latest_gaze()
        if latest and latest[0] != self._last_t:
            self._last_t = latest[0]
            s = latest[1]
            if not s.eyes_closed:
                self.samples.append((s.yaw, s.pitch))
        for b, (t, s) in self._alt().items():
            if t != self._last_alt.get(b) and not s.eyes_closed:
                self._last_alt[b] = t
                self.samples_alt.setdefault(b, []).append((s.yaw, s.pitch))

    def _alt(self) -> dict:
        fn = getattr(self.engine, "latest_gaze_alt", None)
        return fn() if fn else {}

    def _end_collect(self) -> None:
        if self.phase == "done":
            return
        self._timer.stop()
        if len(self.samples) < MIN_SAMPLES:
            self._finish(None, tr("Не удалось определить взгляд: лицо не найдено или плохо освещено. "
                                  "Сядьте перед камерой и повторите."))
            return
        self.results.append((statistics.median(s[0] for s in self.samples),
                             statistics.median(s[1] for s in self.samples)))
        for b, smp in self.samples_alt.items():
            if len(smp) >= MIN_SAMPLES:
                self.results_alt.setdefault(b, []).append((statistics.median(x[0] for x in smp),
                                                           statistics.median(x[1] for x in smp)))
        self._next_point()

    def _finish(self, zone: Optional[GazeZone], error: str) -> None:
        self.phase = "done"
        self._timer.stop()
        self.engine.calibration_mode = False
        self.error = error
        self.close()
        self.calibrated.emit(zone)

    def paintEvent(self, ev):  # noqa: N802
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        p.fillRect(self.rect(), pal.color(QtGui.QPalette.ColorRole.Window))
        p.setPen(pal.color(QtGui.QPalette.ColorRole.WindowText))
        f = p.font()
        f.setPixelSize(max(18, self.height() // 40))
        p.setFont(f)
        if self.phase == "intro":
            text = tr("Калибровка взгляда\n\nСядьте в обычное рабочее положение и смотрите на появляющиеся "
                      "точки — так же, как при работе.\nЧтобы отменить калибровку, нажмите Esc.")
            if self.title:
                text = self.title + "\n\n" + text
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, text)
            return
        if 0 <= self.idx < len(POINTS):
            fx, fy = POINTS[self.idx]
            c = QtCore.QPointF(fx * self.width(), fy * self.height())
            r = max(14, self.height() // 45)
            p.setPen(Qt.PenStyle.NoPen)
            # жёлто-оранжевая — «приготовьтесь», цвет выделения — «смотрите сюда»
            p.setBrush(pal.color(QtGui.QPalette.ColorRole.Highlight) if self.phase == "collect"
                       else kde.scheme_color("neutral"))
            p.drawEllipse(c, r, r)
            p.setBrush(pal.color(QtGui.QPalette.ColorRole.Base))
            p.drawEllipse(c, r / 3, r / 3)
            p.setPen(kde.inactive_text(self))
            p.drawText(self.rect().adjusted(0, 0, 0, -40), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
                       tr("Точка {i} из {n}", i=self.idx + 1, n=len(POINTS)))


class CalibrationSequence(QtCore.QObject):
    """Калибровка нескольких мониторов по очереди: на каждом — 5 точек.
    Сигнал done(результаты {ключ монитора: GazeZone} или None, текст ошибки)."""
    done = Signal(object, str)

    def __init__(self, engine, margin: float, targets, parent=None):
        """targets — список (ScreenInfo, QScreen) в порядке калибровки."""
        super().__init__(parent)
        self.engine = engine
        self.margin = margin
        self.targets = list(targets)
        self.results = {}
        self._i = -1
        self._win: Optional[CalibrationWindow] = None

    def start(self) -> None:
        self._next()

    def _next(self) -> None:
        self._i += 1
        if self._i >= len(self.targets):
            self.done.emit(self.results, "")
            return
        info, qscreen = self.targets[self._i]
        title = tr("Монитор {i} из {n}: {name}", i=self._i + 1, n=len(self.targets), name=info.label) \
            if len(self.targets) > 1 else info.label
        self._win = CalibrationWindow(self.engine, self.margin, qscreen, title)
        self._win.calibrated.connect(self._one)
        self._win.start()

    def _one(self, zone) -> None:
        if zone is None:
            self.done.emit(None, self._win.error or tr("Калибровка не выполнена"))
            return
        self.results[self.targets[self._i][0].key] = zone
        QtCore.QTimer.singleShot(300, self._next)
