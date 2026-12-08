"""Тесты NPU-кода без платы: структуры C-интерфейса и вся цепочка обработки
с эмуляцией librknnrt (модели выполняются через OpenCV с тем же вводом/выводом, что у .rknn)."""
import ctypes
import time
import zipfile
from pathlib import Path

import cv2
import numpy as np
import pytest

from eyetracker import accel, dxrt, models, npu
from eyetracker.vision.yunet_decode import OUTPUT_NAMES, decode, letterbox

DATA = Path(__file__).parent / "data"


def test_struct_layout_matches_rknn_api_h():
    # значения получены компиляцией rknn_api.h (v2.5.0) для LP64 (x86_64 / aarch64)
    assert ctypes.sizeof(npu._TensorAttr) == 376
    assert ctypes.sizeof(npu._Input) == 32
    assert ctypes.sizeof(npu._Output) == 24
    assert ctypes.sizeof(npu._SdkVersion) == 512
    offsets = {
        npu._TensorAttr: {"n_elems": 328, "fmt": 336, "fl": 348, "zp": 352, "scale": 356,
                          "pass_through": 368, "h_stride": 372},
        npu._Input: {"buf": 8, "size": 16, "pass_through": 20, "type": 24, "fmt": 28},
        npu._Output: {"index": 4, "buf": 8, "size": 16},
    }
    for cls, fields in offsets.items():
        for name, off in fields.items():
            assert getattr(cls, name).offset == off, (cls.__name__, name)
    assert (npu.RKNN_TENSOR_UINT8, npu.RKNN_TENSOR_NHWC) == (3, 1)


def test_availability_off_board(monkeypatch):
    monkeypatch.setattr(npu.os, "uname", lambda: type("U", (), {"machine": "x86_64"})())
    ok, why = npu.availability()
    assert not ok and "ARM64" in why


need_models = pytest.mark.skipif(
    not (models.find("yunet") and models.find("sface") and models.find("face_landmarker")
         and (DATA / "lena.jpg").exists() and models.find_rknn("yunet_320x256.rknn")),
    reason="нет моделей или тестовых изображений")


class EmulatedRknn:
    """Подмена npu.RknnModel: вход uint8 NHWC, выход float32 — как у librknnrt."""

    def __init__(self, path, core="auto", low_priority=True):
        name = Path(path).name
        self.name = name
        if name.startswith("yunet"):
            self.net = cv2.dnn.readNetFromONNX(str(models.find("yunet")))
            self.output_names = list(OUTPUT_NAMES)
        elif name.startswith("sface"):
            self.net = cv2.dnn.readNetFromONNX(str(models.find("sface")))
            self.output_names = ["fc1"]
        elif name.startswith("iris"):
            self.net = cv2.dnn.readNetFromTFLite(np.fromfile(str(models.find("iris_landmark")), np.uint8))
            self.output_names = list(self.net.getUnconnectedOutLayersNames())
        else:
            with zipfile.ZipFile(models.find("face_landmarker")) as z:
                self.net = cv2.dnn.readNetFromTFLite(np.frombuffer(z.read("face_landmarks_detector.tflite"),
                                                                   np.uint8))
            self.output_names = list(self.net.getUnconnectedOutLayersNames())

    def run(self, images):
        img = images[0]
        assert img.dtype == np.uint8 and img.ndim == 3
        if self.name.startswith("yunet"):
            if Path(self.name).stem == "yunet_320x256":
                assert img.shape == (256, 320, 3)
            else:
                assert img.shape == (128, 128, 3)
            self.net.setInput(cv2.dnn.blobFromImage(img))           # BGR 0..255
            outs = self.net.forward(OUTPUT_NAMES)
        elif self.name.startswith("iris"):
            assert img.shape == (64, 64, 3)
            self.net.setInput(np.ascontiguousarray((img.astype(np.float32) / 255).transpose(2, 0, 1)[None]))
            outs = self.net.forward(self.output_names)
        elif self.name.startswith("sface"):
            assert img.shape == (112, 112, 3)
            self.net.setInput(cv2.dnn.blobFromImage(img))           # RGB уже подан
            outs = [self.net.forward()]
        else:
            assert img.shape == (256, 256, 3)
            self.net.setInput(np.ascontiguousarray((img.astype(np.float32) / 255).transpose(2, 0, 1)[None]))
            outs = self.net.forward(self.output_names)
        return [np.asarray(o, np.float32).ravel() for o in outs]

    def close(self):
        pass


