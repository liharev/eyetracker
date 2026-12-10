#!/usr/bin/env python3
"""Проверка модели «маска на лице» на фото: точность и время на CPU, встроенном NPU и DX-M1M.

    python3 scripts/mask_check.py --mask ПАПКА_ЛИЦ_В_МАСКАХ --nomask ПАПКА_ЛИЦ_БЕЗ_МАСОК

Лицо на фото ищется детектором программы (YuNet), модель маски запускается на вырезке вокруг него —
так же, как в программе. Фото без найденного лица не учитываются.
"""
import argparse
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from eyetracker import models  # noqa: E402
from eyetracker.vision.detector import FaceDetector  # noqa: E402
from eyetracker.vision.mask import MaskDetector  # noqa: E402


def load(folder: Path, label: bool, det):
    out, total = [], 0
    for p in sorted(folder.iterdir()):
        img = cv2.imread(str(p))
        if img is None:
            continue
        total += 1
        d = det.detect(img)
        if d.shape[0]:
            out.append((label, img, max(d, key=lambda r: r[2] * r[3])))
    return out, total


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mask", type=Path, required=True)
    ap.add_argument("--nomask", type=Path, required=True)
    a = ap.parse_args()
    det = FaceDetector(models.find("yunet"), detect_width=0)
    with_m, n_m = load(a.mask, True, det)
    without, n_n = load(a.nomask, False, det)
    print(f"лицо найдено: в масках {len(with_m)} из {n_m}, без масок {len(without)} из {n_n}")
    data = with_m + without
    variants = [("CPU", dict(onnx_path=models.find_in("mask", "face_mask_260.onnx")))]
    for name, path in (("NPU RK3588", models.find_rknn("face_mask_260.rknn")),
                       ("DX-M1M", models.find_dxnn("face_mask_260.dxnn"))):
        if path is not None:
            variants.append((name, dict(npu_path=path)))
    ref = None
    for name, kw in variants:
        try:
            md = MaskDetector(**kw)
        except Exception as exc:  # noqa: BLE001
            print(f"{name}: не запустилась ({exc})")
            continue
        md.check(data[0][1], data[0][2])
        res, cpu = [], []
        for label, img, row in data:
            c0 = time.process_time()
            res.append(md.check(img, row))
            cpu.append((time.process_time() - c0) * 1000)
        ok_m = sum(r for (l, _, _), r in zip(data, res) if l) / max(1, len(with_m))
        ok_n = sum(not r for (l, _, _), r in zip(data, res) if not l) / max(1, len(without))
        agree = "" if ref is None else f"; совпадает с CPU: {np.mean(np.array(res) == np.array(ref)) * 100:.1f}%"
        print(f"{name}: маска распознана {ok_m * 100:.1f}%, без маски {ok_n * 100:.1f}%; "
              f"CPU на проверку {np.median(cpu):.1f} мс{agree}")
        if ref is None:
            ref = res
        md.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
