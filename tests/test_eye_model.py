"""Модель глаза: подбор по движению головы при взгляде на неподвижную точку (версия 1.9)."""
import math

import numpy as np
import pytest

from eyetracker import monitors as mon
from eyetracker.config import MonitorConfig
from eyetracker.vision.gaze import GazeSample, GazeZone, fit_eye_model, gaze_angles, head_motion, unroll


def _rot(y, p):
    y, p = math.radians(y), math.radians(p)
    ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    rx = np.array([[1, 0, 0], [0, math.cos(p), math.sin(p)], [0, -math.sin(p), math.cos(p)]])
    return ry @ rx


def synth(target=(10.0, 8.0), true=(8.0, 5.0, -0.06), n=80, noise=0.0, seed=1, motion=1.0):
    """Образцы «голова двигается, взгляд на точке»: что увидела бы программа при истинной модели глаза true."""
    rnd = np.random.default_rng(seed)
    kx, ky, v0 = true
    ty, tp = map(math.radians, target)
    g = np.array([math.sin(ty) * math.cos(tp), math.sin(tp), math.cos(ty) * math.cos(tp)])
    out = []
    for i in range(n):
        hy = 8 + motion * 18 * math.sin(i / 5)
        hp = -1 + motion * 9 * math.sin(i / 7)
        roll = math.radians(motion * 18 * math.sin(i / 4))
        c, s = math.cos(-roll), math.sin(-roll)
        gc = np.array([c * g[0] + s * g[1], -s * g[0] + c * g[1], g[2]])       # из кадра в вырезку
        e = _rot(hy, hp).T @ gc                                               # глаз в системе головы
        ey, ep = math.atan2(e[0], e[2]), math.asin(e[1])
        h = math.sin(ey) / kx + rnd.normal(0, noise)
        v = v0 - math.sin(ep) / ky + rnd.normal(0, noise)
        out.append((hy, hp, h, v, roll))
    return out


def test_gaze_angles_matches_old_formula_for_small_angles():
    raw = (10.0, -5.0, 0.03, -0.02, math.radians(15))
    y, p = gaze_angles(raw, (2.4, 2.4, 0.0))
    ey, ep = math.degrees(math.asin(0.03 * 2.4)), -math.degrees(math.asin(-0.02 * 2.4))
    oy, op = unroll(10 + ey, -5 + ep, math.radians(15))
    assert abs(y[0] - oy) < 0.2 and abs(p[0] - op) < 0.2


def test_fit_recovers_eye_model():
    raws = synth(noise=0.002)
    (kx, ky, v0), sy, sp = fit_eye_model(raws)
    assert abs(kx - 8.0) <= 1.0 and abs(ky - 5.0) <= 1.5 and abs(v0 + 0.06) <= 0.01
    assert sy < 2.0 and sp < 2.0
    y, p = gaze_angles(raws, (kx, ky, v0))
    assert abs(np.median(y) - 10.0) < 2.0 and abs(np.median(p) - 8.0) < 2.0
    # прежняя формула с усилением 2.4 «уводит» взгляд при движении головы
    y_old, _ = gaze_angles(raws, (2.4, 2.4, 0.0))
    assert np.std(y_old) > 3 * np.std(y)


def test_head_motion_check():
    assert all(head_motion(synth())[k] > 10 for k in ("yaw", "roll"))
    still = head_motion(synth(motion=0.1))
    assert still["yaw"] < 8 and still["roll"] < 8


def test_zone_with_eye_model_and_storage():
    raws = synth()
    eye = fit_eye_model(raws)[0]
    zone = GazeZone(5, 15, 3, 13, eye=eye)
    s = GazeSample(yaw=-30.0, pitch=30.0, head_yaw=0, head_pitch=0, raw=raws[10])   # старые углы — далеко
    y, p = zone.angles(s)
    assert zone.contains(y, p)
    legacy = GazeZone(5, 15, 3, 13)
    assert legacy.angles(s) == (-30.0, 30.0)
    # хранение в настройках монитора и обратно
    zone.backend = "rk"
    zone.alt = {"dx": GazeZone(6, 16, 2, 12, eye=eye)}
    mc = MonitorConfig()
    mon.store_calibration(mc, zone)
    assert len(mc.eye) == 3 and len(mc.accel_zones["dx"]) == 7
    assert mon.zone_of(mc).eye is not None and mon.accel_zones_of(mc)["dx"].eye is not None
    mz = mon.MonitorZone("k", "M", mon.zone_of(mc), True, True, mon.accel_zones_of(mc))
    assert mon.classify_sample([mz], s, 0.0) is mz
    assert mon.classify([mz], s.yaw, s.pitch, 0.0) is None


