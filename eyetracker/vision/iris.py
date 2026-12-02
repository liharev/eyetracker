"""Уточнение глаз моделью радужки MediaPipe Iris (iris_landmark.tflite).

Модель точек лица видит глаз размером ~25 px (вырезка лица 256×256), а модель радужки — 64×64
по каждому глазу отдельно: положение радужки, уголков и век определяется в 2–3 раза точнее.
Главное — на нейроускорителе DX-M1M (INT8): у модели точек лица ошибка точек глаза 2–3 px
(10 % ширины глаза → десятки градусов взгляда), а разрешение модели радужки относительно
глаза в несколько раз выше, и квантование её почти не портит.

Вырезка глаза — как в MediaPipe (IrisLandmarkLandmarksToRoi): квадрат 2,3 × расстояние между
уголками, повёрнутый по линии уголков; второй глаз отражается по горизонтали, чтобы модель
всегда видела «левый» глаз. Вход — RGB 0..1 (zero_center: false).
"""
from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np

log = logging.getLogger(__name__)

INPUT = 64
SCALE = 2.3
# (уголок слева на изображении, уголок справа, верхнее веко, нижнее веко, центр радужки) в сетке лица и
# отражать ли вырезку. Точки контура модели радужки: 0 — внешний уголок, 8 — внутренний, 12 — верхнее
# веко, 4 — нижнее; радужка: 0 — центр.
EYES = (
    dict(mesh=(33, 133, 159, 145, 468), contour=(0, 8, 12, 4), flip=False),
    dict(mesh=(362, 263, 386, 374, 473), contour=(8, 0, 12, 4), flip=True),
)


def eye_transform(p_left: np.ndarray, p_right: np.ndarray, flip: bool) -> np.ndarray:
    """Аффинная матрица 2×3: изображение → вырезка глаза 64×64."""
    c = (p_left + p_right) / 2
    d = p_right - p_left
    ang = math.atan2(d[1], d[0])
    side = max(1e-3, float(np.hypot(*d))) * SCALE
    k = INPUT / side
    cs, sn = math.cos(ang), math.sin(ang)
    m = np.array([[k * cs, k * sn, 0.0], [-k * sn, k * cs, 0.0]])
    m[:, 2] = np.array([INPUT / 2, INPUT / 2]) - m[:, :2] @ c
    if flip:
        m = np.array([[-1.0, 0.0, INPUT - 1.0], [0.0, 1.0, 0.0]]) @ np.vstack([m, [0.0, 0.0, 1.0]])
    return m


# ------------------------------------------------------------------ исполнители
class _LiteRT:
    name = "litert"

    def __init__(self, model: bytes):
        try:
            from ai_edge_litert.interpreter import Interpreter
        except ImportError:
            from tflite_runtime.interpreter import Interpreter  # type: ignore
        self._it = Interpreter(model_content=model, num_threads=1)
        self._it.allocate_tensors()
        self._in = self._it.get_input_details()[0]["index"]
        outs = {int(np.prod(o["shape"])): o["index"] for o in self._it.get_output_details()}
        self._contour, self._iris = outs[213], outs[15]

    def run(self, rgb: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        self._it.set_tensor(self._in, (rgb.astype(np.float32) * (1.0 / 255.0))[None])
        self._it.invoke()
        return self._it.get_tensor(self._contour).reshape(71, 3), self._it.get_tensor(self._iris).reshape(5, 3)


class _OpenCV:
    name = "opencv"

    def __init__(self, model: bytes):
        self._net = cv2.dnn.readNetFromTFLite(np.frombuffer(model, np.uint8))
        self._names = self._net.getUnconnectedOutLayersNames()

    def run(self, rgb: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        self._net.setInput(np.ascontiguousarray((rgb.astype(np.float32) * (1.0 / 255.0)).transpose(2, 0, 1)[None]))
        outs = self._net.forward(self._names)
        contour = next(o for o in outs if o.size == 213)
        iris = next(o for o in outs if o.size == 15)
        return contour.reshape(71, 3), iris.reshape(5, 3)


class _Npu:
    """Встроенный NPU RK3588 (.rknn) или DX-M1M (.dxnn); вход uint8 RGB, деление на 255 — в модели."""

    def __init__(self, path: Path, core: str = "auto"):
        from ..accel import DX, backend_of, open_model

        self.name = "dx-m1m" if backend_of(path) == DX else "npu"
        self._model = open_model(path, core)

    def run(self, rgb: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        outs = self._model.run([rgb])
        contour = next(o for o in outs if o.size == 213)
        iris = next(o for o in outs if o.size == 15)
        return contour.reshape(71, 3).astype(np.float64), iris.reshape(5, 3).astype(np.float64)


class IrisRefiner:
    """Заменяет точки глаз (уголки, веки, центр радужки) в результатах модели точек лица."""

    def __init__(self, tflite_path: Optional[Path], npu_path: Optional[Path] = None, backend: str = "auto",
                 core: str = "auto"):
        self._runner = None
        if npu_path is not None:
            self._runner = _Npu(npu_path, core)
        else:
            model = Path(tflite_path).read_bytes()
            if backend in ("auto", "litert"):
                try:
                    self._runner = _LiteRT(model)
                except Exception as exc:  # noqa: BLE001
                    if backend == "litert":
                        raise
                    log.info("LiteRT недоступен (%s) — модель радужки через OpenCV DNN", exc)
            if self._runner is None:
                self._runner = _OpenCV(model)
        self.backend = self._runner.name

    def refine(self, img_rgb: np.ndarray, pts: np.ndarray) -> np.ndarray:
        """img_rgb — изображение, в координатах которого заданы pts (478×3); возвращает копию pts
        с уточнёнными точками глаз."""
        out = pts.copy()
        for eye in EYES:
            a, b, up, low, iris = eye["mesh"]
            m = eye_transform(pts[a, :2].astype(np.float64), pts[b, :2].astype(np.float64), eye["flip"])
            crop = cv2.warpAffine(img_rgb, m, (INPUT, INPUT), flags=cv2.INTER_LINEAR,
                                  borderMode=cv2.BORDER_REPLICATE)
            contour, iris_pts = self._runner.run(crop)
            inv = cv2.invertAffineTransform(m)
            back = lambda q: q[:, :2] @ inv[:, :2].T + inv[:, 2]  # noqa: E731
            c = back(contour)
            ca, cb, cu, cl = eye["contour"]
            out[a, :2], out[b, :2], out[up, :2], out[low, :2] = c[ca], c[cb], c[cu], c[cl]
            out[iris, :2] = back(iris_pts[:1])[0]
        return out
