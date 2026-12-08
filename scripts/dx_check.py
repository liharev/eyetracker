#!/usr/bin/env python3
"""Проверка моделей .dxnn на плате DEEPX DX-M1M: точность против эталона на CPU и скорость.

    python3 scripts/dx_check.py            # из папки программы, на ROCK 5T с установленной DX-M1M
    python3 scripts/dx_check.py --landmarks a.dxnn b.dxnn   # сравнить варианты модели точек лица
    python3 scripts/dx_check.py --gaze лицо.dxnn радужка.dxnn [...] --photos ПАПКА   # взгляд, пары моделей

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


JITTER = ((0, 1.0), (6, 1.0), (-6, 1.0), (0, 1.06), (0, 0.94), (4, 1.03))   # сдвиг рамки, px; масштаб


def gaze_report(lm_path, iris_path, imgs, det, task, iris_tflite) -> dict:
    """Взгляд на DX-M1M (точки лица + радужка) против того же на CPU при сдвигах рамки лица,
    как при движении головы. Разделяет ошибку поворота головы и положения глаз."""
    g_cpu = GazeEstimator(task, True, backend="opencv", iris_model=iris_tflite)
    g_dx = GazeEstimator(task, True, backend="npu", rknn_path=Path(lm_path), iris_model=iris_tflite,
                         iris_npu=Path(iris_path) if iris_path else None)
    d = {"yaw": [], "pitch": [], "head": [], "eye": [], "miss": 0, "n": 0, "closed": 0, "method": g_dx.method,
         "cpu_ms": []}
    for img in imgs:
        row0 = det.detect(img)[0]
        for sh, k in JITTER:
            r = row0.copy()
            r[0] += sh - r[2] * (k - 1) / 2
            r[1] -= r[3] * (k - 1) / 2
            r[2] *= k
            r[3] *= k
            sa = g_cpu.estimate(img, r)
            c0 = time.process_time()
            sb = g_dx.estimate(img, r)
            d["cpu_ms"].append((time.process_time() - c0) * 1000)
            d["n"] += 1
            if sa is None or sb is None:
                d["miss"] += (sa is None) != (sb is None)
                continue
            d["closed"] += sa.eyes_closed != sb.eyes_closed
            d["yaw"].append(abs(sa.yaw - sb.yaw))
            d["pitch"].append(abs(sa.pitch - sb.pitch))
            d["head"].append(max(abs(sa.head_yaw - sb.head_yaw), abs(sa.head_pitch - sb.head_pitch)))
            d["eye"].append(max(abs(sa.eye_yaw - sb.eye_yaw), abs(sa.eye_pitch - sb.eye_pitch)))
    return d


def fmt(d: dict) -> str:
    if not d["yaw"]:
        return "нет данных"
    med = lambda v: float(np.median(v))  # noqa: E731
    return (f"{d['method']}: расхождение взгляда yaw медиана {med(d['yaw']):.1f}° / макс {max(d['yaw']):.1f}°, "
            f"pitch {med(d['pitch']):.1f}° / {max(d['pitch']):.1f}° (поворот головы {med(d['head']):.1f}°/"
            f"{max(d['head']):.1f}°, глаза {med(d['eye']):.1f}°/{max(d['eye']):.1f}°); "
            f"лицо потеряно {d['miss']} из {d['n']}, глаза закрыты/открыты не совпали {d['closed']}; "
            f"CPU на оценку взгляда {med(d['cpu_ms']):.1f} мс")


def _photos() -> list:
    """--photos ПАПКА — фото для проверки (лучше — лица, которых не было в обучении), иначе tests/data."""
    folder = Path(sys.argv[sys.argv.index("--photos") + 1]) if "--photos" in sys.argv else DATA
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    return [canvas(img) for img in (cv2.imread(str(p)) for p in files) if img is not None]


def main() -> int:
    cv2.setNumThreads(1)       # как в программе (resources.apply_limits): иначе CPU считается за все потоки
    if "--gaze" in sys.argv:
        # --gaze ЛИЦО РАДУЖКА [ЛИЦО РАДУЖКА …] — сравнить пары моделей .dxnn по взгляду
        args = [a for a in sys.argv[sys.argv.index("--gaze") + 1:] if not a.startswith("--")]
        if "--photos" in sys.argv:
            args = [a for a in args if a != sys.argv[sys.argv.index("--photos") + 1]]
        imgs = _photos()
        det = FaceDetector(models.find("yunet"), detect_width=320)
        imgs = [im for im in imgs if det.detect(im).shape[0]]
        print(f"фото с лицом: {len(imgs)}")
        for face, iris in zip(args[0::2], args[1::2]):
            print(Path(face).name, "+", Path(iris).name, "—",
                  fmt(gaze_report(face, iris, imgs, det, models.find("face_landmarker"), models.find("iris_landmark"))))
        return 0
    if "--iris" in sys.argv:
        imgs = [canvas(cv2.imread(str(p))) for p in sorted(DATA.glob("*.jpg"))]
        det = FaceDetector(models.find("yunet"), detect_width=320)
        for ip in sys.argv[sys.argv.index("--iris") + 1:]:
            print(Path(ip).name, "—", fmt(gaze_report(models.find_dxnn("face_landmarks_256.dxnn"), ip, imgs, det,
                                                      models.find("face_landmarker"), models.find("iris_landmark"))))
        return 0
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
    lm_dx = models.find_dxnn("face_landmarks_256.dxnn")
    iris_dx = models.find_dxnn("iris_64.dxnn")
    if not (lm_dx and iris_dx):
        lm_dx = None                                        # без обеих моделей взгляд на DX-M1M не оценивается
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
    g_dx = None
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
    print(f"Поиск лица: расхождение с CPU {worst['box'] * 100:.1f}% ширины лица (окрестность: "
          f"{worst['roi'] * 100:.1f}%)")
    print(f"Распознавание: сходство с CPU {worst['cos']:.4f} (порог распознавания 0.40)")
    if lm_dx is None:
        print("Взгляд: нет face_landmarks_256.dxnn и iris_64.dxnn — при работе на DX-M1M взгляд оценивается на CPU")
    else:
        gr = gaze_report(lm_dx, iris_dx, imgs, cpu_det, task, models.find("iris_landmark"))
        print("Взгляд:", fmt(gr))
        worst["yaw"] = float(np.percentile(gr["yaw"], 90)) if gr["yaw"] else 99.0
        worst["pitch"] = float(np.percentile(gr["pitch"], 90)) if gr["pitch"] else 99.0
        if gr["miss"]:
            worst["yaw"] = 99.0
        g_dx = GazeEstimator(task, True, backend="npu", rknn_path=lm_dx, iris_model=models.find("iris_landmark"),
                             iris_npu=iris_dx)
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
    # взгляд: 90 % расхождений меньше допуска зоны монитора (4°) — граница зоны не «дрожит» до тревоги
    good = worst["box"] < 0.05 and worst["cos"] > 0.95 and worst["yaw"] < 4.0 and worst["pitch"] < 4.0
    print("ИТОГ:", "модели DX-M1M пригодны" if good else "РАСХОЖДЕНИЕ ВЕЛИКО — нужна перекалибровка")
    return 0 if good else 2


if __name__ == "__main__":
    sys.exit(main())
