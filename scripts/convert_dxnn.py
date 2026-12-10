#!/usr/bin/env python3
"""Компиляция моделей CAMAI для ускорителя DEEPX DX-M1M (формат .dxnn, INT8).

Компилятор DX-COM работает только на ПК с Linux x86_64 (Python 3.8–3.14):

    python3 -m venv dxcom-venv && dxcom-venv/bin/pip install "dx-com==2.5.0"
    # модель точек лица хранится в TFLite — для перевода в ONNX нужен tf2onnx (отдельное окружение):
    python3 -m venv tf-venv && tf-venv/bin/pip install tensorflow-cpu tf2onnx
    dxcom-venv/bin/python scripts/convert_dxnn.py --models ~/.local/share/eyetracker/models \\
        --photos ПАПКА_С_ФОТО_ЛИЦ --tf-python tf-venv/bin/python --out models/dxnn

DX-COM 2.5 создаёт .dxnn версии 9 — их загружает DX-RT 3.5 и новее.

DX-M1M считает в INT8, поэтому компилятору нужен калибровочный набор: --photos — папка с
фотографиями лиц (50–100 разных людей, освещение, ракурсы). Из каждого фото скрипт готовит
входы ровно того вида, что подаёт программа (кадр 320×256, окрестность 128×128, выровненное
лицо 112×112, вырезка 256×256), с небольшими искажениями (масштаб, сдвиг, поворот, яркость).
Все модели принимают uint8 0..255 в NHWC — нормализация встроена в граф.
Точность проверяется на плате: python3 scripts/dx_check.py.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from eyetracker.vision import landmarks as lm_mod  # noqa: E402
from eyetracker.vision.detector import ROI_EXPAND  # noqa: E402
from eyetracker.vision.recognizer import align_face  # noqa: E402
from eyetracker.vision.yunet_decode import letterbox  # noqa: E402

SPECS = {
    "yunet_320x256.dxnn": dict(src="face_detection_yunet_2023mar.onnx", size=(320, 256),
                               note="YuNet, полный кадр (BGR, 0..255)"),
    "yunet_128x128.dxnn": dict(src="face_detection_yunet_2023mar.onnx", size=(128, 128),
                               note="YuNet, окрестность лица (BGR, 0..255)"),
    "sface_112.dxnn": dict(src="face_recognition_sface_2021dec.onnx", size=(112, 112),
                           note="SFace, выровненное лицо 112×112 (RGB, 0..255)"),
    # split — смешанная точность: узлы хвоста (номер последнего узла тела или список узлов хвоста)
    # считаются на CPU в FP32, тело — на DX-M1M в INT8 (см. split_model)
    "iris_64.dxnn": dict(src="iris_landmark.tflite", size=(64, 64), q_pro=True,
                         split=[*range(107, 123), *range(155, 171)],   # этап 2×2 обеих ветвей
                         note="MediaPipe Iris: глаз 64×64 → контур глаза и радужка (RGB, 0..255; деление на 255 в модели)"),
    # маска на лице (AIZOO FaceMaskDetection): models/mask/face_mask_260.onnx из репозитория
    "face_mask_260.dxnn": dict(src="face_mask_260.onnx", size=(260, 260), q_pro=True,
                               note="маска на лице: вырезка 260×260 вокруг лица (RGB, 0..255)"),
    "face_landmarks_256.dxnn": dict(src="face_landmarker.task", size=(256, 256), q_pro=True, split=186,
                                    note="478 точек лица, вырезка 256×256 (RGB, 0..255; деление на 255 в модели)"),
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ------------------------------------------------------------------ ONNX
def _fixed_input(model, name: str, shape) -> None:
    import onnx

    inits = {i.name for i in model.graph.initializer}
    keep = [i for i in model.graph.input if i.name not in inits]   # старый формат: веса числятся входами
    del model.graph.input[:]
    model.graph.input.extend(keep)
    for inp in model.graph.input:
        if inp.name == name:
            dims = inp.type.tensor_type.shape.dim
            for d, v in zip(dims, shape):
                d.Clear()
                d.dim_value = int(v)
    _free_outputs(model)
    onnx.checker.check_model(model)


def _free_outputs(model) -> None:
    """Размеры выходов зависят от размера входа — их выведет shape inference."""
    for out in model.graph.output:
        for k, d in enumerate(out.type.tensor_type.shape.dim):
            d.Clear()
            d.dim_param = f"{out.name}_{k}"
    del model.graph.value_info[:]


def prepare_yunet(src: Path, dst: Path, w: int, h: int) -> str:
    import onnx

    m = onnx.load(str(src))
    _fixed_input(m, "input", [1, 3, h, w])
    m = onnx.shape_inference.infer_shapes(m)
    onnx.save(m, str(dst))
    return "input"


def prepare_sface(src: Path, dst: Path) -> str:
    """Хвост SFace «Dropout → Flatten → Gemm(50176→128) → BatchNorm» компилятор DX-COM 2.5 не
    разбирает (ошибка разбиения MatMul). Математически это свёртка 7×7 по карте 1024×7×7 —
    заменяем на Conv с вложенной BatchNorm и Flatten в конце (результат тот же)."""
    import onnx
    from onnx import helper, numpy_helper

    m = onnx.load(str(src))
    _fixed_input(m, "data", [1, 3, 112, 112])
    g = m.graph
    init = {i.name: i for i in g.initializer}
    arr = lambda n: numpy_helper.to_array(init[n]).astype(np.float64)  # noqa: E731
    nodes = {n.name: n for n in g.node}
    drop, flat, gemm, bn = nodes["dropout5"], nodes["flatten_254"], nodes["pre_fc1"], nodes["fc1"]
    w = arr(gemm.input[1])                     # 128 × 50176 (transB=1)
    b = arr(gemm.input[2])
    gamma, beta, mean, var = (arr(x) for x in bn.input[1:5])
    eps = next(a.f for a in bn.attribute if a.name == "epsilon")
    k = gamma / np.sqrt(var + eps)
    w_conv = (w * k[:, None]).reshape(128, 1024, 7, 7).astype(np.float32)
    b_conv = ((b - mean) * k + beta).astype(np.float32)
    out_name = bn.output[0]
    for n in (drop, flat, gemm, bn):
        g.node.remove(n)
    g.initializer.extend([numpy_helper.from_array(w_conv, "fc1_conv_w"), numpy_helper.from_array(b_conv, "fc1_conv_b")])
    g.node.extend([
        helper.make_node("Conv", [drop.input[0], "fc1_conv_w", "fc1_conv_b"], ["fc1_conv"], name="fc1_conv",
                         kernel_shape=[7, 7], pads=[0, 0, 0, 0], strides=[1, 1]),
        helper.make_node("Flatten", ["fc1_conv"], [out_name], name="fc1_flatten", axis=1),
    ])
    used = {x for n in g.node for x in n.input}
    for i in [i for i in g.initializer if i.name not in used]:
        g.initializer.remove(i)
    _free_outputs(m)
    m = onnx.shape_inference.infer_shapes(m)
    onnx.checker.check_model(m)
    onnx.save(m, str(dst))
    return "data"


def prepare_landmarks(src: Path, dst: Path, tf_python: str, tmp: Path, size: int = 256, head: bool = False) -> str:
    """TFLite → ONNX (tf2onnx), затем вход NCHW 0..255: Mul(1/255) → граф без начального Transpose.
    src — face_landmarker.task (модель точек лица) или .tflite (модель радужки)."""
    import onnx
    from onnx import TensorProto, helper, numpy_helper

    if src.suffix == ".task":
        tfl = tmp / "face_landmarks_detector.tflite"
        with zipfile.ZipFile(src) as z:
            tfl.write_bytes(z.read("face_landmarks_detector.tflite"))
    else:
        tfl = src
    raw = tmp / f"{dst.stem}_raw.onnx"
    subprocess.run([tf_python, "-I", "-m", "tf2onnx.convert", "--tflite", str(tfl), "--output", str(raw),
                    "--opset", "17"], check=True)
    m = onnx.load(str(raw))
    g = m.graph
    old = g.input[0].name
    # tf2onnx: вход NHWC → Transpose(0,3,1,2) → свёртки NCHW. Делаем вход сразу NCHW 0..255:
    # image → Mul(1/255) → (дальше граф без начального Transpose)
    first_t = next(n for n in g.node if n.op_type == "Transpose" and n.input[0] == old)
    nchw01 = first_t.output[0]
    g.node.remove(first_t)
    new = "image"
    g.initializer.append(numpy_helper.from_array(np.array(1.0 / 255.0, np.float32), "inv255"))
    g.node.insert(0, helper.make_node("Mul", [new, "inv255"], [nchw01], name="scale_255"))
    del g.input[:]
    g.input.append(helper.make_tensor_value_info(new, TensorProto.FLOAT, [1, 3, size, size]))
    _npu_friendly(m)
    if head:
        head_only(m)
    _free_outputs(m)
    m = onnx.shape_inference.infer_shapes(m)
    onnx.checker.check_model(m)
    onnx.save(m, str(dst))
    return new


def head_only(m) -> None:
    """Модель точек лица → только опорные точки поворота головы (HEAD_POINTS): у последней свёртки
    оставляем их 99 каналов, ненужные выходы (Identity_2) и их ветки удаляем. Результат для этих точек
    тот же, а дообучение с учётом квантования сосредоточено на них."""
    from onnx import numpy_helper

    g = m.graph
    init = {i.name: i for i in g.initializer}
    conv = next(n for n in g.node if n.op_type == "Conv" and n.name == "Identity")
    reshape = next(n for n in g.node if n.op_type == "Reshape" and n.input[0] == conv.output[0])
    ch = [3 * p + c for p in lm_mod.HEAD_POINTS for c in range(3)]
    w = numpy_helper.to_array(init[conv.input[1]])[ch]
    b = numpy_helper.to_array(init[conv.input[2]])[ch]
    g.initializer.extend([numpy_helper.from_array(w, "head_w"), numpy_helper.from_array(b, "head_b"),
                          numpy_helper.from_array(np.array([1, 1, 1, len(ch)], np.int64), "head_shape")])
    conv.input[1], conv.input[2], reshape.input[1] = "head_w", "head_b", "head_shape"
    keep = [o for o in g.output if o.name in ("Identity", "Identity_1")]
    del g.output[:]
    g.output.extend(keep)
    needed = {o.name for o in g.output}
    alive = []
    for n in reversed(list(g.node)):                 # удаляем узлы, не ведущие к выходам
        if any(o in needed for o in n.output):
            alive.append(n)
            needed.update(n.input)
    del g.node[:]
    g.node.extend(reversed(alive))
    for i in [i for i in g.initializer if i.name not in needed]:
        g.initializer.remove(i)


def split_model(src: Path, cut, body_path: Path, tail_path: Path) -> dict:
    """Смешанная точность: узлы [0..cut] — «тело» для DX-M1M (INT8), остальные — «хвост» на CPU (FP32).
    cut — номер узла или множество номеров узлов хвоста (у модели с несколькими ветвями — концы
    каждой ветви).
    Пограничные тензоры (выходы тела, нужные хвосту) становятся выходами тела и входами хвоста.
    Возвращает их имена."""
    import onnx
    from onnx import helper

    m = onnx.shape_inference.infer_shapes(onnx.load(str(src)))
    g = m.graph
    nodes = list(g.node)
    tail_idx = set(range(cut + 1, len(nodes))) if isinstance(cut, int) else set(cut)
    body = [n for i, n in enumerate(nodes) if i not in tail_idx]
    tail = [n for i, n in enumerate(nodes) if i in tail_idx]
    made = {o for n in body for o in n.output}
    made_tail = {o for n in tail for o in n.output}
    bad = [n.name for n in body if made_tail & set(n.input)]
    if bad:
        raise ValueError(f"узлы тела зависят от хвоста: {bad[:3]}")
    used_by_tail = [i for n in tail for i in n.input]
    out_names = [o.name for o in g.output]
    boundary = list(dict.fromkeys([t for t in used_by_tail if t in made] + [o for o in out_names if o in made]))
    vi = {v.name: v for v in list(g.value_info) + list(g.output)}
    init_names = {i.name for i in g.initializer}

    def build(nodes_, inputs, outputs, path):
        used = {i for n in nodes_ for i in n.input}
        gg = helper.make_graph(nodes_, path.stem, inputs, outputs,
                               [i for i in g.initializer if i.name in used])
        mm = helper.make_model(gg, opset_imports=m.opset_import, ir_version=m.ir_version)
        onnx.checker.check_model(mm)
        onnx.save(mm, str(path))

    build(body, list(g.input), [vi[b] for b in boundary], body_path)
    tail_inputs = [b for b in boundary if b in used_by_tail]
    tail_outputs = [o.name for o in g.output if o.name not in made]
    build(tail, [vi[b] for b in tail_inputs], [vi[o] for o in tail_outputs], tail_path)
    assert not (init_names & set(boundary))
    shapes = {b: [d.dim_value for d in vi[b].type.tensor_type.shape.dim] for b in boundary}
    meta = dict(boundary=boundary, tail_inputs=tail_inputs, tail_outputs=tail_outputs, outputs=out_names,
                shapes=shapes, cut=cut if isinstance(cut, int) else sorted(tail_idx))
    return meta


def _npu_friendly(m) -> None:
    """Эквивалентные замены операций, с которыми компилятор DX-COM справляется плохо:
    * Pad по каналам (дополнение нулевыми каналами перед сложением в остаточном блоке) →
      свёртка 1×1 с единичной матрицей весов [I; 0] — в INT8 точна (веса 0 и 1);
    * несимметричные отступы свёртки (TF «SAME» с шагом 2) → явный Pad по высоте/ширине."""
    from onnx import helper, numpy_helper

    g = m.graph
    init = {i.name: i for i in g.initializer}
    shapes = {}
    inferred = __import__("onnx").shape_inference.infer_shapes(m)
    for vi in list(inferred.graph.value_info) + list(inferred.graph.input):
        shapes[vi.name] = [d.dim_value for d in vi.type.tensor_type.shape.dim]
    nodes = list(g.node)
    for k, n in enumerate(nodes):
        if n.op_type == "Pad" and n.input[1] in init:
            pads = numpy_helper.to_array(init[n.input[1]]).tolist()
            if pads[:5] == [0, 0, 0, 0, 0] and pads[6:] == [0, 0] and pads[5] > 0:
                c = shapes[n.input[0]][1]
                w = np.zeros((c + pads[5], c, 1, 1), np.float32)
                w[np.arange(c), np.arange(c), 0, 0] = 1.0
                wn = f"{n.name}_chpad_w"
                g.initializer.append(numpy_helper.from_array(w, wn))
                conv = helper.make_node("Conv", [n.input[0], wn], list(n.output), name=f"{n.name}_chpad",
                                        kernel_shape=[1, 1])
                idx = list(g.node).index(n)
                g.node.remove(n)
                g.node.insert(idx, conv)
        elif n.op_type == "Conv":
            attrs = {a.name: a for a in n.attribute}
            if "pads" in attrs and len(set(attrs["pads"].ints)) > 1:
                t, l, b, r = attrs["pads"].ints[0], attrs["pads"].ints[1], attrs["pads"].ints[2], attrs["pads"].ints[3]
                pn = f"{n.name}_sp_pads"
                g.initializer.append(numpy_helper.from_array(np.array([0, 0, t, l, 0, 0, b, r], np.int64), pn))
                out = f"{n.name}_sp_padded"
                pad = helper.make_node("Pad", [n.input[0], pn], [out], name=f"{n.name}_sp_pad", mode="constant")
                n.input[0] = out
                attrs["pads"].ints[:] = [0, 0, 0, 0]
                idx = list(g.node).index(n)
                g.node.insert(idx, pad)
    used = {x for n in g.node for x in n.input}
    for i in [i for i in g.initializer if i.name not in used]:
        g.initializer.remove(i)


# ------------------------------------------------------------- calibration
def _photos(folder: Path):
    files = sorted(p for p in folder.rglob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".bmp"))
    for p in files:
        img = cv2.imread(str(p))
        if img is not None and min(img.shape[:2]) >= 64:
            yield p, img


def _jitter(img: np.ndarray, rnd: random.Random) -> np.ndarray:
    """Яркость/контраст/шум/отражение — как разные условия съёмки."""
    a = rnd.uniform(0.6, 1.35)
    b = rnd.uniform(-35, 35)
    out = cv2.convertScaleAbs(img, alpha=a, beta=b)
    if rnd.random() < 0.5:
        out = cv2.flip(out, 1)
    if rnd.random() < 0.3:
        noise = np.random.default_rng(rnd.randrange(1 << 30)).normal(0, 6, out.shape)
        out = np.clip(out.astype(np.float32) + noise, 0, 255).astype(np.uint8)
    return out


def _scene(face_img: np.ndarray, rnd: random.Random, w: int = 640, h: int = 480) -> np.ndarray:
    """Кадр камеры над монитором: фото человека в случайном масштабе и месте на фоне комнаты."""
    bg = np.zeros((h, w, 3), np.uint8)
    c0 = np.array([rnd.randrange(30, 220) for _ in range(3)], np.float32)
    c1 = np.array([rnd.randrange(30, 220) for _ in range(3)], np.float32)
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    bg[:] = (c0 * (1 - t) + c1 * t).astype(np.uint8)
    k = rnd.uniform(0.35, 1.0) * min(w / face_img.shape[1], h / face_img.shape[0])
    fw, fh = max(8, int(face_img.shape[1] * k)), max(8, int(face_img.shape[0] * k))
    small = cv2.resize(face_img, (fw, fh), interpolation=cv2.INTER_AREA)
    x, y = rnd.randrange(0, max(1, w - fw + 1)), rnd.randrange(0, max(1, h - fh + 1))
    bg[y:y + fh, x:x + fw] = small[:h - y, :w - x]
    return bg


def _roi(frame: np.ndarray, row: np.ndarray, n: int, rnd: random.Random) -> np.ndarray:
    """Окрестность лица как в FaceDetector.detect_rois (с небольшим сдвигом, как при движении)."""
    h, w = frame.shape[:2]
    x, y, bw, bh = (float(v) for v in row[:4])
    side = max(bw, bh) * ROI_EXPAND * rnd.uniform(0.9, 1.15)
    cx = x + bw / 2 + rnd.uniform(-0.15, 0.15) * bw
    cy = y + bh / 2 + rnd.uniform(-0.15, 0.15) * bh
    x0, y0, s = int(round(cx - side / 2)), int(round(cy - side / 2)), int(round(side))
    crop = frame[max(0, y0):min(h, y0 + s), max(0, x0):min(w, x0 + s)]
    pad = (max(0, -y0), max(0, y0 + s - h), max(0, -x0), max(0, x0 + s - w))
    if any(pad):
        crop = cv2.copyMakeBorder(crop, *pad, cv2.BORDER_CONSTANT, value=0)
    return cv2.resize(crop, (n, n), interpolation=cv2.INTER_AREA if s > n else cv2.INTER_LINEAR)


def _shake(row: np.ndarray, rnd: random.Random) -> np.ndarray:
    """Небольшая ошибка рамки детектора (сдвиг, масштаб, наклон) — вход модели не идеален."""
    r = row.copy()
    cx, cy = r[0] + r[2] / 2, r[1] + r[3] / 2
    k = rnd.uniform(0.92, 1.08)
    dx, dy = rnd.uniform(-0.05, 0.05) * r[2], rnd.uniform(-0.05, 0.05) * r[3]
    ang = math.radians(rnd.uniform(-12, 12))
    c, s = math.cos(ang), math.sin(ang)
    pts = r[4:14].reshape(5, 2) - (cx, cy)
    pts = pts @ np.array([[c, s], [-s, c]]) * k + (cx + dx, cy + dy)
    r[4:14] = pts.reshape(-1)
    r[2], r[3] = r[2] * k, r[3] * k
    r[0], r[1] = cx + dx - r[2] / 2, cy + dy - r[3] / 2
    return r


def build_calibration(photos: Path, out: Path, yunet: Path, per_photo: int, seed: int = 7,
                      mask_photos: Path = None) -> dict:
    """Готовит папки PNG — ровно те массивы, что программа подаёт на вход моделей.
    mask_photos — фото лиц в масках: добавляются в набор модели маски (вместе с лицами без масок).
    PNG читается компилятором через cv2.imread «как есть», поэтому RGB-массивы сохраняются
    без перестановки каналов (на диске они выглядят «синими», это нормально)."""
    rnd = random.Random(seed)
    det = cv2.FaceDetectorYN.create(str(yunet), "", (320, 320), 0.6, 0.3, 50)
    from eyetracker.vision import iris as iris_mod

    mesh_model, _ = lm_mod.read_task(yunet.parent / "face_landmarker.task")
    mesh = lm_mod.make_runner(mesh_model, "opencv")
    from eyetracker.vision import mask as mask_mod

    dirs = {k: out / k for k in ("full", "roi", "sface", "landmarks", "iris", "mask")}
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)
    counts = {k: len(list(d.glob("*.png"))) for k, d in dirs.items()}
    if all(counts.values()):          # набор уже готов (повторный запуск)
        return {k: (dirs[k], counts[k]) for k in dirs}
    counts = dict.fromkeys(dirs, 0)
    for p, img in _photos(photos):
        for j in range(per_photo):
            src = _jitter(img, rnd)
            frame = _scene(src, rnd)
            full, _ = letterbox(frame, 320, 256)
            cv2.imwrite(str(dirs["full"] / f"{p.stem}_{j}.png"), full)
            counts["full"] += 1
            det.setInputSize((src.shape[1], src.shape[0]))
            _, faces = det.detect(src)
            if faces is None:
                continue
            for i, row in enumerate(faces[:3]):
                tag = f"{p.stem}_{j}_{i}"
                cv2.imwrite(str(dirs["roi"] / f"{tag}.png"), _roi(src, row, 128, rnd))
                aligned = align_face(src, _shake(row, rnd) if rnd.random() < 0.5 else row)
                cv2.imwrite(str(dirs["sface"] / f"{tag}.png"), cv2.cvtColor(aligned, cv2.COLOR_BGR2RGB))
                m, _ = lm_mod.crop_transform(_shake(row, rnd))
                crop = cv2.warpAffine(src, m, (256, 256), flags=cv2.INTER_LINEAR,
                                      borderMode=cv2.BORDER_CONSTANT, borderValue=0)
                cv2.imwrite(str(dirs["landmarks"] / f"{tag}.png"), cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
                counts["roi"] += 1
                counts["sface"] += 1
                counts["landmarks"] += 1
                cv2.imwrite(str(dirs["mask"] / f"{tag}.png"), mask_mod.crop(src, _shake(row, rnd)))
                counts["mask"] += 1
                # вырезки глаз 64×64 — по точкам модели лица (CPU) с небольшой ошибкой положения уголков
                m0, _ = lm_mod.crop_transform(row)
                face = cv2.cvtColor(cv2.warpAffine(src, m0, (256, 256), flags=cv2.INTER_LINEAR), cv2.COLOR_BGR2RGB)
                pts, logit = mesh.run(face)
                if logit < 0:
                    continue
                for k, eye in enumerate(iris_mod.EYES):
                    a, b = pts[eye["mesh"][0], :2].copy(), pts[eye["mesh"][1], :2].copy()
                    wid = float(np.linalg.norm(b - a))
                    a += [rnd.uniform(-0.06, 0.06) * wid, rnd.uniform(-0.06, 0.06) * wid]
                    b += [rnd.uniform(-0.06, 0.06) * wid, rnd.uniform(-0.06, 0.06) * wid]
                    em = iris_mod.eye_transform(a, b, eye["flip"])
                    eye_img = cv2.warpAffine(face, em, (64, 64), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                    cv2.imwrite(str(dirs["iris"] / f"{tag}_{k}.png"), eye_img)
                    counts["iris"] += 1
    if mask_photos:
        for p, img in _photos(mask_photos):
            src = _jitter(img, rnd)
            det.setInputSize((src.shape[1], src.shape[0]))
            _, faces = det.detect(src)
            h, w = src.shape[:2]
            # фото — вырезка лица; если детектор лица в маске не нашёл, рамка — почти весь снимок
            row = _shake(faces[0], rnd) if faces is not None else np.array([w * 0.15, h * 0.1, w * 0.7, h * 0.8])
            cv2.imwrite(str(dirs["mask"] / f"m_{p.stem}.png"), mask_mod.crop(src, row))
            counts["mask"] += 1
    return {k: (dirs[k], counts[k]) for k in dirs}


# ----------------------------------------------------------------- compile
# Q-Master (дообучение с учётом квантования): учитель — исходная модель (FP32), разметка не нужна.
# batch_size 1: Q-Master не умеет пакеты для PRelu; накопление градиента даёт эффективный пакет 16.
_QAT_BASE = dict(device="cpu", batch_size=1, gradient_accumulation_steps=16, num_workers=2, use_amp=False,
                 scheduler="cosine")
QAT = {
    "iris_64.dxnn": dict(_QAT_BASE, train_limit=1600, val_limit=140, epochs=12, early_stopping_patience=3),
    "face_landmarks_256.dxnn": dict(_QAT_BASE, train_limit=880, val_limit=80, epochs=25, lr=2e-5, warmup_epochs=1,
                                    early_stopping_patience=5),
}


def compile_model(dxcom: str, onnx_path: Path, input_name: str, h: int, w: int, dataset: Path, out_dir: Path,
                  calib_num: int, q_pro: bool, qmaster: dict = None) -> Path:
    cfg = {
        "inputs": {input_name: [1, 3, h, w]},
        "calibration_method": "ema",
        "calibration_num": calib_num,
        "default_loader": {
            "dataset_path": str(dataset.resolve()),
            "file_extensions": ["png"],
            "preprocessings": [{"transpose": {"axis": [2, 0, 1]}}, {"expandDim": {"axis": 0}}],
        },
    }
    if qmaster:
        cfg["qmaster"] = qmaster
    cfg_path = onnx_path.with_suffix(".json")
    cfg_path.write_text(json.dumps(cfg, indent=2))
    work = out_dir / onnx_path.stem
    work.mkdir(parents=True, exist_ok=True)
    cmd = [dxcom, "-m", str(onnx_path), "-c", str(cfg_path), "-o", str(work), "--use_gpu", "False"]
    if q_pro and not qmaster:
        cmd.append("--use_q_pro")
    print("→", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)
    found = sorted(work.glob("*.dxnn"))
    if not found:
        raise SystemExit(f"DX-COM не создал .dxnn в {work}")
    return found[0]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", type=Path, default=Path.home() / ".local/share/eyetracker/models",
                    help="папка с исходными моделями (python3 -m eyetracker --download-models)")
    ap.add_argument("--photos", type=Path, required=True, help="фотографии лиц для калибровки INT8")
    ap.add_argument("--out", type=Path, default=ROOT / "models" / "dxnn")
    ap.add_argument("--work", type=Path, default=Path("dxnn-work"), help="рабочая папка (ONNX, калибровка, логи)")
    ap.add_argument("--dxcom", default=shutil.which("dxcom") or str(Path(sys.executable).parent / "dxcom"))
    ap.add_argument("--tf-python", default=sys.executable, help="Python с установленным tf2onnx")
    ap.add_argument("--per-photo", type=int, default=3, help="вариантов (искажений) на одно фото")
    ap.add_argument("--mask-photos", type=Path, help="фото лиц в масках (калибровка модели маски)")
    ap.add_argument("--calibration-num", type=int, default=200)
    ap.add_argument("--q-pro", action="store_true", help="автоматическое улучшение квантования (дольше)")
    ap.add_argument("--qat", action="store_true",
                    help="модели точек лица и радужки — с дообучением Q-Master (на CPU ~1,5 ч; рекомендуется "
                         "--per-photo 12)")
    ap.add_argument("--only", nargs="*", help="компилировать только эти модели (имена .dxnn)")
    args = ap.parse_args()

    from dx_com import __version__ as com_version  # noqa: F401 — проверка, что DX-COM установлен

    work = args.work
    work.mkdir(parents=True, exist_ok=True)
    args.out.mkdir(parents=True, exist_ok=True)
    yunet_src = args.models / "face_detection_yunet_2023mar.onnx"
    print("Калибровочный набор…", flush=True)
    calib = build_calibration(args.photos, work / "calibration", yunet_src, args.per_photo,
                              mask_photos=args.mask_photos)
    for k, (d, n) in calib.items():
        print(f"  {k}: {n} изображений ({d})")

    names = args.only or list(SPECS)
    manifest_path = args.out / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {"models": {}}
    manifest.update(compiler=f"dx-com {com_version}", target="DX-M1 (DX-RT ≥ 3.5, .dxnn v9)", precision="INT8")
    for name in names:
        spec = SPECS[name]
        w, h = spec["size"]
        stem = Path(name).stem
        onnx_path = work / f"{stem}.onnx"
        if name.startswith("yunet"):
            inp = prepare_yunet(args.models / spec["src"], onnx_path, w, h)
            data = calib["full" if w == 320 else "roi"][0]
        elif name.startswith("sface"):
            inp = prepare_sface(args.models / spec["src"], onnx_path)
            data = calib["sface"][0]
        elif name.startswith("iris"):
            inp = prepare_landmarks(args.models / spec["src"], onnx_path, args.tf_python, work, size=64)
            data = calib["iris"][0]
        elif name.startswith("face_mask"):
            shutil.copyfile(ROOT / "models" / "mask" / spec["src"], onnx_path)   # уже вход «image» NCHW 0..255
            inp = "image"
            data = calib["mask"][0]
        else:
            # на DX-M1M глаза даёт модель радужки — от модели лица нужны только опорные точки
            inp = prepare_landmarks(args.models / spec["src"], onnx_path, args.tf_python, work, head=True)
            data = calib["landmarks"][0]
        meta = None
        if spec.get("split") is not None:
            body = work / f"{stem}_body.onnx"
            meta = split_model(onnx_path, spec["split"], body, args.out / f"{stem}.tail.onnx")
            onnx_path = body
        built = compile_model(args.dxcom, onnx_path, inp, h, w, data, work / "compiled", args.calibration_num,
                              args.q_pro or spec.get("q_pro", False), QAT.get(name) if args.qat else None)
        dst = args.out / name
        shutil.copyfile(built, dst)
        entry = {"sha256": sha256(dst), "source": spec["src"], "note": spec["note"], "input": f"uint8 NHWC {h}×{w}×3"}
        if meta is not None:
            split_json = args.out / f"{stem}.split.json"
            split_json.write_text(json.dumps(meta, ensure_ascii=False, indent=1))
            tail = args.out / f"{stem}.tail.onnx"
            entry["tail"] = {"file": tail.name, "sha256": sha256(tail), "split": split_json.name,
                             "split_sha256": sha256(split_json)}
        manifest.setdefault("models", {})[name] = entry
        print(f"✓ {dst} ({dst.stat().st_size / 1e6:.1f} МБ)", flush=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print("Готово. Проверка точности — на плате: python3 scripts/dx_check.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
