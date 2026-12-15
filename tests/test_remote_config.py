"""Получение настроек с сервера (BSAI): регистрация, запрос, проверка «всё или ничего», применение."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from eyetracker import remote_config as rc
from eyetracker.config import Config


def _cfg(url="http://127.0.0.1:9/bsai/core/analyzer/event"):
    c = Config()
    c.server.url = url
    c.server.analyzer_id = "ceovibecoder"
    return c


class _Bsai:
    """Минимальный сервер BSAI: connect, data (ответ задаётся в тесте), event."""

    def __init__(self):
        self.requests = []
        self.response = (200, {"configVersion": 3, "gaze": {"t1_s": 7}})
        owner = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _reply(self, code, body=None):
                raw = b"" if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
                self.send_response(code)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                if self.headers.get("Content-Type") != "application/json":
                    # как сервер BSAI: с «; charset=utf-8» тело не разбирается
                    owner.requests.append(("POST", self.path, dict(self.headers), None))
                    self._reply(400, {"status": 400, "error": "Bad Request — Failed to parse analyzer event (event)",
                                      "errorCode": 118})
                    return
                owner.requests.append(("POST", self.path, dict(self.headers), json.loads(body or b"{}")))
                self._reply(200, {"ok": True})

            def do_GET(self):
                owner.requests.append(("GET", self.path, dict(self.headers), None))
                self._reply(*owner.response)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()


@pytest.fixture
def bsai():
    s = _Bsai()
    yield s
    s.close()


def test_sync_registers_and_fetches(bsai):
    c = _cfg()
    c.server.config_enabled = True
    c.server.config_url = bsai.base
    res = rc.sync(c, fetch_config=True)
    assert res.ok and res.registered == [bsai.base] and res.data == {"configVersion": 3, "gaze": {"t1_s": 7}}
    method, path, headers, body = bsai.requests[0]
    assert (method, path, body) == ("POST", "/bsai/core/analyzer/connect", {"Analyzer-Id": "ceovibecoder"})
    assert headers["Analyzer-Id"] == "ceovibecoder" and headers["Analyzer-IP"] == "127.0.0.1"
    method, path, headers, _ = bsai.requests[1]
    assert (method, path) == ("GET", "/bsai/core/analyzer/data?configVersion=0")
    assert headers["Analyzer-Id"] == "ceovibecoder"
    applied = rc.apply_remote(c, res.data)
    assert applied.version == 3 and applied.cfg.server.config_version == 3 and applied.cfg.gaze.t1_s == 7
    # следующий запрос — с версией применённых настроек; та же версия — «изменений нет»
    res = rc.sync(applied.cfg, fetch_config=True)
    assert bsai.requests[-1][1].endswith("configVersion=3") and res.unchanged and res.data is None


@pytest.mark.parametrize("response", [(204, None), (304, None), (200, b""), (200, b"  ")])
def test_no_changes_responses(bsai, response):
    bsai.response = response
    c = _cfg(bsai.base + "/bsai/core/analyzer/event")
    c.server.config_enabled = True
    res = rc.sync(c, fetch_config=True)
    assert res.ok and res.unchanged and res.data is None and not res.rejected


def test_wrapped_and_bad_responses(bsai):
    c = _cfg(bsai.base + "/bsai/core/analyzer/event")
    c.server.config_enabled = True
    bsai.response = (200, {"data": {"configVersion": 5, "presence": {"absence_timeout_s": 30}}})
    assert rc.sync(c, True).data == {"configVersion": 5, "presence": {"absence_timeout_s": 30}}
    bsai.response = (200, b"<html>")
    assert "JSON" in rc.sync(c, True).rejected


def test_registration_when_only_events_enabled(bsai):
    c = _cfg(bsai.base + "/bsai/core/analyzer/event")
    c.server.enabled = True
    res = rc.sync(c, fetch_config=False)
    assert res.ok and res.registered == [bsai.base]
    assert [r[:2] for r in bsai.requests] == [("POST", "/bsai/core/analyzer/connect")]


def test_unreachable_server_needs_retry():
    c = _cfg("http://127.0.0.1:9/bsai/core/analyzer/event")
    c.server.config_enabled = True
    c.server.timeout_s = 1.0
    res = rc.sync(c, fetch_config=True)
    assert not res.ok and res.error


def test_config_base():
    c = _cfg("http://192.168.52.172:9996/bsai/core/analyzer/event")
    assert rc.config_base(c.server) == "http://192.168.52.172:9996"
    c.server.config_url = "https://cfg.local:8443/bsai/core/analyzer/data"
    assert rc.config_base(c.server) == "https://cfg.local:8443" and not rc.insecure(c.server)
    c.server.config_url = "http://cfg.local/prefix/"
    assert rc.config_base(c.server) == "http://cfg.local/prefix" and rc.insecure(c.server)
    c.server.url, c.server.config_url = "", ""
    assert rc.config_base(c.server) == ""


EXAMPLE = {
    "configVersion": 7, "analyzerId": "ceovibecoder", "cameraIds": ["camera1"],
    "bsaiHost": "192.168.52.10", "bsaiPort": 9000, "bsaiHttpEvent": "/bsai/core/analyzer/event",
    "bsaiHttpConnect": "/x/connect", "bsaiAnalyzerData": "/x/data", "serverEnabled": True,
    "app": {"language": "en", "control_mode": "paranoid", "tray_icon": "always"},
    "sources": [{"source": "/dev/video11", "params": {"cam_width": 1280, "cam_height": 720, "fps": 10,
                                                      "flip": True, "color_map": 0}}],
    "processing": {"fps": 4, "accelerator": "dxm1m"},
    "presence": {"lock_on_absence": False},
    "gaze": {"enabled": True, "t1_s": 3, "zone_yaw_min": -90},
    "alerts": {"border_color": "#00ff00", "volume": 50},
    "notify": {"save_snapshots": False, "routes": {"gaze": {"email": True}, "nope": {"log": True}}},
    "email": {"smtp_host": "smtp.example.ru", "password": "secret"},
    "schedule": {"mode": "daily", "daily_times": "09:00,18:00"},
    "modes": {"Ночь": {"gaze.t1_s": 1, "presence.absence_timeout_s": 15}},
    "hls": {"enabled": True},
}


def test_apply_full_example():
    c = _cfg("http://192.168.52.172:9996/bsai/core/analyzer/event")
    c.auth.username = "admin"
    c.server.config_enabled, c.server.config_url = True, "http://cfg:1"
    a = rc.apply_remote(c, EXAMPLE)
    n = a.cfg
    assert a.version == 7 and n.server.config_version == 7
    assert n.server.url == "http://192.168.52.10:9000/bsai/core/analyzer/event" and n.server.enabled
    assert n.server.camera_id == "camera1" and n.server.connect_path == "/x/connect" and n.server.data_path == "/x/data"
    assert n.general.language == "en" and n.general.tray_icon == "always"
    # режим: сначала значения «Параноидального», затем явно переданные параметры
    assert n.general.control_mode == "paranoid" and n.presence.absence_timeout_s == 20 and n.gaze.t1_s == 3
    assert (n.camera.source, n.camera.width, n.camera.height, n.camera.fps, n.camera.mirror) == \
        ("/dev/video11", 1280, 720, 10, True)
    assert n.processing.fps == 4 and n.processing.accelerator == "dxm1m" and not n.presence.lock_on_absence
    assert n.gaze.enabled and n.gaze.border_color == "#00ff00" and n.gaze.volume == 50
    assert n.gaze.zone_yaw_min == c.gaze.zone_yaw_min           # калибровка — только локальная
    assert n.notify.routes["gaze"].email and not n.notify.save_snapshots
    assert n.email.password == "secret" and n.schedule.mode == "daily"
    assert n.modes == {"Ночь": {"gaze.t1_s": 1.0, "presence.absence_timeout_s": 15.0}}
    assert n.auth.username == "admin" and n.server.config_url == "http://cfg:1" and n.server.config_enabled
    assert {"hls", "sources.params.color_map", "gaze.zone_yaw_min", "notify.routes.nope"} <= set(a.ignored)
    assert "gaze.t1_s" in a.changed and "server.config_version" not in a.changed
    assert c.gaze.t1_s == 5.0                                   # исходные настройки не тронуты


@pytest.mark.parametrize("bad", [
    {"gaze": {"t1_s": "5"}},
    {"gaze": {"t1_s": -1}},
    {"presence": {"lock_on_absence": 1}},
    {"app": {"language": "de"}},
    {"app": {"control_mode": "user:нет такого"}},
    {"alerts": {"border_color": "red"}},
    {"bsaiPort": 70000},
    {"cameraIds": []},
    {"analyzerId": "чужой"},
    {"configVersion": -1},
    {"sources": [{"params": {"rotate": 45}}]},
    {"schedule": {"mode": "daily", "daily_times": "25:00"}},
    {"lock": {"method": "custom"}},
    {"gaze": []},
])
def test_any_bad_value_rejects_everything(bad):
    c = _cfg()
    data = dict(bad, presence=dict(bad.get("presence", {}), absence_timeout_s=33))
    with pytest.raises(rc.RemoteConfigError):
        rc.apply_remote(c, data)
    assert c.presence.absence_timeout_s == 60.0


def test_cannot_change_local_only_fields():
    c = _cfg()
    c.auth.username = "admin"
    a = rc.apply_remote(c, {"server": {"config_enabled": False}, "auth": {"username": "x"},
                            "app": {"unknown": 1}})
    assert a.cfg.auth.username == "admin" and a.changed == []
    assert {"server", "auth", "app.unknown"} <= set(a.ignored)


def test_app_applies_on_current_settings(monkeypatch):
    """Итог запроса применяется к текущим настройкам — правки администратора за время повторов не теряются."""
    from eyetracker.app import TrayApp

    events, applied = [], []

    class Fake:
        cfg = _cfg()
        remote_state = ""
        _settings = None

        def apply_config(self, cfg, source="admin"):
            applied.append(source)
            self.cfg = cfg

        def save_config(self):
            pass

        def publish_system(self, etype, message, details=None):
            events.append((etype, message, details))

    fake = Fake()
    fake.cfg.presence.absence_timeout_s = 99     # изменено локально уже после начала запроса
    TrayApp._on_remote(fake, rc.SyncResult(True, data={"configVersion": 4, "gaze": {"t1_s": 6}}), False)
    assert applied == ["server"] and fake.cfg.gaze.t1_s == 6 and fake.cfg.presence.absence_timeout_s == 99
    assert events[-1][0] == "config_applied" and events[-1][2]["version"] == 4 and "версия 4" in fake.remote_state
    TrayApp._on_remote(fake, rc.SyncResult(True, data={"gaze": {"t1_s": "x"}}), True)
    assert events[-1][0] == "config_rejected" and fake.cfg.gaze.t1_s == 6
    TrayApp._on_remote(fake, rc.SyncResult(False, error="нет связи"), True)
    assert "нет связи" in fake.remote_state


def test_event_types_registered():
    from eyetracker.server import event_type
    assert event_type("system", "config_applied") == "CONFIG_APPLIED"
    assert event_type("system", "config_rejected") == "CONFIG_REJECTED"


def test_event_header_exact_case(bsai):
    """Заголовок Analyzer-Id уходит именно так (urllib превращал его в «Analyzer-id»)."""
    from eyetracker.server import post
    post(bsai.base + "/bsai/core/analyzer/event", {"analyzerId": "ceovibecoder", "eventType": "X"}, 2.0)
    method, path, headers, body = bsai.requests[-1]
    assert headers.get("Analyzer-Id") == "ceovibecoder" and body["eventType"] == "X"


def test_connect_button(bsai):
    """«Подключиться к серверу» на странице «Сервер событий» — регистрация с текущими значениями окна."""
    import os
    import time
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from eyetracker.qt import QtWidgets
    from eyetracker.ui import kde
    from eyetracker.ui.settings import SettingsDialog
    from test_ui import _App
    qapp = QtWidgets.QApplication.instance() or QtWidgets.QApplication(["test"])
    dlg = SettingsDialog(_App(), page="server")
    dlg._connect_server()                      # адреса нет
    assert dlg.pages["server"].message.kind == kde.MessageWidget.ERROR
    dlg.server_url.setText(bsai.base + "/bsai/core/analyzer/event")
    dlg.server_analyzer.setText("ceovibecoder")
    dlg._connect_server()
    t0 = time.time()
    while dlg.pages["server"].message.kind != kde.MessageWidget.POSITIVE and time.time() - t0 < 5:
        qapp.processEvents()
        time.sleep(0.02)
    assert "Analyzer-IP: 127.0.0.1" in dlg.pages["server"].message.text()
    method, path, headers, body = bsai.requests[-1]
    assert path == "/bsai/core/analyzer/connect" and headers["Analyzer-Id"] == "ceovibecoder"
    dlg.done(0)


def test_bsai_config_wrapper(bsai):
    """Сервер BSAI отдаёт настройки как {"hashesVersion": 0, "configVersion": N, "config": {...}}."""
    c = _cfg(bsai.base + "/bsai/core/analyzer/event")
    c.server.config_enabled = True
    bsai.response = (200, {"hashesVersion": 0, "configVersion": 0, "config": {}})
    res = rc.sync(c, True)
    assert res.ok and res.unchanged and res.data is None
    for empty in ({"hashesVersion": 0, "configVersion": 0}, {"hashesVersion": 0, "configVersion": 0, "config": None}):
        bsai.response = (200, empty)
        res = rc.sync(c, True)
        assert res.ok and res.unchanged and res.data is None, empty
    bsai.response = (200, {"hashesVersion": 0, "configVersion": 9, "config": {"gaze": {"t1_s": 4}}})
    res = rc.sync(c, True)
    assert res.data == {"configVersion": 9, "gaze": {"t1_s": 4}}
    a = rc.apply_remote(c, res.data)
    assert a.version == 9 and a.cfg.gaze.t1_s == 4 and a.ignored == []


def test_error_shows_server_text(bsai):
    """В сообщении об ошибке — пояснение сервера из тела ответа, а не только «HTTP 400»."""
    from eyetracker.server import describe_error, request
    with pytest.raises(OSError) as e:
        request("POST", bsai.base + "/bsai/core/analyzer/event", {"Content-Type": "application/json; charset=utf-8"},
                b"{}")
    text = describe_error(e.value)
    assert text.startswith("HTTP 400") and "Failed to parse analyzer event" in text and "errorCode 118" in text
