#!/usr/bin/env python3
"""Подготовка модели «маска на лице» (AIZOO FaceMaskDetection, MIT) для программы.

Исходник — замороженный граф TensorFlow models/face_mask_detection.pb из
https://github.com/AIZOOTech/FaceMaskDetection. Шаги:
1) TF → ONNX (tf2onnx, вход сразу NCHW): нужен Python с tensorflow и tf2onnx (--tf-python);
2) вход «image» 1×3×260×260 в диапазоне 0..255 (RGB), деление на 255 — внутри графа, как у остальных моделей;
3) выходы — только оценки классов пяти карт признаков «cls0»…«cls4» (свёртки, 4 якоря × [маска, без маски]
   = 8 каналов, до сигмоиды); рамки не нужны: модель запускается на вырезке вокруг уже найденного лица.
   Перестановки, склейку и сигмоиду NPU выполнял бы плохо (модель .rknn раздувалась до 73 МБ),
   а максимум по 12 тыс. чисел на CPU — пустяк (eyetracker/vision/mask.py).

Результат — models/mask/face_mask_260.onnx (CPU через OpenCV DNN); из него же собираются
.rknn (scripts/convert_rknn.py) и .dxnn (scripts/convert_dxnn.py).

    python3 scripts/prepare_mask_model.py --pb face_mask_detection.pb --tf-python tf-venv/bin/python
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def convert(pb: Path, out: Path, tf_python: str) -> None:
    import numpy as np
    import onnx
    from onnx import helper, numpy_helper

    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "raw.onnx"
        subprocess.run([tf_python, "-m", "tf2onnx.convert", "--graphdef", str(pb),
                        "--inputs", "data_1:0[1,260,260,3]", "--inputs-as-nchw", "data_1:0",
                        "--outputs", "loc_branch_concat_1/concat:0,cls_branch_concat_1/concat:0",
                        "--opset", "13", "--output", str(raw)], check=True)
        m = onnx.load(str(raw))
    g = m.graph
    old_in = g.input[0].name
    g.input[0].name = "image"
    g.initializer.append(numpy_helper.from_array(np.array(1.0 / 255.0, np.float32), "inv255"))
    for n in g.node:
        for i, name in enumerate(n.input):
            if name == old_in:
                n.input[i] = "image01"
    g.node.insert(0, helper.make_node("Mul", ["image", "inv255"], ["image01"], name="scale_255"))
    outs = []
    for i in range(5):
        conv = next(n for n in g.node if n.op_type == "Conv" and n.output[0] == f"cls_{i}_conv_1/BiasAdd:0")
        conv.output[0] = f"cls{i}"
        for n in g.node:
            for j, name in enumerate(n.input):
                if name == f"cls_{i}_conv_1/BiasAdd:0":
                    n.input[j] = f"cls{i}"
        size = (33, 17, 9, 5, 3)[i]
        outs.append(helper.make_tensor_value_info(f"cls{i}", onnx.TensorProto.FLOAT, [1, 8, size, size]))
    del g.output[:]
    g.output.extend(outs)
    # убрать ветку рамок (loc) и хвосты классов: узлы, от которых не зависят выходы
    need, keep = {o.name for o in g.output}, []
    for n in reversed(list(g.node)):
        if set(n.output) & need:
            keep.append(n)
            need |= set(n.input)
    del g.node[:]
    g.node.extend(reversed(keep))
    used = {i for n in g.node for i in n.input}
    inits = [t for t in g.initializer if t.name in used]
    del g.initializer[:]
    g.initializer.extend(inits)
    onnx.checker.check_model(m)
    out.parent.mkdir(parents=True, exist_ok=True)
    onnx.save(m, str(out))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pb", type=Path, required=True)
    ap.add_argument("--tf-python", default=sys.executable)
    ap.add_argument("--out", type=Path, default=ROOT / "models" / "mask" / "face_mask_260.onnx")
    a = ap.parse_args()
    convert(a.pb, a.out, a.tf_python)
    print(f"✓ {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