@pytest.fixture
def emulated(monkeypatch):
    monkeypatch.setattr(npu, "RknnModel", EmulatedRknn)
    monkeypatch.setattr(npu, "availability", lambda: (True, "эмуляция"))


class EmulatedDx(EmulatedRknn):
    """Подмена dxrt.DxModel (вход uint8 NHWC, как у DX-RT)."""

    def __init__(self, path, device_id=0):
        assert Path(path).suffix == ".dxnn"
        super().__init__(path)


@pytest.fixture
def emulated_dx(monkeypatch, tmp_path):
    monkeypatch.setattr(dxrt, "DxModel", EmulatedDx)
    monkeypatch.setattr(dxrt, "availability", lambda: (True, "эмуляция"))
    fake = tmp_path / "dxnn"
    fake.mkdir()
    for n in ("yunet_320x256", "yunet_128x128", "sface_112", "face_landmarks_256", "iris_64"):
        (fake / f"{n}.dxnn").write_bytes(b"x")
    monkeypatch.setattr(models, "find_dxnn", lambda name: fake / name if (fake / name).exists() else None)


def frames():
    from eyetracker.devtools import canvas
    return [canvas(cv2.imread(str(DATA / n))) for n in ("lena.jpg", "face2.jpg")]


@need_models
def test_npu_pipeline_matches_cpu(emulated):
    from eyetracker.vision.detector import FaceDetector, NpuFaceDetector
    from eyetracker.vision.gaze import GazeEstimator
    from eyetracker.vision.recognizer import FaceEmbedder, NpuFaceEmbedder

    cpu_det = FaceDetector(models.find("yunet"), detect_width=320)
    npu_det = NpuFaceDetector(models.find_rknn("yunet_320x256.rknn"), models.find_rknn("yunet_128x128.rknn"))
    cpu_emb, npu_emb = FaceEmbedder(models.find("sface")), NpuFaceEmbedder(models.find_rknn("sface_112.rknn"))
    task = models.find("face_landmarker")
    g_cpu = GazeEstimator(task, True, backend="opencv")
    g_npu = GazeEstimator(task, True, backend="npu", rknn_path=models.find_rknn("face_landmarks_256.rknn"))
    assert "npu" in g_npu.method
    for img in frames():
        a, b = cpu_det.detect(img), npu_det.detect(img)
        assert a.shape == b.shape == (1, 15)
        # letterbox 320×256 против resize 320×240 — те же пиксели лица, расхождение мало
        assert np.abs(a[0, :14] - b[0, :14]).max() < 0.05 * a[0, 2]
        ra, rb = cpu_det.detect_rois(img, a), npu_det.detect_rois(img, a)
        assert np.abs(ra[0, :14] - rb[0, :14]).max() < 0.02 * ra[0, 2]
        assert float(cpu_emb.embed(img, a[0]) @ npu_emb.embed(img, a[0])) > 0.999
        sa, sb = g_cpu.estimate(img, a[0]), g_npu.estimate(img, a[0])
        assert abs(sa.yaw - sb.yaw) < 0.5 and abs(sa.pitch - sb.pitch) < 0.5


