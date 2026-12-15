"""Окно программы (по руководству KDE): строится, у каждой страницы есть справка, у параметров — подсказки."""
import os
import time
from pathlib import Path

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from eyetracker import i18n, monitors as mon  # noqa: E402
from eyetracker.config import Config  # noqa: E402
from eyetracker.engine import EngineStatus  # noqa: E402
from eyetracker.help_content import SECTIONS  # noqa: E402


class _Engine:
    def __init__(self):
        self.status = EngineStatus(state="running", faces=1, authorized=("A",), on_screen=True, fps=5)
        self.preview_enabled = False
        self.detector = None
        self.active_backend = "rk"
        self._sets = {}
        self.npu_error = self.dx_error = ""
        self.cfg = Config()

    def get_preview(self):
        return np.zeros((48, 64, 3), np.uint8)

    def latest_gaze(self):
        return None


class _App:
    def __init__(self):
        self.cfg = Config()
        self.engine = _Engine()
        self.db = type("Db", (), {"persons": lambda s: [], "photo_path": lambda s, p: Path("/x"),
                                  "get": lambda s, p: None})()
        self.store = type("Store", (), {"query": lambda s, limit=0, category=None: []})()
        self.scheduler = type("Sched", (), {"next_run": None})()
        self.mailer = type("Mailer", (), {"last_error": "", "_queue": type("Q", (), {"qsize": staticmethod(lambda: 0)})})()
        self.sound = type("Sound", (), {"stop": lambda s: None, "looping": False})()
        self.monitors = mon.resolve(self.cfg, [mon.ScreenInfo("k", "HDMI-1", "Monitor", 1920, 1080, 0, 0, True)])
        self.paused = []

    def refresh_gaze_outputs(self):
        pass

    def publish_system(self, *a, **k):
        pass

    def pause(self, minutes):
        self.paused.append(minutes)


@pytest.fixture
def qapp():
    from eyetracker.qt import QtWidgets
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication(["test"])


@pytest.mark.parametrize("lang", ["ru", "en"])
def test_settings_window(qapp, lang):
    from eyetracker.ui import kde
    from eyetracker.ui.help import apply_tooltips
    from eyetracker.ui.settings import PAGE_TITLES, SettingsDialog
    i18n.set_language(lang)
    try:
        app = _App()
        dlg = SettingsDialog(app, page="general")
        assert dlg.current_page() == "general"
        # каждая страница — раздел справки с тем же названием
        assert set(PAGE_TITLES.values()) == {s[0] for s in SECTIONS}
        assert apply_tooltips(dlg) == []
        for key in PAGE_TITLES:
            dlg.show_page(key)
            qapp.processEvents()
            assert dlg.windowTitle() == i18n.tr(PAGE_TITLES[key])
        # пустой список лиц — заглушка и предупреждение на странице «Состояние»
        assert dlg.faces_stack.currentIndex() == 1
        dlg.show_page("status")
        dlg._tick()
        assert dlg.state_msg.kind == kde.MessageWidget.WARNING
        # ошибка в настройках — встроенное сообщение на нужной странице, окно не закрывается
        dlg.sched_mode.setCurrentIndex(dlg.sched_mode.findData("daily"))
        dlg.sched_times.setText("")
        assert dlg._apply() is False
        assert dlg.current_page() == "notify" and dlg.pages["notify"].message.kind == kde.MessageWidget.ERROR
        # мигание не раньше красной рамки — ошибку нельзя ввести
        dlg.t1.setValue(20)
        assert dlg.t2.minimum() == 20 and dlg.t2.value() >= 20
        dlg._pause(15)
        assert app.paused == [15]
        # во время паузы не показываются кто перед экраном, взгляд и скорость обработки
        app.engine.status = EngineStatus(state="paused", paused_until=600, faces=0)
        dlg.show_page("status")
        dlg._tick()
        assert dlg.st_people.text() == i18n.tr("не анализируется (пауза)")
        assert dlg.st_gaze.text() in (i18n.tr("не анализируется (пауза)"), i18n.tr("не контролируется"))
        assert dlg.st_engine.text() == i18n.tr("остановлена на время паузы")
        dlg.done(0)
    finally:
        i18n.set_language("ru")


