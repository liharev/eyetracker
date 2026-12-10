"""Калибровка взгляда.

1. Движение головы (только в первом окне последовательности): точка — на переносице анимированной головы,
   которая поворачивается, наклоняется к плечам и кивает вокруг этой неподвижной точки (если бы точка была
   отдельно, взгляд невольно уходил бы на лицо фигуры). Человек повторяет движения, глядя на точку; по этим кадрам подбирается модель глаза (vision.gaze.fit_eye_model) — тогда поворот головы
   при взгляде на ту же точку не уводит взгляд из зоны.
2. Пять точек на каждом мониторе: из них — зона «взгляд на этот монитор» в системе модели глаза.
"""
from __future__ import annotations

import math
import statistics
from typing import Dict, List, Optional, Tuple

import numpy as np

from ..i18n import tr
from ..qt import Qt, QtCore, QtGui, QtWidgets, Signal
from ..vision.gaze import MIN_HEAD_MOTION, GazeZone, fit_eye_model, gaze_angles, head_motion
from . import kde

# Доли ширины/высоты экрана
POINTS = [(0.5, 0.5), (0.06, 0.06), (0.94, 0.06), (0.94, 0.94), (0.06, 0.94)]
SETTLE_MS = 1300
COLLECT_MS = 2000
MIN_SAMPLES = 3

# Шаг «движение головы»: (вид движения, амплитуда в градусах); каждое — 1,5 качания с периодом HEAD_PERIOD
HEAD_MOTIONS = [("turn", 20.0), ("tilt", 18.0), ("nod", 12.0)]
HEAD_PERIOD = 3.0
HEAD_STEP_S = HEAD_PERIOD * 1.5
HEAD_INTRO_MS = 3500           # показ движения до начала записи
HEAD_ATTEMPTS = 2
MIN_HEAD_SAMPLES = 20
MAX_FIT_SPREAD = 7.0           # градусы: больший разброс — взгляд не удерживался на точке


