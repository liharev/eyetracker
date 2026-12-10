"""Отправка событий на сервер: формат сообщения, доставка, очередь при недоступном сервере, маска."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import numpy as np

from eyetracker import server
from eyetracker.config import Config
from eyetracker.engine import Engine
from eyetracker.events import Event, EventDispatcher
from eyetracker.policy import AUTHORIZED, UNKNOWN, PolicyEvent
from eyetracker.vision.tracker import Track

ROOT = Path(__file__).resolve().parent.parent


class _Handler(BaseHTTPRequestHandler):
    received = []
    status = 200

    def do_POST(self):  # noqa: N802
        body = self.rfile.read(int(self.headers["Content-Length"]))
        _Handler.received.append((self.path, self.headers["Content-Type"], json.loads(body),
                                  self.headers.get("Analyzer-Id")))
        self.send_response(_Handler.status)
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *a):
        pass


def _http():
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_port}/bsai/core/analyzer/event"


def test_message_format():
    cfg = Config().server
    cfg.analyzer_id, cfg.camera_id = "domophone-b22-kpp-2", "camera0"
    ev = Event("lock_stranger", "screen_locked", "x", {"person": "unknown", "mask": True}, ts=1684381346.0)
    msg = server.build_message(cfg, ev)
    assert msg == {"analyzerId": "domophone-b22-kpp-2", "eventType": "SCREEN_LOCKED_STRANGER", "cameraId": "camera0",
                   "timestamp": 1684381346000, "payload": {"person_id": "unknown", "temp": "", "mask": True}}
    # событие без лица: пустые строки; температура — если измерена
    msg = server.build_message(cfg, Event("presence", "person_left", "x", {"temp": 36.64}, ts=1.5))
    assert msg["payload"] == {"person_id": "", "temp": 36.6, "mask": ""} and msg["timestamp"] == 1500
    assert server.event_type("gaze", "gaze_stage_red") == "GAZE_AWAY_BORDER"
    assert server.event_type("system", "something_new") == "SOMETHING_NEW"
    cfg.analyzer_id = ""
    assert server.build_message(cfg, ev)["analyzerId"]          # имя компьютера
    assert server.valid_analyzer_id("domophone-b22-kpp-2") and server.valid_analyzer_id("")
    assert not server.valid_analyzer_id("камера 1") and not server.valid_analyzer_id("a b")


def test_delivery_routing_and_queue(tmp_path):
    srv, url = _http()
    try:
        cfg = Config()
        cfg.server.enabled, cfg.server.url = True, url
        spool = tmp_path / "q.jsonl"
        sender = server.ServerSender(cfg.server, spool)
        store = type("S", (), {"add": lambda *a, **k: None})()
        disp = EventDispatcher(cfg, store)
        disp.server = sender
        assert disp.wants_server("recognition") and not disp.wants_server("system")   # служебные — по желанию
        _Handler.received.clear()
        disp.publish(Event("recognition", "unknown_face", "x", {"person": "unknown", "mask": False}))
        disp.publish(Event("system", "paused", "x"))                                   # не отмечено «на сервер»
        sender.start()
        for _ in range(100):
            if _Handler.received:
                break
            time.sleep(0.05)
        time.sleep(0.2)
        assert [r[2]["eventType"] for r in _Handler.received] == ["UNKNOWN_FACE"]
        assert _Handler.received[0][0] == "/bsai/core/analyzer/event"
        assert _Handler.received[0][1].startswith("application/json")
        # заголовок Analyzer-Id = analyzerId сообщения
        assert _Handler.received[0][3] == _Handler.received[0][2]["analyzerId"]
        assert sender.queued == 0 and sender.sent == 1
        ok, _ = sender.send_test()
        assert ok and _Handler.received[-1][2]["eventType"] == server.TEST_EVENT_TYPE
        sender.stop()
    finally:
        srv.shutdown()
    # сервер недоступен: события копятся на диске и переживают перезапуск
    cfg.server.url = url                      # сервер уже остановлен
    s2 = server.ServerSender(cfg.server, spool)
    s2.submit(Event("presence", "person_left", "x"))
    s2.submit(Event("presence", "person_appeared", "x"))
    assert s2.queued == 2
    assert server.ServerSender(cfg.server, spool).queued == 2
    # отправка выключена — в очередь не попадает
    cfg.server.enabled = False
    s3 = server.ServerSender(cfg.server, tmp_path / "q3.jsonl")
    s3.submit(Event("presence", "person_left", "x"))
    assert s3.queued == 0


def _track(i, status, name=None, pid=None, side=10.0):
    t = Track(i, np.array([10, 10, side, side] + [0] * 11, np.float32), 0, 0)
    t.status, t.name, t.person_id = status, name, pid
    return t


def test_event_face_selection():
    a = _track(1, AUTHORIZED, "Иванов", "p1", 50)
    u = _track(2, UNKNOWN, side=30)
    tracks = [a, u]
    pick = Engine._event_track
    assert pick(PolicyEvent("recognition", "authorized_recognized", "", {"person_id": "p1"}), tracks, a) is a
    assert pick(PolicyEvent("recognition", "unknown_face", "", {"track_id": 2}), tracks, a) is u
    assert pick(PolicyEvent("lock_stranger", "screen_locked", "", {}), tracks, a) is u
    assert pick(PolicyEvent("gaze", "gaze_stage_red", "", {}), tracks, a) is a
    assert pick(PolicyEvent("presence", "person_appeared", "", {}), tracks, None) is a
    assert pick(PolicyEvent("lock_absence", "screen_locked", "", {}), [], None) is None


def test_mask_detector_cpu():
    from eyetracker.vision.mask import MaskDetector, decide
    det = MaskDetector(onnx_path=ROOT / "models" / "mask" / "face_mask_260.onnx")
    img = np.full((480, 640, 3), 128, np.uint8)
    assert det.check(img, [250, 150, 140, 170]) in (True, False)
    # решение не зависит от порядка осей (NCHW на CPU / NHWC на DX-M1M)
    outs = [np.random.randn(1, 8, s, s).astype(np.float32) for s in (33, 17, 9, 5, 3)]
    assert decide(outs) == decide([o.transpose(0, 2, 3, 1) for o in outs])
    assert decide(outs) == decide([o.ravel() for o in outs])        # встроенный NPU: плоские векторы
    outs[0][0, 0, 5, 5] = 20.0                                        # явная маска в одном якоре
    assert decide(outs) and decide([o.ravel() for o in outs])


def test_mask_fallback_chain():
    """Если модель маски на текущем ускорителе не запустилась: в «Автоматически» — второй NPU, затем
    процессор; при ручном выборе ускорителя — сразу процессор."""
    from eyetracker import accel
    eng = Engine.__new__(Engine)
    eng.cfg = Config()
    assert eng.mask_chain(accel.DX) == [accel.DX, accel.RK, accel.CPU]
    assert eng.mask_chain(accel.RK) == [accel.RK, accel.DX, accel.CPU]
    assert eng.mask_chain(accel.CPU) == [accel.CPU]
    eng.cfg.processing.accelerator = "dxm1m"
    assert eng.mask_chain(accel.DX) == [accel.DX, accel.CPU]


def test_mask_detector_falls_back(monkeypatch):
    """Модель для DX-M1M не запускается → берётся модель встроенного NPU, а без NPU — CPU."""
    from eyetracker import accel, models
    from eyetracker.vision import mask as mask_mod
    eng = Engine.__new__(Engine)
    eng.cfg = Config()
    eng.active_backend = accel.DX
    eng._masks = {}
    tried = []

    class Fake:
        def __init__(self, onnx_path=None, npu_path=None, core="auto"):
            tried.append(str(npu_path or onnx_path))
            if npu_path is not None:
                raise RuntimeError("нет устройства")
            self.method = "cpu"

    monkeypatch.setattr(mask_mod, "MaskDetector", Fake)
    monkeypatch.setattr(models, "find_dxnn", lambda n: Path("/x/" + n))
    monkeypatch.setattr(models, "find_rknn", lambda n: Path("/x/" + n))
    det = eng._mask_detector()
    assert det.method == "cpu"
    assert [Path(t).suffix for t in tried] == [".dxnn", ".rknn", ".onnx"]
    assert eng._mask_detector() is det          # загружена один раз


def test_queue_clear_and_example(tmp_path):
    cfg = Config()
    cfg.server.enabled, cfg.server.url, cfg.server.analyzer_id = True, "http://127.0.0.1:9/bsai/core/analyzer/event", "dev-1"
    s = server.ServerSender(cfg.server, tmp_path / "q.jsonl")
    s.submit(Event("presence", "person_left", "x"))
    s.submit(Event("presence", "person_left", "x"))
    assert s.clear() == 2 and s.queued == 0
    assert server.ServerSender(cfg.server, tmp_path / "q.jsonl").queued == 0     # и на диске
    text = server.example_request(cfg.server)
    assert text.startswith("POST /bsai/core/analyzer/event HTTP/1.1") and "Analyzer-Id: dev-1" in text
    body = json.loads(text.split("\n\n", 1)[1])
    assert body["analyzerId"] == "dev-1" and set(body["payload"]) == {"person_id", "temp", "mask"}


def test_no_gaze_alarm_during_calibration():
    """При калибровке мониторов взгляд «мимо экрана» не включает рамку (политика получает «на экране»)."""
    src = (ROOT / "eyetracker" / "engine.py").read_text(encoding="utf-8")
    assert "if self.calibration_mode and gaze_obs is not None:" in src
    from eyetracker.policy import GazeStage, Observation, Policy, FaceInfo, AUTHORIZED
    cfg = Config()
    cfg.gaze.enabled = True
    pol = Policy(cfg, 0.0)
    face = [FaceInfo(1, AUTHORIZED, "p", "A", 0.9, 100)]
    for i in range(40):                       # 20 с «на экране» (как при калибровке) — рамки нет
        res = pol.update(Observation(i * 0.5, face, True, False))
    assert res.gaze_stage == GazeStage.NORMAL
