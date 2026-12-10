"""Оценка направления взгляда.

Основной метод — модель 478 точек лица (включая радужки) из face_landmarker.task,
выполняемая напрямую, без MediaPipe (см. landmarks.py):
    направление взгляда = поворот головы (совмещение с эталонной 3D-моделью лица)
                         + поворот глаз (положение радужки относительно уголков глаз).
Резервный метод — поворот головы по 5 точкам YuNet (почти без затрат CPU).

Все углы — в градусах относительно линии «лицо → камера»:
    yaw   > 0 — взгляд смещён вправо по изображению камеры;
    pitch > 0 — взгляд выше камеры (экран находится НИЖЕ камеры, т.е. pitch < 0).
Вырезка лица выравнивается по линии глаз, а результат поворачивается обратно в
систему координат кадра, поэтому наклон головы набок не искажает оценку.

Модель глаза (версия 1.9). Поворот глаз по положению радужки разные модели и камеры видят по-разному:
у части людей он занижен в 3–4 раза, и когда голова поворачивается, а глаза удерживают точку, взгляд
«уезжает». Поэтому калибровка начинается с шага «смотрите на точку и повторяйте движения головы»: по
нему подбираются усиление по горизонтали и вертикали и исходное положение радужки по вертикали
(fit_eye_model) так, чтобы направление взгляда не менялось при движении головы. Поворот глаз и головы
при этом складываются как вращения (gaze_angles). Подобранная модель хранится вместе с зоной монитора;
зоны прежних калибровок по-прежнему сравниваются со старой формулой (yaw/pitch образца).
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Tuple

import numpy as np

from ..i18n import tr

log = logging.getLogger(__name__)

# Индексы точек MediaPipe Face Mesh
_EYE_A = (33, 133, 159, 145, 468)   # глаз слева на изображении: внешн., внутр. угол, веко верх/низ, радужка
_EYE_B = (362, 263, 386, 374, 473)  # глаз справа на изображении: внутр., внешн. угол, веко верх/низ, радужка
EAR_CLOSED = 0.14


@dataclass
class GazeSample:
    yaw: float
    pitch: float
    head_yaw: float
    head_pitch: float
    eye_yaw: float = 0.0
    eye_pitch: float = 0.0
    eyes_closed: bool = False
    method: str = "head"
    # исходные величины для пересчёта по модели глаза: (поворот головы в выровненной вырезке yaw, pitch;
    # смещение радужки по горизонтали h и вертикали v — доли ширины глаза; наклон головы, рад)
    raw: Optional[Tuple[float, float, float, float, float]] = None


EyeModel = Tuple[float, float, float]      # (усиление по горизонтали, по вертикали, исходное v)


def _vec(yaw: np.ndarray, pitch: np.ndarray) -> np.ndarray:
    y, p = np.radians(yaw), np.radians(pitch)
    return np.stack([np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)], -1)


def gaze_angles(raw, eye: EyeModel) -> Tuple[np.ndarray, np.ndarray]:
    """Направление взгляда по модели глаза: поворот глаза в системе головы, затем поворот головы, затем
    наклон. raw — (N, 5) или (5,); результат — (yaw, pitch) в градусах в системе кадра."""
    r = np.atleast_2d(np.asarray(raw, np.float64))
    hy, hp, h, v, roll = (r[:, i] for i in range(5))
    kx, ky, v0 = eye
    ey = np.degrees(np.arcsin(np.clip(h * kx, -1, 1)))
    ep = -np.degrees(np.arcsin(np.clip((v - v0) * ky, -1, 1)))
    e = _vec(ey, ep)                                          # глаз в системе головы
    y, p = np.radians(hy), np.radians(hp)
    cy, sy, cp, sp = np.cos(y), np.sin(y), np.cos(p), np.sin(p)
    # R = Ry(yaw) · Rx(pitch): «вперёд» головы (0, 0, 1) → направление головы
    x1 = e[:, 0]
    y1 = cp * e[:, 1] + sp * e[:, 2]
    z1 = -sp * e[:, 1] + cp * e[:, 2]
    gx, gy, gz = cy * x1 + sy * z1, y1, -sy * x1 + cy * z1
    # из выровненной вырезки — в систему кадра (как unroll)
    c, s_ = np.cos(roll), np.sin(roll)
    fx, fy = c * gx + s_ * gy, -s_ * gx + c * gy
    return np.degrees(np.arctan2(fx, gz)), np.degrees(np.arcsin(np.clip(fy, -1, 1)))


def _spread(a: np.ndarray) -> float:
    """Устойчивый разброс (MAD × 1,4826): единичные промахи модели не влияют."""
    return float(np.median(np.abs(a - np.median(a))) * 1.4826)


# размах движения головы (градусы), при котором движение засчитано: поворот — по горизонтали,
# наклон к плечу — по наклону, кивок — по вертикали
MIN_HEAD_MOTION = {"yaw": 6.0, "roll": 6.0, "pitch": 4.0}


def _range(a) -> float:
    a = np.asarray(a, np.float64)
    return float(np.percentile(a, 95) - np.percentile(a, 5)) if a.size >= 3 else 0.0


def head_motion(raws) -> dict:
    """Размах движения головы (5–95 перцентиль): поворот, кивок — в системе кадра, без учёта глаз; наклон."""
    r = np.atleast_2d(np.asarray(raws, np.float64))
    if r.shape[0] < 3:
        return {"yaw": 0.0, "pitch": 0.0, "roll": 0.0}
    yaw, pitch = gaze_angles(np.c_[r[:, :2], np.zeros((len(r), 2)), r[:, 4]], (1.0, 1.0, 0.0))
    return {"yaw": _range(yaw), "pitch": _range(pitch), "roll": _range(np.degrees(r[:, 4]))}


def fit_eye_model(raws, fit_vertical: bool = True) -> Tuple[EyeModel, float, float]:
    """Модель глаза, при которой взгляд на неподвижную точку не меняется при движении головы.
    fit_vertical=False — кивка было мало: усиление по вертикали берётся равным горизонтальному.
    → (модель, разброс по горизонтали, разброс по вертикали после подбора, градусы)."""
    r = np.asarray(raws, np.float64)
    gains = np.arange(1.5, 14.01, 0.25)
    v_med = float(np.median(r[:, 3]))
    v0s = v_med + np.arange(-0.04, 0.0401, 0.005)
    kx, ky, v0 = 2.5, 2.5, v_med
    for _ in range(3):               # покоординатный поиск: усиление по горизонтали, по вертикали, исходное v
        kx = min(gains, key=lambda k: _spread(gaze_angles(r, (k, ky if fit_vertical else k, v0))[0]))
        ky = min(gains, key=lambda k: _spread(gaze_angles(r, (kx, k, v0))[1])) if fit_vertical else kx
        v0 = min(v0s, key=lambda v: sum(_spread(a) for a in gaze_angles(r, (kx, ky, v))))
    yaw, pitch = gaze_angles(r, (kx, ky, v0))
    return (float(kx), float(ky), float(v0)), _spread(yaw), _spread(pitch)


@dataclass
class GazeZone:
    yaw_min: float
    yaw_max: float
    pitch_min: float
    pitch_max: float
    margin: float = 0.0
    backend: str = ""          # на каком ускорителе получена калибровкой (rk / dx / cpu)
    alt: dict = field(default_factory=dict, compare=False)   # {ускоритель: GazeZone} той же калибровки
    eye: Optional[EyeModel] = None      # модель глаза калибровки; None — прежняя формула (yaw/pitch образца)

    def angles(self, s: "GazeSample") -> Tuple[float, float]:
        """Углы образца в системе этой зоны."""
        if self.eye is not None and s.raw is not None:
            y, p = gaze_angles(s.raw, self.eye)
            return float(y[0]), float(p[0])
        return s.yaw, s.pitch

    def contains(self, yaw: float, pitch: float) -> bool:
        m = self.margin
        return (self.yaw_min - m <= yaw <= self.yaw_max + m) and (self.pitch_min - m <= pitch <= self.pitch_max + m)

    @classmethod
    def from_points(cls, points, margin: float = 4.0, min_span: float = 6.0) -> "GazeZone":
        arr = np.asarray(points, dtype=np.float64)
        if arr.ndim != 2 or arr.shape[0] < 2:
            raise ValueError(tr("Недостаточно точек калибровки"))
        ymin, ymax = float(arr[:, 0].min()), float(arr[:, 0].max())
        pmin, pmax = float(arr[:, 1].min()), float(arr[:, 1].max())
        if ymax - ymin < min_span:
            c = (ymax + ymin) / 2
            ymin, ymax = c - min_span / 2, c + min_span / 2
        if pmax - pmin < min_span:
            c = (pmax + pmin) / 2
            pmin, pmax = c - min_span / 2, c + min_span / 2
        return cls(ymin, ymax, pmin, pmax, margin)


def _asin_deg(x: float) -> float:
    return math.degrees(math.asin(max(-1.0, min(1.0, x))))


def head_pose_from_yunet(row: np.ndarray) -> Tuple[float, float]:
    """Грубая оценка (yaw, pitch) головы по 5 точкам YuNet."""
    re = row[4:6].astype(np.float64)
    le = row[6:8].astype(np.float64)
    nose = row[8:10].astype(np.float64)
    mouth = (row[10:12].astype(np.float64) + row[12:14].astype(np.float64)) / 2
    eye_mid = (re + le) / 2
    eye_vec = le - re
    eye_dist = float(np.linalg.norm(eye_vec))
    if eye_dist < 1e-3:
        return 0.0, 0.0
    ex = eye_vec / eye_dist
    ey = np.array([-ex[1], ex[0]])  # «вниз» в системе координат глаз
    d = float(np.dot(nose - eye_mid, ex)) / eye_dist
    yaw = _asin_deg(d / 0.65)
    em = float(np.dot(mouth - eye_mid, ey))
    if em < 1e-3:
        return yaw, 0.0
    r = float(np.dot(nose - eye_mid, ey)) / em
    pitch = _asin_deg((0.55 - r) / 0.45)
    return yaw, pitch


def unroll(yaw: float, pitch: float, roll: float) -> Tuple[float, float]:
    """Переводит направление из выровненной по глазам вырезки в систему координат кадра."""
    y, p = math.radians(yaw), math.radians(pitch)
    d = np.array([math.sin(y) * math.cos(p), math.sin(p), math.cos(y) * math.cos(p)])
    c, s = math.cos(roll), math.sin(roll)
    d = np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]]) @ d
    return math.degrees(math.atan2(d[0], d[2])), _asin_deg(d[1])


class GazeEstimator:
    """precise=True — модель точек лица (LiteRT или OpenCV DNN); иначе — поворот головы по YuNet."""

    def __init__(self, landmarker_model: Optional[Path], precise: bool = True, eye_gain: float = 2.5,
                 backend: str = "auto", rknn_path: Optional[Path] = None, core: str = "auto",
                 iris_model: Optional[Path] = None, iris_npu: Optional[Path] = None):
        self.eye_gain = eye_gain
        self._landmarks = None
        self.method = "head"
        if precise and landmarker_model:
            try:
                from .landmarks import FaceLandmarks

                try:
                    self._landmarks = FaceLandmarks(landmarker_model, backend, rknn_path, core)
                except Exception as exc:  # noqa: BLE001
                    if backend != "npu":
                        raise
                    log.warning("Модель точек лица на NPU не запустилась (%s) — используется CPU", exc)
                    self._landmarks = FaceLandmarks(landmarker_model, "auto")
                self._landmarks.iris = self._make_iris(iris_model, iris_npu, backend, core)
                if self._landmarks.iris is None and getattr(self._landmarks._runner, "head_only", False):
                    # модель без точек глаз, а модели радужки нет — полная модель точек лица на CPU
                    log.warning("Модель радужки недоступна — модель точек лица выполняется на CPU")
                    self._landmarks = FaceLandmarks(landmarker_model, "auto")
                self.method = tr("радужка") + "/" + self._landmarks.backend
                if self._landmarks.iris is not None and self._landmarks.iris.backend != self._landmarks.backend:
                    self.method += "+" + self._landmarks.iris.backend
                log.info("Оценка взгляда: модель точек лица (%s, 1 поток), радужка (%s) + поворот головы",
                         self._landmarks.backend, self._landmarks.iris.backend if self._landmarks.iris else "—")
            except Exception as exc:  # noqa: BLE001
                log.warning("Модель точек лица недоступна (%s) — оценка по повороту головы", exc)
                self._landmarks = None
        if self._landmarks is None:
            log.info("Оценка взгляда: поворот головы по 5 точкам YuNet")

    @staticmethod
    def _make_iris(tflite: Optional[Path], npu_path: Optional[Path], backend: str, core: str):
        """Модель радужки: на ускорителе, если есть файл для него, иначе на CPU; без файла — None
        (тогда глаза берутся из модели точек лица)."""
        from .iris import IrisRefiner

        for path in ([npu_path] if npu_path else []) + [None]:
            if path is None and not tflite:
                break
            try:
                return IrisRefiner(tflite, path, "auto" if backend == "npu" else backend, core)
            except Exception as exc:  # noqa: BLE001
                log.warning("Модель радужки (%s) не запустилась: %s", path or "CPU", exc)
        return None

    def close(self) -> None:
        self._landmarks = None

    def estimate(self, frame: np.ndarray, row: np.ndarray) -> Optional[GazeSample]:
        if self._landmarks is None:
            yaw, pitch = head_pose_from_yunet(row)
            return GazeSample(yaw, pitch, yaw, pitch, method="head")
        res = self._landmarks.detect(frame, row)
        if res is None:
            return None  # лицо найдено детектором, но точки — нет: сильный поворот
        pts, rot, roll = res
        from .landmarks import head_angles

        head_yaw, head_pitch = head_angles(rot)
        p2 = pts[:, :2].astype(np.float64)
        s = self.compose(p2, head_yaw, head_pitch, self.eye_gain)
        s.raw = (head_yaw, head_pitch, *self.iris_offsets(p2), roll)
        s.yaw, s.pitch = unroll(s.yaw, s.pitch, roll)
        s.head_yaw, s.head_pitch = unroll(s.head_yaw, s.head_pitch, roll)
        s.method = self.method
        return s

    @classmethod
    def iris_offsets(cls, pts: np.ndarray) -> Tuple[float, float]:
        """Смещение радужки (h, v) обоих глаз с весом по ширине глаза."""
        ha, va, _, wa = cls.eye_metrics(pts, _EYE_A)
        hb, vb, _, wb = cls.eye_metrics(pts, _EYE_B)
        w = wa + wb
        if w <= 0:
            return 0.0, 0.0
        return (ha * wa + hb * wb) / w, (va * wa + vb * wb) / w

    @staticmethod
    def eye_metrics(pts: np.ndarray, idx) -> Tuple[float, float, float, float]:
        """(горизонт. смещение радужки −0.5..0.5, вертик. смещение, EAR, ширина глаза)."""
        a, b, up, low, iris = (pts[i] for i in idx)
        v = b - a
        width2 = float(np.dot(v, v))
        if width2 < 1e-10:
            return 0.0, 0.0, 0.0, 0.0
        rel = iris - a
        horiz = float(np.dot(rel, v)) / width2 - 0.5
        vert = float(v[0] * rel[1] - v[1] * rel[0]) / width2   # > 0 — радужка ниже линии уголков
        ear = float(np.linalg.norm(up - low)) / math.sqrt(width2)
        return horiz, vert, ear, math.sqrt(width2)

    @classmethod
    def compose(cls, pts: np.ndarray, head_yaw: float, head_pitch: float, gain: float) -> GazeSample:
        ha, va, ear_a, wa = cls.eye_metrics(pts, _EYE_A)
        hb, vb, ear_b, wb = cls.eye_metrics(pts, _EYE_B)
        total_w = wa + wb
        if total_w <= 0:
            return GazeSample(head_yaw, head_pitch, head_yaw, head_pitch, method="landmarks")
        # при повороте головы ближний к камере глаз виден лучше — даём ему больший вес
        horiz = (ha * wa + hb * wb) / total_w
        vert = (va * wa + vb * wb) / total_w
        ear = (ear_a * wa + ear_b * wb) / total_w
        closed = ear < EAR_CLOSED
        if closed:
            eye_yaw = eye_pitch = 0.0
        else:
            eye_yaw = _asin_deg(horiz * gain)
            eye_pitch = -_asin_deg(vert * gain)
        return GazeSample(
            yaw=head_yaw + eye_yaw,
            pitch=head_pitch + eye_pitch,
            head_yaw=head_yaw,
            head_pitch=head_pitch,
            eye_yaw=eye_yaw,
            eye_pitch=eye_pitch,
            eyes_closed=closed,
            method="landmarks",
        )
