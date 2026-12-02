# Модели для ускорителя DEEPX DX-M1M (формат .dxnn)

Скомпилированы скриптом `scripts/convert_dxnn.py` компилятором DX-COM 2.5.0 (INT8, `.dxnn` версии 9).
Для запуска нужен DX-RT 3.5 или новее (`libdxrt.so`, служба `dxrtd`) и драйвер DX-M1M —
см. раздел «DEEPX DX-M1M не используется» в `docs/INSTALL.md`. Контрольные суммы — в `manifest.json`.

| Файл | Исходная модель | Лицензия исходной модели |
|------|-----------------|--------------------------|
| `yunet_320x256.dxnn`, `yunet_128x128.dxnn` | YuNet 2023mar (OpenCV Zoo) | MIT |
| `sface_112.dxnn` | SFace 2021dec (OpenCV Zoo) | Apache-2.0 |
| `face_landmarks_256.dxnn` | MediaPipe Face Landmarker | Apache-2.0 |
| `iris_64.dxnn` | MediaPipe Iris | Apache-2.0 |

Все модели принимают `uint8` 0..255 в порядке NHWC — ровно те массивы, что подаются на встроенный NPU;
нормализация встроена в граф. Подготовка графов перед компиляцией:

* YuNet — фиксированный размер входа 320×256 и 128×128;
* SFace — хвост «Flatten → Gemm → BatchNorm» заменён эквивалентной свёрткой 7×7 (DX-COM 2.5 не
  разбирает исходный вариант); результат совпадает с исходной моделью (косинус ≥ 0,99999);
* точки лица (MediaPipe Face Landmarker) — TFLite → ONNX, вход NCHW 0..255, Pad по каналам → свёртка 1×1,
  явные отступы; INT8 + Q-PRO. Точки глаз этой модели в INT8 сбиваются на 2–3 px (10 % ширины глаза),
  поэтому она даёт только поворот головы (ошибка 1–5°) и положение глаз для вырезки;
* радужка (MediaPipe Iris, `iris_64.dxnn`) — вырезка 64×64 на каждый глаз: радужка, уголки и веки
  с разрешением в 2–3 раза выше; INT8.

Калибровка INT8: ~250 входов каждой модели, подготовленных из фотографий лиц разных людей с искажениями
(масштаб, сдвиг, поворот, яркость, шум) — так же, как программа готовит вход (кадр, окрестность лица,
выровненное лицо).

Проверка на плате (точность против CPU и время вызова):

```bash
python3 scripts/dx_check.py
```

Пересобрать (на ПК с Linux x86_64; DX-COM есть только для x86_64):

```bash
python3 -m venv dxcom-venv && dxcom-venv/bin/pip install "dx-com==2.5.0"
python3 -m venv tf-venv && tf-venv/bin/pip install tensorflow-cpu tf2onnx
dxcom-venv/bin/python scripts/convert_dxnn.py --models ~/.local/share/eyetracker/models \
    --photos ПАПКА_С_ФОТО_ЛИЦ --tf-python tf-venv/bin/python --out models/dxnn
```
