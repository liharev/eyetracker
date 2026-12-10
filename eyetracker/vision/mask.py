"""Маска на лице: есть / нет (модель AIZOO FaceMaskDetection, лицензия MIT).

Модель — небольшой детектор лиц в масках (вход 260×260). Программа уже знает, где лицо, поэтому
модель запускается на квадратной вырезке вокруг него (2 размера рамки лица) и берётся лучшая
оценка каждого класса: «в маске» — если оценка маски не ниже оценки «без маски» более чем на 0,1.
На 652 фото с найденным лицом (набор Face-Mask-Detection, не участвовал в обучении модели):
маска распознана в 96 % случаев, лицо без маски — в 99,7 %.

Запускается только для событий с лицом (несколько раз в минуту), а не на каждом кадре:
на встроенном NPU RK3588 (.rknn), на DX-M1M (.dxnn) или на CPU (OpenCV DNN, ~1,4 GFLOP).
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

log = logging.getLogger(__name__)

INPUT = 260
SCALE = 2.0          # сторона вырезки — во столько раз больше рамки лица
MARGIN = -0.1        # «в маске», если оценка маски − оценка «без маски» > MARGIN


def crop(frame_bgr: np.ndarray, box) -> np.ndarray:
    """Квадратная вырезка RGB 260×260 вокруг лица (края кадра повторяются)."""
    x, y, w, h = (float(v) for v in box[:4])
    side = max(w, h) * SCALE
    k = INPUT / side
    cx, cy = x + w / 2, y + h / 2
    m = np.float32([[k, 0, INPUT / 2 - cx * k], [0, k, INPUT / 2 - cy * k]])
    out = cv2.warpAffine(frame_bgr, m, (INPUT, INPUT), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return cv2.cvtColor(out, cv2.COLOR_BGR2RGB)


def decide(outs) -> bool:
    """outs — оценки классов пяти карт признаков (8 каналов = 4 якоря × [маска, без маски], до сигмоиды)
    в любом порядке осей (NCHW на CPU и DX-M1M, плоский вектор NCHW на встроенном NPU): ось каналов —
    та, где 8 (размеры карт — 33, 17, 9, 5, 3)."""
    best = np.full(2, -np.inf, np.float32)
    for o in outs:
        a = np.asarray(o, np.float32)
        if a.ndim == 1:
            a = a.reshape(8, -1).T                 # встроенный NPU: NCHW, развёрнутый в вектор
        else:
            a = np.moveaxis(a, list(a.shape).index(8), -1)
        best = np.maximum(best, a.reshape(-1, 2).max(axis=0))
    mask, nomask = 1.0 / (1.0 + np.exp(-best))
    return float(mask - nomask) > MARGIN


class MaskDetector:
    """check(кадр BGR, рамка лица) → True (в маске) / False (без маски)."""

    def __init__(self, onnx_path: Optional[Path] = None, npu_path: Optional[Path] = None, core: str = "auto"):
        self._npu = None
        self._net = None
        self.method = "cpu"
        if npu_path is not None:
            from ..accel import DX, backend_of, open_model

            self._npu = open_model(Path(npu_path), core)
            self.method = "dx-m1m" if backend_of(npu_path) == DX else "npu"
        else:
            self._net = cv2.dnn.readNetFromONNX(str(onnx_path))

    def check(self, frame_bgr: np.ndarray, box) -> bool:
        rgb = crop(frame_bgr, box)
        if self._npu is not None:
            outs = self._npu.run([rgb])
        else:
            self._net.setInput(cv2.dnn.blobFromImage(rgb, 1.0, (INPUT, INPUT)))
            outs = self._net.forward(list(self._net.getUnconnectedOutLayersNames()))
        return decide(outs)

    def close(self) -> None:
        if self._npu is not None and hasattr(self._npu, "close"):
            self._npu.close()
        self._npu = None