@need_models
def test_letterbox_and_decode_scale():
    img = frames()[0]
    lb, k = letterbox(img, 320, 256)
    assert lb.shape == (256, 320, 3) and k == pytest.approx(2.0)
    wide = np.zeros((360, 640, 3), np.uint8)
    lb2, k2 = letterbox(wide, 320, 256)
    assert lb2.shape == (256, 320, 3) and k2 == pytest.approx(2.0)
    empty = {f'{k}_{s}': np.zeros((32 // s) ** 2 * {'cls': 1, 'obj': 1, 'bbox': 4, 'kps': 10}[k])
             for k in ('cls', 'obj', 'bbox', 'kps') for s in (8, 16, 32)}
    assert decode(empty, 32, 32).shape == (0, 15)


@need_models
def test_engine_uses_npu_and_falls_back(emulated, monkeypatch, tmp_path):
    from eyetracker.config import Config
    from eyetracker.devtools import FakeCamera, FakeLocker
    from eyetracker.engine import Engine
    from eyetracker.events import EventDispatcher, EventStore
    from eyetracker.vision.recognizer import FaceDatabase

    def run(accel):
        cfg = Config()
        cfg.processing.accelerator = accel
        cfg.processing.fps = cfg.processing.idle_fps = 20
        cfg.processing.cpu_cores = ""
        cfg.gaze.enabled = True
        db = FaceDatabase(tmp_path / f"faces-{accel}")
        cams = []
        eng = Engine(cfg, db, EventDispatcher(cfg, EventStore(tmp_path / f"e-{accel}.db"), None),
                     locker=FakeLocker(), allow_download=False,
                     camera_factory=lambda c: cams.append(FakeCamera(c)) or cams[-1])
        eng.start()
        try:
            t0 = time.time()
            while not cams and time.time() - t0 < 10:
                time.sleep(0.02)
            img = frames()[0]
            cams[0].frame = img
            emb = eng.submit(lambda e: e.embedder.embed(img, e.detector.detect(img)[0])).result(20)
            db.add_person("Лена", np.vstack([emb, emb]))
            t0 = time.time()
            while time.time() - t0 < 15 and not (eng.status.authorized and eng.status.gaze_method):
                time.sleep(0.05)
            return eng.status.accelerator, eng.status.authorized, eng.status.gaze_method
        finally:
            eng.stop()

    assert run("auto") == ("NPU RK3588", ("Лена",), "радужка/npu")
    assert run("cpu")[0] == "CPU"
    # NPU недоступен → автоматически CPU, программа работает
    monkeypatch.setattr(npu, "availability", lambda: (False, "нет устройства"))
    acc, who, method = run("npu")
    assert acc == "CPU" and who == ("Лена",) and "npu" not in method


@need_models
def test_engine_offloads_to_dx_when_rk_npu_busy(emulated, emulated_dx, monkeypatch, tmp_path):
    """Встроенный NPU загружен другими программами → работа на DX-M1M; освободился → обратно."""
    from eyetracker.config import Config
    from eyetracker.devtools import FakeCamera, FakeLocker
    from eyetracker.engine import Engine
    from eyetracker.events import EventDispatcher, EventStore
    from eyetracker.vision.recognizer import FaceDatabase

    load = {"v": 5.0}
    monkeypatch.setattr(accel, "rknpu_debugfs_load", lambda: (load["v"], [load["v"]] * 3))
    monkeypatch.setattr(Engine, "_offload_settings",
                        lambda self: accel.OffloadSettings(high=60, low=30, up_s=0.5, down_s=0.5))
    monkeypatch.setattr(Engine, "DX_UNLOAD_S", 1.0)
    cfg = Config()
    cfg.processing.fps = cfg.processing.idle_fps = 20
    cfg.processing.cpu_cores = ""
    cfg.gaze.enabled = True
    db = FaceDatabase(tmp_path / "faces")
    store = EventStore(tmp_path / "e.db")
    cams = []
    eng = Engine(cfg, db, EventDispatcher(cfg, store, None), locker=FakeLocker(), allow_download=False,
                 camera_factory=lambda c: cams.append(FakeCamera(c)) or cams[-1])
    eng.start()

    def wait(pred, timeout=15):
        t0 = time.time()
        while time.time() - t0 < timeout and not pred():
            time.sleep(0.05)
        return pred()

    try:
        assert wait(lambda: cams)
        img = frames()[0]
        cams[0].frame = img
        emb = eng.submit(lambda e: e.embedder.embed(img, e.detector.detect(img)[0])).result(20)
        db.add_person("Лена", np.vstack([emb, emb]))
        assert wait(lambda: eng.status.authorized and eng.status.gaze_method == "радужка/npu")
        assert eng.status.accelerator == "NPU RK3588" and eng.status.offload
        # в резерве модели на DX-M1M не загружены — его ядра обесточены
        assert not eng.status.dx_loaded and accel.DX not in eng._sets
        load["v"] = 90.0
        assert wait(lambda: eng.status.accelerator == "DX-M1M")
        # на DX-M1M всё зрение, включая взгляд: точки лица + радужка 64×64
        assert wait(lambda: eng.status.gaze_method == "радужка/dx-m1m")
        assert eng.status.authorized == ("Лена",)            # распознавание продолжается на DX-M1M
        load["v"] = 5.0
        assert wait(lambda: eng.status.accelerator == "NPU RK3588")
        assert eng.status.gaze_method == "радужка/npu"         # модель для NPU уже загружена — не перезапускается
        assert eng.status.dx_loaded
        assert wait(lambda: not eng.status.dx_loaded, timeout=6)  # минута простоя (в тесте 1 с) — выгрузка
    finally:
        eng.stop()
    msgs = [e.message for e in store.query(limit=20) if e.type == "accelerator_switch"]
    assert len(msgs) == 2 and "DX-M1M" in msgs[-1]
    assert dxrt.DxModel is EmulatedDx


@need_models
def test_engine_dx_only_and_fallback(emulated, emulated_dx, monkeypatch, tmp_path):
    from eyetracker.config import Config
    from eyetracker.engine import Engine
    from eyetracker.events import EventDispatcher, EventStore
    from eyetracker.vision.recognizer import FaceDatabase

    def init(acc, offload=True):
        cfg = Config()
        cfg.processing.accelerator = acc
        cfg.processing.dx_offload = offload
        eng = Engine(cfg, FaceDatabase(tmp_path / acc), EventDispatcher(cfg, EventStore(tmp_path / "e.db"), None),
                     allow_download=False)
        assert eng._init_models()
        return eng

    e = init("dxm1m")
    assert e.status.accelerator == "DX-M1M" and not e.status.offload
    assert set(e._sets) == {accel.DX}
    e = init("auto")                       # DX-M1M в резерве: проверен, но модели не загружены
    assert e.status.offload and not e.status.dx_loaded and set(e._sets) == {accel.RK}
    e = init("auto", offload=False)
    assert e.status.accelerator == "NPU RK3588" and set(e._sets) == {accel.RK}
    monkeypatch.setattr(npu, "availability", lambda: (False, "нет устройства"))
    e = init("auto")                       # встроенного NPU нет → DX-M1M основной
    assert e.status.accelerator == "DX-M1M" and not e.status.offload
    monkeypatch.setattr(dxrt, "availability", lambda: (False, "нет платы"))
    e = init("dxm1m")
    assert e.status.accelerator == "CPU" and e.dx_error == "нет платы"


def test_offload_selector_hysteresis():
    sel = accel.OffloadSelector(accel.OffloadSettings(high=60, low=30, up_s=3, down_s=10))
    assert sel.update(0, 90) is None and sel.update(2, 90) is None
    assert sel.update(2.5, 40) is None                     # кратковременный пик — не переключаемся
    assert sel.update(3, 70) is None and sel.update(6.1, 70) == accel.DX
    assert sel.update(7, 45) is None                       # между порогами — остаёмся на DX-M1M
    assert sel.update(8, 20) is None and sel.update(12, None) is None   # нет данных — отсчёт сначала
    assert sel.update(13, 20) is None and sel.update(23.5, 20) == accel.RK
    assert sel.current == accel.RK


def test_latency_load_estimate():
    lat = accel.LatencyLoad()
    for i in range(20):
        lat.record("m", 0.004, now=i * 0.2)
    assert lat.load(now=4.0) == pytest.approx(0.0, abs=1)
    for i in range(20):                                    # NPU занят чужими задачами — вызовы ждут в очереди
        lat.record("m", 0.012, now=4 + i * 0.2)
    assert lat.load(now=8.0) == pytest.approx(66.7, abs=3)  # ρ = 1 − 4/12
    assert lat.load(now=30.0) is None                      # данные устарели
    assert accel.LatencyLoad().load() is None


def test_dxrt_struct_layout_matches_c_api():
    # dxrt_c_api.h (DX-RT 3.5): static_assert(sizeof(dxrt_options_t) == 44); LP64
    assert ctypes.sizeof(dxrt._Options) == 44
    assert ctypes.sizeof(dxrt._TensorInfo) == 344
    assert dxrt._TensorInfo.shape.offset == 272 and dxrt._TensorInfo.size_in_bytes.offset == 336
    assert ctypes.sizeof(dxrt._Slice) == 384 and dxrt._Slice.info.offset == 24


def test_dxrt_unpad_aligned_nhwc():
    info = dxrt._TensorInfo()
    info.ndim = 3
    info.shape[0], info.shape[1], info.shape[2] = 1, 4, 10
    padded = np.zeros((4, 64), np.float32)
    padded[:, :10] = np.arange(40, dtype=np.float32).reshape(4, 10)
    out = dxrt._unpad(padded.ravel(), info, padded.nbytes)
    assert out.shape == (1, 4, 10) and out[0, 3, 9] == 39
    exact = np.arange(40, dtype=np.float32)
    assert dxrt._unpad(exact, info, exact.nbytes).shape == (1, 4, 10)


def test_dx_status_without_board(monkeypatch):
    monkeypatch.setattr(dxrt, "device_present", lambda: False)
    assert dxrt.read_status() is None
    ok, why = dxrt.availability()
    assert not ok and "/dev/dxrt0" in why


def test_dxrt_callback_copies_outputs():
    """Обратный вызов DX-RT: копия выхода из памяти среды выполнения с формой и типом из tensor_info."""
    a = np.arange(10, dtype=np.float32)
    s = dxrt._Slice()
    s.data, s.size_in_bytes = a.ctypes.data, a.nbytes
    s.info.type, s.info.ndim, s.info.name = 1, 2, b"out"
    s.info.shape[0], s.info.shape[1] = 1, 10
    m = dxrt.DxModel.__new__(dxrt.DxModel)
    m.output_names = []
    m._on_done((dxrt._Slice * 1)(s), 1, None, None)
    a[:] = -1                                   # данные среды выполнения после вызова уже недействительны
    assert m._result[0].shape == (1, 10) and m._result[0][0, 9] == 9 and m.output_names == ["out"]


@need_models
def test_calibration_measures_gaze_on_both_accelerators(emulated, emulated_dx, monkeypatch, tmp_path):
    """Во время калибровки взгляд оценивается и на DX-M1M (в резерве), чтобы у него была своя зона."""
    from eyetracker.config import Config
    from eyetracker.devtools import FakeCamera, FakeLocker
    from eyetracker.engine import Engine
    from eyetracker.events import EventDispatcher, EventStore
    from eyetracker.vision.recognizer import FaceDatabase

    monkeypatch.setattr(accel, "rknpu_debugfs_load", lambda: (5.0, [5, 5, 5]))
    cfg = Config()
    cfg.processing.fps = cfg.processing.idle_fps = 20
    cfg.processing.cpu_cores = ""
    cams = []
    eng = Engine(cfg, FaceDatabase(tmp_path / "f"), EventDispatcher(cfg, EventStore(tmp_path / "e.db"), None),
                 locker=FakeLocker(), allow_download=False,
                 camera_factory=lambda c: cams.append(FakeCamera(c)) or cams[-1])
    eng.start()
    try:
        t0 = time.time()
        while not cams and time.time() - t0 < 10:
            time.sleep(0.02)
        cams[0].frame = frames()[0]
        eng.calibration_mode = True
        t0 = time.time()
        while time.time() - t0 < 15 and accel.DX not in eng.latest_gaze_alt():
            time.sleep(0.05)
        alt = eng.latest_gaze_alt()
        main = eng.latest_gaze()
        assert eng.active_backend == accel.RK and accel.DX in alt and main is not None
        assert eng.status.dx_loaded                        # на время калибровки модели загружены на DX-M1M
        assert abs(alt[accel.DX][1].yaw - main[1].yaw) < 1.0   # эмуляция DX — те же модели в FP32
    finally:
        eng.calibration_mode = False
        eng.stop()


def test_calibration_window_collects_zone_per_accelerator(monkeypatch):
    from eyetracker.qt import QtWidgets
    from eyetracker.ui import calibration as cal
    from eyetracker.vision.gaze import GazeSample

    qapp = QtWidgets.QApplication.instance() or QtWidgets.QApplication(["t", "-platform", "offscreen"])  # noqa: F841
    monkeypatch.setattr(cal.QtCore.QTimer, "singleShot", staticmethod(lambda *a: None))

    class Eng:
        active_backend = "rk"
        calibration_mode = False
        t = 0.0
        yaw = pitch = 0.0

        def latest_gaze(self):
            return (self.t, GazeSample(self.yaw, self.pitch, 0, 0))

        def latest_gaze_alt(self):
            return {"dx": (self.t, GazeSample(self.yaw + 3, self.pitch + 2, 0, 0))}

    eng = Eng()
    w = cal.CalibrationWindow(eng, 4.0)
    got = []
    w.calibrated.connect(got.append)
    w._next_point()                                      # первая точка
    for x, y in cal.POINTS:
        w._begin_collect()
        for _ in range(cal.MIN_SAMPLES + 2):
            eng.t += 1
            eng.yaw, eng.pitch = (x - 0.5) * 40, (0.5 - y) * 30
            w._poll()
        w._end_collect()                                 # медианы точки → следующая точка / готово
    zone = got[0]
    assert zone.backend == "rk" and set(zone.alt) == {"dx"}
    assert abs(zone.alt["dx"].yaw_min - zone.yaw_min - 3) < 1e-6 and abs(zone.alt["dx"].pitch_max - zone.pitch_max - 2) < 1e-6


class EmulatedHeadDx(EmulatedDx):
    """DX-M1M с моделью точек лица «только опорные точки» (99 чисел) — как face_landmarks_256.dxnn."""

    def run(self, images):
        outs = super().run(images)
        if Path(self.name).stem != "face_landmarks_256":
            return outs
        from eyetracker.vision.landmarks import HEAD_POINTS
        lm = next(o for o in outs if o.size == 1434).reshape(-1, 3)
        score = next(o for o in outs if o.size == 1)
        return [lm[list(HEAD_POINTS)].ravel().astype(np.float32), score]


@need_models
def test_head_only_face_model_with_iris(monkeypatch, emulated_dx):
    from eyetracker.vision.detector import FaceDetector
    from eyetracker.vision.gaze import GazeEstimator

    if not models.find("iris_landmark"):
        pytest.skip("нет модели радужки")
    monkeypatch.setattr(dxrt, "DxModel", EmulatedHeadDx)
    task, iris = models.find("face_landmarker"), models.find("iris_landmark")
    ref = GazeEstimator(task, True, backend="opencv", iris_model=iris)
    g = GazeEstimator(task, True, backend="npu", rknn_path=models.find_dxnn("face_landmarks_256.dxnn"),
                      iris_model=iris, iris_npu=models.find_dxnn("iris_64.dxnn"))
    assert g._landmarks._runner.head_only and g.method == "радужка/dx-m1m"
    det = FaceDetector(models.find("yunet"), detect_width=320)
    for img in frames():
        row = det.detect(img)[0]
        a, b = ref.estimate(img, row), g.estimate(img, row)
        assert abs(a.yaw - b.yaw) < 0.3 and abs(a.pitch - b.pitch) < 0.3 and a.eyes_closed == b.eyes_closed
    # без модели радужки глаз взять неоткуда — полная модель точек лица на CPU
    g2 = GazeEstimator(task, True, backend="npu", rknn_path=models.find_dxnn("face_landmarks_256.dxnn"))
    assert "dx-m1m" not in g2.method


def test_split_model_mixed_precision(monkeypatch, tmp_path):
    """Смешанная точность: тело на DX-M1M (здесь — эмуляция через OpenCV), хвост на CPU (OpenCV DNN);
    результат совпадает с целой моделью, в том числе если DX-RT отдаёт тензор в формате NHWC."""
    onnx = pytest.importorskip("onnx")
    import json
    import sys
    from onnx import TensorProto, helper, numpy_helper
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import convert_dxnn

    rng = np.random.default_rng(0)
    w1 = rng.normal(0, 0.1, (6, 3, 3, 3)).astype(np.float32)
    w2 = rng.normal(0, 0.1, (5, 6, 3, 3)).astype(np.float32)
    g = helper.make_graph(
        [helper.make_node("Conv", ["image", "w1"], ["c1"], pads=[1, 1, 1, 1]),
         helper.make_node("Relu", ["c1"], ["r1"]),
         helper.make_node("Conv", ["r1", "w2"], ["c2"], strides=[2, 2], pads=[1, 1, 1, 1]),
         helper.make_node("Reshape", ["c2", "shape"], ["out"])],
        "m", [helper.make_tensor_value_info("image", TensorProto.FLOAT, [1, 3, 8, 8])],
        [helper.make_tensor_value_info("out", TensorProto.FLOAT, [1, 80])],
        [numpy_helper.from_array(w1, "w1"), numpy_helper.from_array(w2, "w2"),
         numpy_helper.from_array(np.array([1, 80], np.int64), "shape")])
    full = tmp_path / "m.onnx"
    onnx.save(helper.make_model(g, opset_imports=[helper.make_opsetid("", 13)]), str(full))
    body, tail = tmp_path / "m_body.onnx", tmp_path / "m.tail.onnx"
    meta = convert_dxnn.split_model(full, 1, body, tail)
    assert meta["boundary"] == ["r1"] and meta["shapes"]["r1"] == [1, 6, 8, 8]
    (tmp_path / "m.split.json").write_text(json.dumps(meta))
    (tmp_path / "m.dxnn").write_bytes(b"x")

    class Body:                      # «DX-M1M»: тело модели, вход uint8 HWC
        nhwc = False

        def __init__(self, path, device_id=0):
            self.net = cv2.dnn.readNetFromONNX(str(body))
            self.output_names = ["r1"]
            self.input_size = 8 * 8 * 3

        def run(self, images):
            self.net.setInput(images[0].astype(np.float32).transpose(2, 0, 1)[None])
            out = self.net.forward()
            return [out.transpose(0, 2, 3, 1) if Body.nhwc else out]

        def close(self):
            pass

    monkeypatch.setattr(dxrt, "DxModel", Body)
    model = accel.open_model(tmp_path / "m.dxnn")
    assert isinstance(model, accel.SplitModel)
    img = rng.integers(0, 255, (8, 8, 3)).astype(np.uint8)
    ref_net = cv2.dnn.readNetFromONNX(str(full))
    ref_net.setInput(img.astype(np.float32).transpose(2, 0, 1)[None])
    ref = ref_net.forward()
    for nhwc in (False, True):
        Body.nhwc = nhwc
        got = model.run([img])
        assert model.output_names == ["out"] and np.abs(got[0].reshape(-1) - ref.reshape(-1)).max() < 1e-4


def test_split_body_without_tail_is_refused(tmp_path):
    """Тело смешанной модели без хвоста выдаёт промежуточные признаки — загружать его нельзя."""
    import pytest

    from eyetracker.accel import open_model

    body = tmp_path / "m.dxnn"
    body.write_bytes(b"x")
    (tmp_path / "m.split.json").write_text("{}")
    with pytest.raises(FileNotFoundError):
        open_model(body)
