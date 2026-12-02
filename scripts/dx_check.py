#!/usr/bin/env python3
"""Проверка моделей .dxnn на плате DEEPX DX-M1M: точность против эталона на CPU и скорость.

    python3 scripts/dx_check.py            # из папки программы, на ROCK 5T с установленной DX-M1M
    python3 scripts/dx_check.py --landmarks a.dxnn b.dxnn   # сравнить варианты модели точек лица

Нужны исходные модели (python3 -m eyetracker --download-models) и тестовые фото
(scripts/fetch_test_data.sh). Для каждой модели печатает формат входа/выходов, расхождение с CPU
и время вызова; в конце — состояние платы (температура, загрузка ядер, частота, память).
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from eyetracker import dxrt, models  # noqa: E402
from eyetracker.devtools import canvas  # noqa: E402
from eyetracker.vision.detector import FaceDetector, NpuFaceDetector  # noqa: E402
from eyetracker.vision.gaze import GazeEstimator  # noqa: E402
from eyetracker.vision.recognizer import FaceEmbedder, NpuFaceEmbedder  # noqa: E402

DATA = ROOT / "tests" / "data"


def timed(fn, n=30):
    fn()
    t0 = time.perf_counter()
    for _ in range(n):
        fn()
    return (time.perf_counter() - t0) / n * 1000


def compare_landmarks(paths, imgs, cpu_det, task) -> None:
    """Сравнение нескольких вариантов модели точек лица (.dxnn) с CPU."""
    g_cpu = GazeEstimator(task, True, backend="opencv")
    for p in paths:
        g = GazeEstimator(task, True, backend="npu", rknn_path=Path(p))
        errs, miss = [], 0
        for img in imgs:
            row = cpu_det.detect(img)[0]
            la, lb = g_cpu._landmarks.detect(img, row), g._landmarks.detect(img, row)
            if la is None or lb is None:
                miss += la is not None
                continue
            errs.append(float(np.abs(la[0][:, :2] - lb[0][:, :2]).mean()))
        print(f"{Path(p).name}: метод {g.method}; лицо не найдено {miss} из {len(imgs)}; "
              f"ср. ошибка точек {max(errs) if errs else float('nan'):.2f} px")


def main() -> int:
    if "--landmarks" in sys.argv:
        imgs = [canvas(cv2.imread(str(p))) for p in sorted(DATA.glob("*.jpg"))]
        compare_landmarks(sys.argv[sys.argv.index("--landmarks") + 1:], imgs,
                          FaceDetector(models.find("yunet"), detect_width=320), models.find("face_landmarker"))
        return 0
    ok, why = dxrt.availability()
    print(f"DX-M1M: {why}")
    if not ok:
        return 1
    files = {n: models.find_dxnn(n) for n in ("yunet_320x256.dxnn", "yunet_128x128.dxnn", "sface_112.dxnn")}
    lm_dx = models.find_dxnn("face_landmarks_256.dxnn")     # необязательна: по умолчанию взгляд на CPU
    missing = [n for n, p in files.items() if p is None]
    if missing:
        print("нет моделей:", ", ".join(missing))
        return 1
    for n, p in files.items():
        m = dxrt.DxModel(p)
        size = {"yunet_320x256.dxnn": (256, 320), "yunet_128x128.dxnn": (128, 128), "sface_112.dxnn": (112, 112),
                "face_landmarks_256.dxnn": (256, 256)}[n]
        outs = m.run([np.zeros((*size, 3), np.uint8)])
        print(f"{n}: вход {m.input_size} байт; выходы:",
              ", ".join(f"{name}{tuple(o.shape)}:{o.dtype}" for name, o in zip(m.output_names or ["?"] * len(outs),
                                                                              outs)))
        m.close()

    imgs = [canvas(cv2.imread(str(p))) for p in sorted(DATA.glob("*.jpg"))]
    if not imgs:
        print("нет тестовых фото: scripts/fetch_test_data.sh")
        return 1
    cpu_det = FaceDetector(models.find("yunet"), detect_width=320)
    dx_det = NpuFaceDetector(files["yunet_320x256.dxnn"], files["yunet_128x128.dxnn"])
    cpu_emb, dx_emb = FaceEmbedder(models.find("sface")), NpuFaceEmbedder(files["sface_112.dxnn"])
    task = models.find("face_landmarker")
    g_cpu = GazeEstimator(task, True, backend="opencv")
    g_dx = GazeEstimator(task, True, backend="npu", rknn_path=lm_dx) if lm_dx else None
    worst = {"box": 0.0, "roi": 0.0, "cos": 1.0, "yaw": 0.0, "pitch": 0.0, "pts": 0.0}
    for img in imgs:
        a, b = cpu_det.detect(img), dx_det.detect(img)
        print(f"лиц: CPU {a.shape[0]}, DX-M1M {b.shape[0]}")
        if a.shape[0] == 0 or b.shape[0] == 0:
            worst["box"] = 1.0
            continue
        worst["box"] = max(worst["box"], float(np.abs(a[0, :14] - b[0, :14]).max() / a[0, 2]))
        ra, rb = cpu_det.detect_rois(img, a), dx_det.detect_rois(img, a)
        if ra.shape[0] and rb.shape[0]:
            worst["roi"] = max(worst["roi"], float(np.abs(ra[0, :14] - rb[0, :14]).max() / ra[0, 2]))
        worst["cos"] = min(worst["cos"], float(cpu_emb.embed(img, a[0]) @ dx_emb.embed(img, a[0])))
        if g_dx is None:
            continue
        la, lb = g_cpu._landmarks.detect(img, a[0]), g_dx._landmarks.detect(img, a[0])
        if la is None or lb is None:
            print(f"  точки лица: CPU {'нет' if la is None else 'есть'}, DX-M1M {'нет' if lb is None else 'есть'}")
            if (la is None) != (lb is None):
                worst["yaw"] = worst["pitch"] = 99.0
            continue
        worst["pts"] = max(worst["pts"], float(np.abs(la[0][:, :2] - lb[0][:, :2]).mean()))
        sa, sb = g_cpu.estimate(img, a[0]), g_dx.estimate(img, a[0])
        worst["yaw"] = max(worst["yaw"], abs(sa.yaw - sb.yaw))
        worst["pitch"] = max(worst["pitch"], abs(sa.pitch - sb.pitch))
    print(f"Поиск лица: расхождение с CPU {worst['box'] * 100:.1f}% ширины лица (окрестность: "
          f"{worst['roi'] * 100:.1f}%)")
    print(f"Распознавание: сходство с CPU {worst['cos']:.4f} (порог распознавания 0.40)")
    if g_dx is None:
        print("Взгляд: модели точек лица для DX-M1M нет — при работе на DX-M1M взгляд оценивается на CPU")
    else:
        print(f"Взгляд: расхождение точек лица {worst['pts']:.2f} px из 256; yaw {worst['yaw']:.2f}°, "
              f"pitch {worst['pitch']:.2f}°")

    img = imgs[0]
    row = cpu_det.detect(img)[0]
    print("Время вызова на DX-M1M, мс: "
          f"кадр {timed(lambda: dx_det.detect(img)):.1f}; окрестность {timed(lambda: dx_det.detect_rois(img, [row])):.1f}; "
          f"распознавание {timed(lambda: dx_emb.embed(img, row)):.1f}"
          + (f"; взгляд {timed(lambda: g_dx.estimate(img, row)):.1f}" if g_dx else ""))
    st = dxrt.read_status()
    if st:
        print(f"Плата: {st.variant} {st.board}, FW {st.firmware}, PCIe {st.pcie}; температура {st.temps} °C; "
              f"загрузка {['%.0f%%' % u for u in st.utilization]}; частота {st.clocks} МГц; "
              f"напряжение {st.voltages} мВ; память {st.mem_used / 2 ** 20:.0f} МБ из {st.mem_total / 2 ** 30:.2f} ГБ")
    good = worst["box"] < 0.05 and worst["cos"] > 0.95 and worst["yaw"] < 2.0 and worst["pitch"] < 2.0
    print("ИТОГ:", "модели DX-M1M пригодны" if good else "РАСХОЖДЕНИЕ ВЕЛИКО — нужна перекалибровка")
    return 0 if good else 2


if __name__ == "__main__":
    sys.exit(main())