@pytest.mark.parametrize("t", [0.0, 2.0, 5.0, 10.0, 13.4])
def test_head_animation_pose(t):
    from eyetracker.ui.calibration import HEAD_MOTIONS, head_pose_at
    kind, yaw, roll, nod = head_pose_at(t)
    assert kind in {k for k, _ in HEAD_MOTIONS}
    assert sum(1 for a in (yaw, roll, nod) if a != 0.0) <= 1


class _FakeEngine:
    """Движок для окна калибровки: голова двигается, взгляд — на текущей точке (истинная модель глаза 8/5)."""
    active_backend = "rk"

    def __init__(self, win_ref):
        self.calibration_mode = False
        self.win_ref = win_ref
        self.i = 0
        self.still = False

    def latest_gaze(self):
        from eyetracker.ui.calibration import POINTS
        w = self.win_ref[0]
        self.i += 1
        if w is not None and w.phase in ("settle", "collect") and 0 <= w.idx < len(POINTS):
            fx, fy = POINTS[w.idx]
            target = ((fx - 0.5) * 40, (0.5 - fy) * 25 + 8)       # монитор ~40° × 25°
        else:
            target = (10.0, 8.0)
        raw = synth(target=target, n=1, seed=self.i, motion=0.0 if self.still else 1.0)[0]
        if not self.still:
            raw = synth(target=target, n=200, seed=self.i)[self.i % 200]
        y, p = gaze_angles(raw, (2.4, 2.4, 0.0))
        return self.i * 0.01, GazeSample(float(y[0]), float(p[0]), 0, 0, raw=raw)

    def latest_gaze_alt(self):
        return {}


def _run_window(still: bool):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from eyetracker.qt import QtCore, QtWidgets
    from eyetracker.ui import calibration as cal
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(["t"])
    saved = (cal.HEAD_PERIOD, cal.HEAD_STEP_S, cal.HEAD_INTRO_MS, cal.SETTLE_MS, cal.COLLECT_MS, cal.HEAD_ATTEMPTS)
    cal.HEAD_PERIOD, cal.HEAD_INTRO_MS, cal.SETTLE_MS, cal.COLLECT_MS, cal.HEAD_ATTEMPTS = 0.6, 10, 10, 300, 1
    cal.HEAD_STEP_S = 2.0
    ref = [None]
    eng = _FakeEngine(ref)
    eng.still = still
    win = cal.CalibrationWindow(eng, 4.0)
    ref[0] = win
    out = {}
    win.calibrated.connect(lambda z: out.setdefault("zone", z))
    QtCore.QTimer.singleShot(0, lambda: QtCore.QTimer.singleShot(0, win._head_intro))
    win.show()
    deadline = QtCore.QDeadlineTimer(30000)
    while "zone" not in out and not deadline.hasExpired():
        app.processEvents(QtCore.QEventLoop.ProcessEventsFlag.AllEvents, 50)
    (cal.HEAD_PERIOD, cal.HEAD_STEP_S, cal.HEAD_INTRO_MS, cal.SETTLE_MS, cal.COLLECT_MS, cal.HEAD_ATTEMPTS) = saved
    return out.get("zone", "timeout"), win


def test_calibration_window_fits_eye_model():
    zone, win = _run_window(still=False)
    assert isinstance(zone, GazeZone), (zone, win.error)
    assert zone.eye is not None and abs(zone.eye[0] - 8.0) <= 1.5
    # зона — около 40° × 25° (монитор), а не сжатая в 3–4 раза
    assert 30 < zone.yaw_max - zone.yaw_min < 50 and 17 < zone.pitch_max - zone.pitch_min < 33


def test_calibration_window_rejects_still_head():
    zone, win = _run_window(still=True)
    assert zone is None and "Не засчитано" in win.error


def test_motion_ranges_by_segment():
    """Каждое движение засчитывается по своему отрезку; без кивка — вертикаль как горизонталь."""
    from eyetracker.ui import calibration as cal
    samples = []
    for i in range(150):
        t = i * 0.09
        kind, yaw, roll, nod = cal.head_pose_at(t)
        samples.append((t + cal.LAG_S, (8 + yaw * 0.8, -1 + nod * 0.3, 0.0, -0.06, math.radians(roll * 0.8))))
    r = cal.motion_ranges(samples)
    assert r["turn"] > 20 and r["tilt"] > 20 and r["nod"] > 4
    raws = synth(noise=0.002)
    eye, sy, sp = fit_eye_model(raws, fit_vertical=False)
    assert eye[0] == eye[1]