def head_pose_at(t: float) -> Tuple[str, float, float, float]:
    """Положение анимированной головы через t секунд: (движение, поворот, наклон, кивок), градусы."""
    i = min(len(HEAD_MOTIONS) - 1, int(t // HEAD_STEP_S))
    kind, amp = HEAD_MOTIONS[i]
    a = amp * math.sin(2 * math.pi * (t - i * HEAD_STEP_S) / HEAD_PERIOD)
    return kind, a if kind == "turn" else 0.0, a if kind == "tilt" else 0.0, a if kind == "nod" else 0.0


class CalibrationWindow(QtWidgets.QWidget):
    calibrated = Signal(object)

    def __init__(self, engine, margin: float, screen=None, title: str = "", eye_models: Optional[dict] = None):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.engine = engine
        self.margin = margin
        self.target_screen = screen
        self.title = title
        self.setCursor(Qt.CursorShape.BlankCursor)
        self.idx = -1
        self.phase = "intro"
        # модели глаза по ускорителям: даны (следующий монитор) или будут подобраны на шаге «движение головы»
        self.eye_models: Dict[str, tuple] = dict(eye_models or {})
        self.head_step = eye_models is None
        self._attempt = 0
        self._head_t0 = 0.0
        self._head_raw: Dict[str, list] = {}
        self._notice = ""
        # образцы точек: исходные величины для пересчёта по модели глаза и углы по прежней формуле
        self.samples: Dict[str, list] = {}
        self.results: Dict[str, List[list]] = {}
        self._last_t: Dict[str, float] = {}
        self.error = ""
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._anim = QtCore.QTimer(self)
        self._anim.setInterval(33)
        self._anim.timeout.connect(self.update)

    # ---------------------------------------------------------------- запуск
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
        QtCore.QTimer.singleShot(2500, self._head_intro if self.head_step else self._next_point)

    def keyPressEvent(self, ev):  # noqa: N802
        if ev.key() == Qt.Key.Key_Escape:
            self._finish(None, tr("Калибровка отменена"))

    def _now(self) -> float:
        return QtCore.QDateTime.currentMSecsSinceEpoch() / 1000.0

    def _fresh(self) -> Dict[str, object]:
        """Новые образцы взгляда (основной ускоритель и параллельные) с открытыми глазами."""
        out = {}
        latest = self.engine.latest_gaze()
        cand = {"": latest} if latest else {}
        fn = getattr(self.engine, "latest_gaze_alt", None)
        cand.update(fn() if fn else {})
        for b, (t, s) in cand.items():
            key = b or getattr(self.engine, "active_backend", "")
            if t != self._last_t.get(key) and not s.eyes_closed:
                self._last_t[key] = t
                out[key] = s
        return out

    # ---------------------------------------------------------------- движение головы
    def _head_intro(self) -> None:
        if self.phase == "done":
            return
        self.phase = "head_intro"
        self._head_t0 = self._now()
        self._anim.start()
        QtCore.QTimer.singleShot(HEAD_INTRO_MS, self._head_start)

    def _head_start(self) -> None:
        if self.phase == "done":
            return
        self.phase = "head"
        self._head_t0 = self._now()
        self._head_raw = {}
        self._fresh()                       # пропустить образцы, полученные до начала записи
        self._timer.start(50)
        QtCore.QTimer.singleShot(int(HEAD_STEP_S * len(HEAD_MOTIONS) * 1000), self._head_end)

    def _head_end(self) -> None:
        if self.phase == "done":
            return
        self._timer.stop()
        main = getattr(self.engine, "active_backend", "")
        models, problem = {}, ""
        for b, raws in self._head_raw.items():
            if len(raws) < MIN_HEAD_SAMPLES:
                continue
            motion = head_motion(raws)
            short = [k for k, v in MIN_HEAD_MOTION.items() if motion[k] < v]
            if short:
                if b == main:
                    problem = tr("Голова почти не двигалась. Повторяйте движения за фигурой на экране — "
                                 "поворот, наклон к плечам и кивок, — не сводя глаз с точки.")
                continue
            model, sy, sp = fit_eye_model(raws)
            if max(sy, sp) > MAX_FIT_SPREAD:
                if b == main:
                    problem = tr("Взгляд уходил с точки. Двигайте только головой, а глазами всё время "
                                 "смотрите на точку.")
                continue
            models[b] = model
        if main not in models and not problem:
            problem = tr("Не удалось определить взгляд: лицо не найдено или плохо освещено.")
        if problem:
            self._attempt += 1
            if self._attempt >= HEAD_ATTEMPTS:
                self._finish(None, problem)
                return
            self._notice = problem + "\n" + tr("Попробуем ещё раз.")
            self.phase = "head_retry"
            self.update()
            QtCore.QTimer.singleShot(4500, self._head_intro)
            return
        self.eye_models = models
        self._anim.stop()
        self._notice = ""
        self._next_point()

    # ---------------------------------------------------------------- пять точек
    def _next_point(self) -> None:
        if self.phase == "done":
            return
        self.idx += 1
        if self.idx >= len(POINTS):
            try:
                self._finish(self._make_zone(), "")
            except ValueError as exc:
                self._finish(None, str(exc))
            return
        self.phase = "settle"
        self.samples = {}
        self.update()
        QtCore.QTimer.singleShot(SETTLE_MS, self._begin_collect)

    def _begin_collect(self) -> None:
        if self.phase == "done":
            return
        self.phase = "collect"
        self._fresh()
        self._timer.start(50)
        QtCore.QTimer.singleShot(COLLECT_MS, self._end_collect)
        self.update()

    def _poll(self) -> None:
        for b, s in self._fresh().items():
            if self.phase == "head":
                if s.raw is not None:
                    self._head_raw.setdefault(b, []).append(s.raw)
            elif self.phase == "collect":
                self.samples.setdefault(b, []).append(s)

    def _end_collect(self) -> None:
        if self.phase == "done":
            return
        self._timer.stop()
        main = getattr(self.engine, "active_backend", "")
        if len(self.samples.get(main, [])) < MIN_SAMPLES:
            self._finish(None, tr("Не удалось определить взгляд: лицо не найдено или плохо освещено. "
                                  "Сядьте перед камерой и повторите."))
            return
        for b, smp in self.samples.items():
            if len(smp) >= MIN_SAMPLES:
                self.results.setdefault(b, []).append(smp)
        self._next_point()

    def _point_angles(self, b: str, smp) -> Tuple[float, float]:
        """Взгляд на точку: медиана по образцам — по модели глаза ускорителя или по прежней формуле."""
        eye = self.eye_models.get(b)
        raws = [s.raw for s in smp if s.raw is not None]
        if eye is not None and len(raws) >= MIN_SAMPLES:
            y, p = gaze_angles(raws, eye)
            return float(np.median(y)), float(np.median(p))
        return statistics.median(s.yaw for s in smp), statistics.median(s.pitch for s in smp)

    def _make_zone(self) -> GazeZone:
        main = getattr(self.engine, "active_backend", "")
        zones = {}
        for b, points in self.results.items():
            if len(points) != len(POINTS):
                continue                         # ускоритель видел не все точки — без своей зоны
            z = GazeZone.from_points([self._point_angles(b, smp) for smp in points], self.margin)
            if self.eye_models.get(b) is not None and all(
                    sum(1 for s in smp if s.raw is not None) >= MIN_SAMPLES for smp in points):
                z.eye = self.eye_models[b]
            zones[b] = z
        if main not in zones:
            raise ValueError(tr("Недостаточно точек калибровки"))
        zone = zones.pop(main)
        zone.backend = main
        zone.alt = zones
        return zone

    def _finish(self, zone: Optional[GazeZone], error: str) -> None:
        self.phase = "done"
        self._timer.stop()
        self._anim.stop()
        self.engine.calibration_mode = False
        self.error = error
        self.close()
        self.calibrated.emit(zone)

    # ---------------------------------------------------------------- рисование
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
            text = tr("Калибровка взгляда") + "\n\n"
            if self.head_step:
                text += tr("Сначала — движения головой: смотрите на точку на лице фигуры и повторяйте её "
                           "движения.\nПотом — 5 точек на экране: просто смотрите на них.")
            else:
                text += tr("Сядьте в обычное рабочее положение и смотрите на появляющиеся точки — так же, "
                           "как при работе.")
            text += "\n" + tr("Чтобы отменить калибровку, нажмите Esc.")
            if self.title:
                text = self.title + "\n\n" + text
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, text)
            return
        if self.phase in ("head_intro", "head", "head_retry"):
            self._paint_head_step(p, pal)
            return
        if 0 <= self.idx < len(POINTS):
            fx, fy = POINTS[self.idx]
            self._dot(p, pal, QtCore.QPointF(fx * self.width(), fy * self.height()), self.phase == "collect")
            p.setPen(kde.inactive_text(self))
            p.drawText(self.rect().adjusted(0, 0, 0, -40), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
                       tr("Точка {i} из {n}", i=self.idx + 1, n=len(POINTS)))

    def _dot(self, p, pal, c: QtCore.QPointF, active: bool, r: float = 0.0) -> None:
        r = r or max(14, self.height() // 45)
        # тёмный ободок — точка видна и на светлом лице фигуры
        p.setPen(QtGui.QPen(pal.color(QtGui.QPalette.ColorRole.WindowText), max(1.5, r / 8)))
        # жёлто-оранжевая — «приготовьтесь», цвет выделения — «смотрите сюда»
        p.setBrush(pal.color(QtGui.QPalette.ColorRole.Highlight) if active else kde.scheme_color("neutral"))
        p.drawEllipse(c, r, r)
        p.setBrush(pal.color(QtGui.QPalette.ColorRole.Base))
        p.drawEllipse(c, r / 3, r / 3)

    def _paint_head_step(self, p, pal) -> None:
        w, h = self.width(), self.height()
        # точка, на которую смотреть, неподвижна и совпадает с переносицей фигуры: голова двигается вокруг
        # неё — иначе взгляд невольно уходит с точки на лицо фигуры
        target = QtCore.QPointF(w / 2, h * 0.47)
        recording = self.phase == "head"
        t = self._now() - self._head_t0
        if self.phase == "head_intro":
            t = t % (HEAD_STEP_S * len(HEAD_MOTIONS))       # показ: движения по кругу
        if self.phase == "head_retry":
            kind, yaw, roll, nod = "turn", 0.0, 0.0, 0.0
        else:
            kind, yaw, roll, nod = head_pose_at(min(t, HEAD_STEP_S * len(HEAD_MOTIONS) - 1e-3))
        size = h * 0.22
        self._paint_figure(p, pal, target, size, yaw, roll, nod)
        self._dot(p, pal, target, recording, size * 0.09)
        # подписи
        p.setPen(pal.color(QtGui.QPalette.ColorRole.WindowText))
        top = QtCore.QRectF(0, h * 0.05, w, h * 0.22)
        if self.phase == "head_retry":
            p.drawText(top, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, self._notice)
            return
        motion = {"turn": tr("Поворачивайте голову влево и вправо"),
                  "tilt": tr("Наклоняйте голову к левому и правому плечу"),
                  "nod": tr("Кивайте: голову вверх и вниз")}[kind]
        head = tr("Смотрите, как двигаться") if self.phase == "head_intro" else motion
        p.drawText(top, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                   head + "\n" + tr("Глаза — всё время на точке"))
        if recording:
            left = max(0.0, HEAD_STEP_S * len(HEAD_MOTIONS) - t)
            p.setPen(kde.inactive_text(self))
            p.drawText(QtCore.QRectF(0, h * 0.05 + p.fontMetrics().height() * 2.6, w, h * 0.1),
                       Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                       tr("Осталось {n} с", n=int(math.ceil(left))))

    def _paint_figure(self, p, pal, origin: QtCore.QPointF, size: float, yaw: float, roll: float,
                      nod: float) -> None:
        """Голова и плечи вокруг неподвижной точки origin (переносица). Поворот и кивок — смещением контура
        головы, ушей и шеи относительно черт лица; наклон — вращением головы вокруг точки."""
        line = pal.color(QtGui.QPalette.ColorRole.WindowText)
        face = pal.color(QtGui.QPalette.ColorRole.Base)
        pen = QtGui.QPen(line, max(2.0, size / 40))
        sy, sn = math.sin(math.radians(yaw)), math.sin(math.radians(nod))
        squash = math.cos(math.radians(yaw)) ** 2
        # контур головы смещается противоположно повороту и кивку (черты лица остаются у точки)
        hc = QtCore.QPointF(-sy * size * 0.45, size * 0.12 + sn * size * 0.32)
        head = QtCore.QRectF(hc.x() - size * 0.55, hc.y() - size * 0.68, size * 1.1, size * 1.36)
        chin = QtCore.QPointF(hc.x(), head.bottom())
        p.save()
        p.setPen(pen)
        p.setBrush(face)
        p.translate(origin)
        # плечи неподвижны (видно, к какому плечу идёт голова); шея соединяет их с головой
        shoulders_y = size * 1.25
        sh = QtCore.QRectF(-size * 1.35, shoulders_y, size * 2.7, size * 1.3)
        neck_top = QtGui.QTransform().rotate(-roll).map(chin)
        p.drawChord(sh, 0, 180 * 16)
        neck = QtGui.QPolygonF([neck_top + QtCore.QPointF(-size * 0.17, -size * 0.1),
                                neck_top + QtCore.QPointF(size * 0.17, -size * 0.1),
                                QtCore.QPointF(size * 0.19, shoulders_y + size * 0.05),
                                QtCore.QPointF(-size * 0.19, shoulders_y + size * 0.05)])
        p.drawPolygon(neck)
        p.rotate(-roll)                                   # наклон головы к плечу — вокруг точки
        # уши: при повороте дальнее уходит за голову
        for side in (-1, 1):
            vis = 1.0 if side * yaw >= 0 else max(0.0, 1.0 - abs(yaw) / 15.0)
            if vis <= 0.05:
                continue
            ex = hc.x() + side * size * 0.55
            p.drawEllipse(QtCore.QRectF(ex - size * 0.07 * vis, hc.y() - size * 0.12, size * 0.14 * vis, size * 0.26))
        p.drawEllipse(head)
        # черта лица — у точки: глаза по сторонам от неё, ниже — нос и рот; зрачки смотрят на зрителя
        ew, eh = size * 0.18 * squash, size * 0.11
        for side in (-1, 1):
            ec = QtCore.QPointF(side * size * 0.3 * squash, 0.0)
            p.setBrush(face)
            p.drawEllipse(ec, ew / 2, eh / 2)
            p.setBrush(line)
            p.drawEllipse(ec, size * 0.045, size * 0.045)
        p.setBrush(Qt.BrushStyle.NoBrush)
        nose_tip = QtCore.QPointF(sy * size * 0.22, size * 0.24)
        p.drawLine(QtCore.QPointF(0.0, size * 0.1), nose_tip)
        p.drawArc(QtCore.QRectF(-size * 0.17 * squash + sy * size * 0.08, size * 0.32, size * 0.34 * squash, size * 0.14),
                  200 * 16, 140 * 16)
        p.restore()


class CalibrationSequence(QtCore.QObject):
    """Калибровка нескольких мониторов по очереди. Шаг «движение головы» — только в первом окне,
    подобранная модель глаза используется и для остальных мониторов.
    Сигнал done(результаты {ключ монитора: GazeZone} или None, текст ошибки)."""
    done = Signal(object, str)

    def __init__(self, engine, margin: float, targets, parent=None):
        """targets — список (ScreenInfo, QScreen) в порядке калибровки."""
        super().__init__(parent)
        self.engine = engine
        self.margin = margin
        self.targets = list(targets)
        self.results = {}
        self.eye_models: Optional[dict] = None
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
        self._win = CalibrationWindow(self.engine, self.margin, qscreen, title, eye_models=self.eye_models)
        self._win.calibrated.connect(self._one)
        self._win.start()

    def _one(self, zone) -> None:
        if zone is None:
            self.done.emit(None, self._win.error or tr("Калибровка не выполнена"))
            return
        self.eye_models = self._win.eye_models
        self.results[self.targets[self._i][0].key] = zone
        QtCore.QTimer.singleShot(300, self._next)