def test_message_widget_and_colors(qapp):
    from eyetracker.ui import kde
    w = kde.MessageWidget()
    w.show_message(kde.MessageWidget.ERROR, "x", [("Fix", "document-edit", lambda: None)])
    assert w.isVisibleTo(None) or not w.isHidden()
    assert w.text() == "x" and w.kind == kde.MessageWidget.ERROR
    assert kde.scheme_color("negative").isValid() and kde.level_color(0) != kde.level_color(2)
    t0 = time.monotonic()
    assert kde.grid_unit() >= 16 and time.monotonic() - t0 < 1


def test_control_modes(qapp):
    """Режим «Параноидальный» подставляет строгие значения; свой режим сохраняется и удаляется."""
    from eyetracker import modes
    from eyetracker.ui import settings as st
    app = _App()
    dlg = st.SettingsDialog(app, page="status")
    assert dlg._mode_key == "working" and dlg._mode_matches("working")
    dlg.mode_combo.setCurrentIndex(dlg.mode_combo.findData("paranoid"))
    dlg._mode_chosen()
    assert dlg.t1.value() == 2.0 and dlg.abs_timeout.value() == 20.0 and dlg.closed_away.isChecked()
    c = dlg._collect()
    assert c.general.control_mode == "paranoid" and modes.matches(c, "paranoid")
    # ручная правка — пометка «изменено»
    dlg.t1.setValue(3.0)
    assert not dlg._mode_matches("paranoid") and "вручную" in dlg.mode_hint.text()
    # свой режим
    st.QtWidgets.QInputDialog.getText = staticmethod(lambda *a, **k: ("Ночная смена", True))
    dlg._mode_save()
    c = dlg._collect()
    assert c.general.control_mode == "user:Ночная смена" and c.modes["Ночная смена"]["gaze.t1_s"] == 3.0
    st.kde.confirm = lambda *a, **k: True
    dlg._mode_delete()
    c = dlg._collect()
    assert c.general.control_mode == "working" and not c.modes
    dlg.done(0)


def test_tray_text_hides_stale_data_while_paused():
    from eyetracker.app import TrayApp
    fake = type("A", (), {"cfg": Config(), "engine": None})()
    st = EngineStatus(state="paused", paused_until=90, faces=2, authorized=("A",), on_screen=True)
    text = TrayApp.status_text(fake, st)
    assert text.startswith(i18n.tr("Пауза ({n} мин)", n=2)) and "A" not in text.replace("Пауза", "")
    assert i18n.tr("взгляд: {state}", state=i18n.tr("на экране")) not in text


def test_server_config_page(qapp):
    from eyetracker.ui import kde
    from eyetracker.ui.settings import SettingsDialog
    app = _App()
    app.applied = []
    app.apply_config = lambda c, source="admin": app.applied.append(c)
    app.start_remote_sync = lambda manual=False, register_only=False: app.applied.append("sync") or True
    dlg = SettingsDialog(app, page="server")
    assert not dlg.config_url.isEnabled() and not dlg.config_btn.isEnabled() and dlg.config_warn.isHidden()
    dlg.config_on.setChecked(True)
    assert dlg.config_url.isEnabled() and dlg.server_analyzer.isEnabled() and not dlg.server_camera.isEnabled()
    # нет ни адреса событий, ни адреса настроек — сохранить нельзя
    assert dlg._apply() is False and dlg.pages["server"].message.kind == kde.MessageWidget.ERROR
    dlg.server_url.setText("http://192.168.52.172:9996/bsai/core/analyzer/event")
    assert dlg.config_url.placeholderText() == "http://192.168.52.172:9996"
    assert not dlg.config_warn.isHidden()      # http — без шифрования: красное предупреждение
    dlg.config_url.setText("https://cfg.example:8443")
    assert dlg.config_warn.isHidden()
    dlg.config_url.setText("")
    dlg._fetch_config()          # сначала сохраняет окно, затем запрос
    c = app.applied[0]
    assert c.server.config_enabled and c.server.config_url == "" and app.applied[1] == "sync"
    app.cfg = c
    app.cfg.gaze.t1_s = 7.0
    app.remote_state = "15.12 10:00 — ok"
    dlg.remote_finished(True, "ok", reload=True)
    assert dlg.t1.value() == 7.0 and dlg.config_state.text() == "15.12 10:00 — ok"
    dlg.done(0)
