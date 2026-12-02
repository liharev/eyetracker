# Модели для ускорителя DEEPX DX-M1M (формат .dxnn)

Скомпилированы скриптом `scripts/convert_dxnn.py` компилятором DX-COM 2.5.0 (INT8, `.dxnn` версии 9).
Для запуска нужен DX-RT 3.5 или новее (`libdxrt.so`, служба `dxrtd`) и драйвер DX-M1M —
см. раздел «DEEPX DX-M1M не используется» в `docs/INSTALL.md`. Контрольные суммы — в `manifest.json`.

| Файл | Исходная модель | Лицензия исходной модели |
|------|-----------------|--------------------------|
| `yunet_320x256.dxnn`, `yunet_128x128.dxnn` | YuNet 2023mar (OpenCV Zoo) | MIT |
| `sface_112.dxnn` | SFace 2021dec (OpenCV Zoo) | Apache-2.0 |
| `face_landmarks_256.dxnn` | MediaPipe Face Landmarker | Apache-2.0 |

Все модели принимают `uint8` 0..255 в порядке NHWC — ровно те массивы, что подаются на встроенный NPU;
нормализация встроена в граф. Подготовка графов перед компиляцией:

* YuNet — фиксированный размер входа 320×256 и 128×128;
* SFace — хвост «Flatten → Gemm → BatchNorm» заменён эквивалентной свёрткой 7×7 (DX-COM 2.5 не
  разбирает исходный вариант); результат совпадает с исходной моделью (косинус ≥ 0,99999);
* точки лица — TFLite → ONNX (tf2onnx), вход NCHW 0..255 с делением на 255 внутри модели.

Калибровка INT8: ~250 входов каждой модели, подготовленных из фотографий лиц разных людей с искажениями
(масштаб, сдвиг, поворот, яркость, шум) — так же, как программа готовит вход (кадр, окрестность лица,
выровненное лицо, вырезка для точек лица).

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
