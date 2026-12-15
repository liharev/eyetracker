"""Фоновое приложение: значок в трее, рамка, звук, связь движка с интерфейсом."""
from __future__ import annotations

import getpass
import logging
import shutil
import subprocess
import threading
import time
from datetime import datetime
from typing import Optional

from . import APP_ID, auth, autostart, i18n, icons, paths, remote_config, theme
from . import monitors as mon
from . import sound as sound_mod
from .config import Config, ConfigStore
from .engine import Engine, EngineStatus
from .events import Event, EventDispatcher, EventStore
from .mailer import DigestScheduler, Mailer
from .server import ServerSender
from .overlay import BorderOverlay
from .i18n import app_name, tr
from .policy import GazeStage, stage_text
from .qt import QT_API, QtCore, QtGui, QtNetwork, QtWidgets, Signal, exec_
from .ui import kde
from .ui.login import LoginDialog, SetCredentialsDialog, run_dialog
from .vision.recognizer import FaceDatabase

log = logging.getLogger(__name__)

SERVER_NAME = f"{APP_ID}-{getpass.getuser()}"


class _Bridge(QtCore.QObject):
    """Передача сигналов из потока движка в GUI-поток."""
    status = Signal(object)
    stage = Signal(int)
    event = Signal(object)
    remote = Signal(object, bool)   # (remote_config.SyncResult, по кнопке ли)


class TrayApp(QtCore.QObject):
    def __init__(self, qapp: QtWidgets.QApplication, store: ConfigStore, cfg: Config,
                 allow_download: bool = True):
        super().__init__()
        self.qapp = qapp
        self.config_store = store
        self.cfg = cfg
        self.guard = auth.LoginGuard()
        self._settings = None
        self._busy_dialog = False

        sound_mod.ensure_builtin_sounds()
        self.db = FaceDatabase(paths.faces_dir())
        self.store = EventStore(paths.events_db(), paths.snapshots_dir())
        self.mailer = Mailer(cfg.email)
        self.dispatcher = EventDispatcher(cfg, self.store, self.mailer)
        self.server = ServerSender(cfg.server, paths.data_dir() / "server_queue.jsonl")
        self.dispatcher.server = self.server
        self.scheduler = DigestScheduler(lambda: self.cfg, self.store, self.mailer,
                                         paths.data_dir() / "state.json")
        self.engine = Engine(cfg, self.db, self.dispatcher, allow_download=allow_download)
        self.monitors = mon.Resolution()     # мониторы и их зоны взгляда (заполняется в start)
        self.sound = sound_mod.SoundPlayer()
        g = cfg.gaze
        self.overlay = BorderOverlay(g.border_width, g.border_color, g.blink_interval_ms, self)

        self.bridge = _Bridge()
        self.bridge.status.connect(self._on_status)
        self.bridge.stage.connect(self._on_stage)
        self.bridge.remote.connect(self._on_remote)
        self.remote_state = ""              # итог последнего обращения к серверу настроек (для окна)
        self._remote_cancel: Optional[threading.Event] = None
        self.engine.on_status = self.bridge.status.emit
        self.engine.on_gaze_stage = self.bridge.stage.emit
        self._stage = GazeStage.NORMAL
        self._last_icon_key = None

        self._icons = {}
        self._black = self._use_black_icons()
        self._build_tray_icons()
        self._blink_on = True
        self._blink = QtCore.QTimer(self)
        self._blink.setInterval(600)
        self._blink.timeout.connect(self._blink_tick)
        self.tray = QtWidgets.QSystemTrayIcon(self._icons["idle"], self)
        self.tray.setToolTip(app_name())
        self._build_menu()
        self.tray.activated.connect(self._on_tray_activated)
        if not QtWidgets.QSystemTrayIcon.isSystemTrayAvailable():
            log.warning("Системный трей недоступен: окно программы открывается из меню приложений "
                        "или командой «python3 -m eyetracker --settings»")
        self._update_tray_visibility()

        self._housekeeping = QtCore.QTimer(self)
        self._housekeeping.timeout.connect(self._daily)
        self._housekeeping.start(6 * 3600 * 1000)

        self._server = QtNetwork.QLocalServer(self)
        QtNetwork.QLocalServer.removeServer(SERVER_NAME)
        self._server.listen(SERVER_NAME)
        self._server.newConnection.connect(self._on_ipc)

    # ------------------------------------------------------------ lifecycle
    def start(self) -> None:
        # пункт меню, значки и автозапуск — в актуальном состоянии (в т.ч. после обновления программы)
        autostart.ensure_desktop_integration(self.cfg.general.autostart, self._black)
        self.qapp.setWindowIcon(icons.app_icon(self._black))
        # смена темы оформления «на лету»: сигнал Qt + редкая проверка настроек рабочего стола
        sig = getattr(self.qapp, "paletteChanged", None)
        if sig is not None:
            sig.connect(lambda *_: QtCore.QTimer.singleShot(500, self._apply_icon_theme))
        self._theme_timer = QtCore.QTimer(self)
        self._theme_timer.timeout.connect(self._apply_icon_theme)
        self._theme_timer.start(5000)
        self.engine.start()
        self.scheduler.start()
        self.server.start()
        self._daily()
        self.start_remote_sync()    # регистрация на сервере и (если разрешено) получение настроек
        self.publish_system("app_started", tr("{app} запущен (Qt: {qt})", app=app_name(), qt=QT_API))
        # мониторы: отслеживание изменений и калибровка зоны взгляда для каждого
        from .ui.screens import ScreenWatcher, current_screens

        self._prompt = None
        self._calibration = None
        self._remind = QtCore.QTimer(self)
        self._remind.setSingleShot(True)
        self._remind.setInterval(15 * 60 * 1000)
        self._remind.timeout.connect(lambda: self.prompt_calibration(reminder=True))
        self.watcher = ScreenWatcher(self)
        self.watcher.changed.connect(self._on_screens_changed)
        res = self.update_monitors(current_screens())
        if self.cfg.gaze.enabled and res.suspended:
            QtCore.QTimer.singleShot(3000, self.prompt_calibration)

    # -------------------------------------------------------------- мониторы
    def update_monitors(self, screens=None) -> "mon.Resolution":
        """Зоны взгляда подключённых мониторов → движку; True в suspended — нужна калибровка."""
        from .ui.screens import current_screens

        screens = current_screens() if screens is None else screens
        if mon.sync_entries(self.cfg, screens):
            self.save_config()
        self.monitors = mon.resolve(self.cfg, screens)
        self.engine.set_monitors(self.monitors.zones, self.monitors.suspended)
        if not self.monitors.suspended:
            self._remind.stop()
        return self.monitors

    def _on_screens_changed(self, screens) -> None:
        res = self.update_monitors(screens)
        names = ", ".join(f"{s.label} ({s.width}×{s.height})" for s in screens) or "—"
        self.publish_system("monitors_changed", tr("Изменилась конфигурация мониторов: {n} — {names}",
                                                   n=len(screens), names=names),
                            {"monitors": [s.key for s in screens], "suspended": res.suspended})
        if self._settings is not None:
            self._settings.reload_monitors()
        if self.cfg.gaze.enabled:
            self.prompt_calibration()

    def prompt_calibration(self, reminder: bool = False) -> None:
        """Предложить калибровку каждого монитора (после изменения состава мониторов)."""
        if self._prompt is not None or self._calibration is not None or not self.cfg.gaze.enabled:
            return
        res = self.monitors
        if reminder and not res.suspended:
            return
        enabled = [s for s in res.screens if self.cfg.gaze.monitors.get(s.key) and self.cfg.gaze.monitors[s.key].enabled]
        text = tr("Конфигурация мониторов: {n} — {names}.", n=len(res.screens),
                  names=", ".join(s.label for s in res.screens) or "—")
        text += "\n\n" + tr("Для правильного контроля взгляда выполните калибровку каждого монитора, на котором "
                             "контролируется взгляд ({n}): сначала около 20 секунд движений головой по образцу на "
                             "экране, затем на каждом мониторе по очереди 5 точек, около 15 секунд на монитор.",
                             n=len(enabled))
        if res.suspended:
            text += "\n\n" + tr("Пока калибровка не выполнена, контроль взгляда приостановлен.")
        box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Icon.Question, tr("Калибровать мониторы"), text)
        box.setWindowFlag(QtCore.Qt.WindowType.WindowStaysOnTopHint, True)
        go = box.addButton(tr("Калибровать"), QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        go.setIcon(kde.icon("crosshairs", "view-visible"))
        later = box.addButton(tr("Позже"), QtWidgets.QMessageBox.ButtonRole.RejectRole)
        later.setIcon(kde.icon("chronometer", "appointment-soon"))
        box.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose, True)

        def answered(*_):
            self._prompt = None
            if box.clickedButton() is go:
                self.start_calibration()
            elif self.monitors.suspended:
                self._remind.start()
        box.finished.connect(answered)
        self._prompt = box
        box.show()
        box.raise_()
        box.activateWindow()

    def start_calibration(self, keys=None, on_done=None, margin: Optional[float] = None) -> bool:
        """Калибровка включённых мониторов (или указанных keys) по очереди.
        on_done(результаты, ошибка) — по умолчанию результаты сразу сохраняются в настройках."""
        from .ui.calibration import CalibrationSequence
        from .ui.screens import qscreen_for

        if self._calibration is not None:
            return False
        screens = self.monitors.screens
        if keys is None:
            keys = [s.key for s in screens if self.cfg.gaze.monitors.get(s.key) and self.cfg.gaze.monitors[s.key].enabled]
        targets = [(s, qscreen_for(s.key)) for s in screens if s.key in keys]
        targets = [(s, q) for s, q in targets if q is not None]
        if not targets:
            return False
        seq = CalibrationSequence(self.engine, self.cfg.gaze.zone_margin if margin is None else margin, targets)

        def finished(results, error):
            self._calibration = None
            if on_done is not None:
                on_done(results, error)
            else:
                self._calibration_done(results, error, targets)
        seq.done.connect(finished)
        self._calibration = seq
        seq.start()
        return True

    def _calibration_done(self, results, error, targets) -> None:
        if results is None:
            log.warning("Калибровка не выполнена: %s", error)
            self.notify(tr("Калибровка не выполнена"), error or "")
            if self.monitors.suspended:
                self._remind.start()
            return
        apply_calibration(self.cfg, results, {s.key: s for s, _ in targets})
        self.save_config()
        self.engine.apply_config(self.cfg)
        self.update_monitors()
        self.publish_system("gaze_calibrated", tr("Выполнена калибровка взгляда: {names}",
                                                  names=", ".join(s.label for s, _ in targets)))
        if self._settings is not None:
            self._settings.reload_monitors()

    def shutdown(self) -> None:
        if self._remote_cancel is not None:
            self._remote_cancel.set()
        self.publish_system("app_stopped", tr("{app} остановлен", app=app_name()))
        self.sound.stop()
        self.overlay.set_state(False, False)
        self.engine.stop()
        self.scheduler.stop()
        self.mailer.stop()
        self.server.stop()
        self.store.close()
        self.tray.hide()

    def _daily(self) -> None:
        n = self.store.purge(self.cfg.general.log_retention_days)
        if n:
            log.info("Удалено устаревших событий: %d", n)

    # ---------------------------------------------------------------- config
    def save_config(self) -> None:
        self.config_store.save(self.cfg)

    def apply_config(self, cfg: Config, source: str = "admin") -> None:
        """Применить настройки. source: admin — из окна программы, server — получены с сервера."""
        old = self.cfg
        self.cfg = cfg.copy()
        self.save_config()
        if old.general.language != self.cfg.general.language:
            set_language(self.qapp, self.cfg.general.language)
            self._build_menu()
            self._last_icon_key = None
        if old.general.tray_icon_color != self.cfg.general.tray_icon_color:
            self._apply_icon_theme(force=True)
        self._update_tray_visibility()
        self.engine.apply_config(self.cfg)
        self.dispatcher.set_config(self.cfg)
        self.mailer.set_config(self.cfg.email)
        self.server.set_config(self.cfg.server)
        if old.schedule != self.cfg.schedule:
            self.scheduler.reschedule()
        g = self.cfg.gaze
        self.overlay.configure(g.border_width, g.border_color, g.blink_interval_ms)
        try:
            autostart.set_enabled(self.cfg.general.autostart, self._black)
        except OSError as exc:
            log.warning("Автозапуск: %s", exc)
        if source == "admin":
            self.publish_system("settings_changed", tr("Настройки изменены администратором"))
            o, n = old.server, self.cfg.server
            if n.enabled and n.url and (not o.enabled or o.url != n.url or o.analyzer_id != n.analyzer_id):
                self.start_remote_sync(register_only=True)   # новый сервер событий — регистрация на нём
        if hasattr(self, "watcher"):
            res = self.update_monitors()
            if self.cfg.gaze.enabled and not old.gaze.enabled and res.suspended:
                QtCore.QTimer.singleShot(800, self.prompt_calibration)   # контроль взгляда только что включён
        self.refresh_gaze_outputs()

    # ------------------------------------------------------ сервер настроек
    def start_remote_sync(self, manual: bool = False, register_only: bool = False) -> bool:
        """Регистрация на сервере (событий и/или настроек) и получение настроек — в отдельном потоке.
        При запуске программы недоступный сервер опрашивается повторно (сеть могла ещё не подняться):
        раз в 30 с, не дольше 5 минут. → False, если обращаться не к чему."""
        cfg = self.cfg.copy()
        fetch = cfg.server.config_enabled and not register_only
        if not fetch and not (cfg.server.enabled and remote_config.base_of(cfg.server.url)):
            return False
        if self._remote_cancel is not None:
            self._remote_cancel.set()        # предыдущее обращение (повторы при запуске) больше не нужно
        cancel = self._remote_cancel = threading.Event()

        def run():
            deadline = time.monotonic() + remote_config.RETRY_FOR_S
            while True:
                res = remote_config.sync(cfg, fetch)
                if cancel.is_set():
                    return
                if res.ok or manual or time.monotonic() > deadline:
                    break
                log.info("Сервер недоступен (%s), повтор через %d с", res.error, remote_config.RETRY_S)
                if cancel.wait(remote_config.RETRY_S):
                    return
            self.bridge.remote.emit(res, manual)
        threading.Thread(target=run, name="server-config", daemon=True).start()
        return True

    def _on_remote(self, res: "remote_config.SyncResult", manual: bool) -> None:
        ok, text = True, ""
        if res.data is not None:
            try:
                applied = remote_config.apply_remote(self.cfg, res.data)
            except remote_config.RemoteConfigError as exc:
                res.rejected = str(exc)
            else:
                if applied.ignored:
                    log.info("Настройки с сервера: пропущены неизвестные параметры: %s", ", ".join(applied.ignored))
                ver = applied.version if applied.version is not None else "—"
                if applied.changed:
                    log.info("Настройки с сервера (версия %s): изменены %s", ver, ", ".join(applied.changed))
                    self.apply_config(applied.cfg, source="server")
                    text = tr("Настройки с сервера применены (версия {v}, изменено параметров: {n})",
                              v=ver, n=len(applied.changed))
                    self.publish_system("config_applied", text, {"version": applied.version,
                                                                 "changed": applied.changed[:100]})
                else:
                    self.cfg = applied.cfg          # запоминается только версия
                    self.save_config()
                    text = tr("Настройки с сервера (версия {v}) совпадают с текущими", v=ver)
        if res.rejected:
            ok = False
            text = tr("Настройки с сервера отклонены: {reason}", reason=res.rejected)
            log.warning("%s", text)
            self.publish_system("config_rejected", text, {"reason": res.rejected})
        elif res.unchanged:
            text = tr("Настройки на сервере не изменились (версия {v})", v=self.cfg.server.config_version)
        if res.error:
            ok = False
            text = (text + "; " if text else "") + res.error
            log.warning("Сервер настроек: %s", res.error)
        if not text and res.registered:
            text = tr("Регистрация на сервере выполнена")
        if text:
            self.remote_state = datetime.now().strftime("%d.%m %H:%M") + " — " + text
        if self._settings is not None:
            self._settings.remote_finished(ok, text, reload=res.data is not None and ok)

    def publish_system(self, etype: str, message: str, details: Optional[dict] = None) -> None:
        self.dispatcher.publish(Event("system", etype, message, details or {}))

    # ----------------------------------------------------------------- tray
    def _use_black_icons(self) -> bool:
        """Чёрная «C» — для светлой темы оформления (или по выбору в настройках)."""
        palette_light = self.qapp.palette().color(QtGui.QPalette.ColorRole.Window).lightness() >= 128
        return theme.use_black_icons(self.cfg.general.tray_icon_color, palette_light)

    def _apply_icon_theme(self, force: bool = False) -> None:
        black = self._use_black_icons()
        if black == self._black and not force:
            return
        self._black = black
        log.info("Значки: %s вариант", "чёрный" if black else "белый")
        self._build_tray_icons()
        self._last_icon_key = None
        self._on_status(self.engine.status)
        self.qapp.setWindowIcon(icons.app_icon(black))
        autostart.ensure_desktop_integration(self.cfg.general.autostart, black)

    def _build_tray_icons(self) -> None:
        """Монохромный логотип; состояние — видом центральной точки."""
        color = icons.ring_color(self._black)
        filled, hollow = icons.tray_icon(color, "filled"), icons.tray_icon(color, "hollow")
        self._icons = {
            "ok": filled,                                   # авторизованный пользователь у экрана
            "idle": hollow,                                 # перед экраном никого нет
            "warn": hollow,                                 # лицо ещё не распознано
            "alert": filled, "alert_off": hollow,           # посторонний / взгляд не на экране — мигает
            "paused": icons.tray_icon(color, "pause"),
            "error": icons.tray_icon(color, "cross"),
        }

    def _blink_tick(self) -> None:
        self._blink_on = not self._blink_on
        self.tray.setIcon(self._icons["alert" if self._blink_on else "alert_off"])

    def _build_menu(self) -> None:
        menu = QtWidgets.QMenu()
        self._status_action = menu.addAction(tr("Запуск…"))
        self._status_action.setEnabled(False)
        menu.addSeparator()
        kde.menu_action(menu, tr("Открыть окно программы…"), "configure", self.open_settings)
        pause_menu = menu.addMenu(kde.icon("media-playback-pause"), tr("Приостановить контроль"))
        for minutes in (5, 15, 30, 60):
            kde.menu_action(pause_menu, tr("На {n} мин", n=minutes), "chronometer",
                            lambda m=minutes: self._pause(m))
        self._resume_action = kde.menu_action(menu, tr("Возобновить контроль"), "media-playback-start",
                                              self.resume)
        self._resume_action.setVisible(self.engine.paused)
        menu.addSeparator()
        kde.menu_action(menu, tr("Завершить работу…"), "application-exit", self._quit)
        old = getattr(self, "_menu", None)
        self._menu = menu
        if hasattr(self, "tray"):
            self.tray.setContextMenu(menu)
        if old is not None:
            old.deleteLater()

    def _on_tray_activated(self, reason) -> None:
        # щелчок по значку открывает окно программы (как у других значков в системном лотке KDE)
        if reason in (QtWidgets.QSystemTrayIcon.ActivationReason.Trigger,
                      QtWidgets.QSystemTrayIcon.ActivationReason.DoubleClick):
            self.open_settings()

    def _update_tray_visibility(self, key: Optional[str] = None) -> None:
        """Руководство KDE: значок в лотке — только когда есть необычное состояние (если не выбрано «всегда")."""
        key = key or self._last_icon_key or "idle"
        want = self.cfg.general.tray_icon == "always" or key in ("alert", "paused", "error")
        if want != self.tray.isVisible():
            self.tray.setVisible(want)

    def notify(self, title: str, text: str = "") -> None:
        """Системное уведомление через службу уведомлений рабочего стола (notify-send или gdbus);
        если её нет — всплывающее сообщение значка в лотке."""
        icon = autostart.icon_ref(self._black)
        cmd = None
        if shutil.which("notify-send"):
            cmd = ["notify-send", "-a", app_name(), "-i", icon, title, text]
        elif shutil.which("gdbus"):
            cmd = ["gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications",
                   "--object-path", "/org/freedesktop/Notifications",
                   "--method", "org.freedesktop.Notifications.Notify",
                   app_name(), "0", icon, title, text, "[]", "{}", "-1"]
        if cmd is not None:
            try:
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
            except OSError as exc:
                log.debug("Уведомление не отправлено: %s", exc)
        if self.tray.isVisible() and self.tray.supportsMessages():
            self.tray.showMessage(title, text)

    def _authorize(self, purpose: str) -> bool:
        if self._busy_dialog:
            return False
        self._busy_dialog = True
        try:
            if not auth.is_configured(self.cfg.auth):
                dlg = SetCredentialsDialog(self.cfg.auth.__class__(), True)
                if not run_dialog(dlg):
                    return False
                self.cfg.auth = dlg.auth_cfg
                self.save_config()
                self.publish_system("credentials_created", tr("Заданы учётные данные администратора"))
                return True
            dlg = LoginDialog(self.cfg.auth, self.guard, purpose)
            ok = run_dialog(dlg)
            if dlg.failures:
                self.publish_system("login_failed",
                                    tr("Неудачные попытки входа ({purpose}): {n}", purpose=purpose, n=dlg.failures),
                                    {"username": dlg.failed_user})
            if ok:
                self.publish_system("login_ok", tr("Вход администратора: {purpose}", purpose=purpose))
            return ok
        finally:
            self._busy_dialog = False

    def open_settings(self, page: str = "status", authorized: bool = False) -> None:
        if self._settings is not None:
            self._settings.show()
            self._settings.raise_()
            self._settings.activateWindow()
            return
        if not authorized and not self._authorize(tr("Открыть окно программы")):
            return
        from .ui.settings import SettingsDialog

        self._settings = SettingsDialog(self, page=page if isinstance(page, str) else "status")
        self._settings.finished.connect(self._settings_closed)
        self._settings.show()
        self._settings.raise_()
        self._settings.activateWindow()

    def _settings_closed(self, *_):
        if self._settings is not None:
            self._settings.deleteLater()
        self._settings = None

    def reopen_settings(self, page: str = "status") -> None:
        """Пересоздать окно (после смены языка) без повторного ввода пароля."""
        if self._settings is not None:
            dlg, self._settings = self._settings, None
            dlg.finished.disconnect(self._settings_closed)
            dlg.close()
            dlg.deleteLater()
        self.open_settings(page, authorized=True)

    def _pause(self, minutes: int) -> None:
        if self._authorize(tr("Приостановить контроль на {n} мин", n=minutes)):
            self.pause(minutes)

    def pause(self, minutes: int) -> None:
        self.engine.pause(minutes * 60)
        self.publish_system("paused", tr("Контроль приостановлен на {n} мин", n=minutes))

    def resume(self) -> None:
        self.engine.resume()
        self.publish_system("resumed", tr("Контроль возобновлён"))

    def _quit(self) -> None:
        if self._authorize(tr("Завершить работу программы")):
            self.quit_now()

    def quit_now(self) -> None:
        self.qapp.quit()

    def _on_ipc(self) -> None:
        conn = self._server.nextPendingConnection()
        if conn is None:
            return
        conn.waitForReadyRead(500)
        cmd = bytes(conn.readAll()).decode(errors="ignore").strip()
        conn.disconnectFromServer()
        if cmd == "settings":
            QtCore.QTimer.singleShot(0, self.open_settings)

    # ------------------------------------------------------------ feedback
    def status_text(self, st: Optional[EngineStatus] = None) -> str:
        st = st or self.engine.status
        if st.state == "error":
            return tr("Ошибка: {msg}", msg=st.message)
        if st.state == "camera_error":
            return tr("Камера: {msg}", msg=st.message)
        if st.state == "starting":
            return tr("Запуск…")
        if st.state == "paused":
            # во время паузы кто перед экраном и куда смотрит не анализируется — и не показывается
            return tr("Пауза ({n} мин)", n=int(st.paused_until // 60) + 1) + "; " + tr("контроль не ведётся")
        parts = []
        if st.faces == 0:
            parts.append(tr("перед экраном никого нет"))
        else:
            parts.append(tr("лиц: {n}", n=st.faces))
            if st.authorized:
                parts.append(tr("авторизованы: {names}", names=", ".join(st.authorized)))
            if st.unknown:
                parts.append(tr("посторонних: {n}", n=st.unknown))
        if self.cfg.gaze.enabled and st.gaze_suspended:
            parts.append(tr("контроль взгляда приостановлен: нужна калибровка мониторов"))
        elif self.cfg.gaze.enabled and st.authorized:
            parts.append(tr("взгляд: {state}", state=tr("на экране") if st.on_screen else tr("не на экране")))
        if st.message:
            parts.append(st.message)
        return "; ".join(parts)

    def _on_status(self, st: EngineStatus) -> None:
        text = self.status_text(st)
        self._status_action.setText(text if len(text) < 90 else text[:87] + "…")
        self._resume_action.setVisible(st.state == "paused")
        if st.state in ("error", "camera_error"):
            key = "error"
        elif st.state == "paused":
            key = "paused"
        elif st.unknown or st.gaze_stage > 0:
            key = "alert"
        elif st.authorized:
            key = "ok"
        elif st.faces:
            key = "warn"
        else:
            key = "idle"
        tooltip = f"{app_name()}: {text}"
        if key != self._last_icon_key:
            self.tray.setIcon(self._icons[key])
            self._last_icon_key = key
            self._update_tray_visibility(key)
            if key == "alert":
                self._blink_on = True
                self._blink.start()
            else:
                self._blink.stop()
        if self.tray.toolTip() != tooltip:
            self.tray.setToolTip(tooltip)

    def _on_stage(self, stage: int) -> None:
        self._stage = GazeStage(stage)
        log.debug("Стадия взгляда: %s", stage_text(self._stage))
        self.refresh_gaze_outputs()

    def refresh_gaze_outputs(self) -> None:
        stage = self._stage
        g = self.cfg.gaze
        self.overlay.set_state(stage >= GazeStage.RED, stage >= GazeStage.BLINK)
        if stage >= GazeStage.SOUND:
            self.sound.start_loop(g.sound, g.sound_repeat_s, g.volume)
        elif self.sound.looping or self._settings is None:
            self.sound.stop()


def apply_calibration(cfg: Config, results: dict, screens: dict) -> None:
    """Сохранить зоны, полученные калибровкой, в настройках мониторов."""
    from .config import MonitorConfig

    for key, zone in results.items():
        s = screens[key]
        mc = cfg.gaze.monitors.setdefault(key, MonitorConfig(label=s.label))
        mc.label, mc.width, mc.height, mc.calibrated = s.label, s.width, s.height, True
        mon.store_calibration(mc, zone)
    cfg.gaze.calibrated = True


def send_ipc(command: str) -> bool:
    """Передать команду уже запущенному экземпляру. True — экземпляр найден."""
    sock = QtNetwork.QLocalSocket()
    sock.connectToServer(SERVER_NAME)
    if not sock.waitForConnected(500):
        return False
    sock.write(command.encode())
    sock.flush()
    sock.waitForBytesWritten(500)
    sock.disconnectFromServer()
    return True


def install_translator(qapp, lang: str = "ru") -> None:
    """Подписи стандартных кнопок Qt (OK/Отмена/Применить) на языке интерфейса."""
    old = getattr(qapp, "_qt_translator", None)
    if old is not None:
        qapp.removeTranslator(old)
        qapp._qt_translator = None
    if lang != "ru":
        return
    info = QtCore.QLibraryInfo
    try:
        path = info.path(info.LibraryPath.TranslationsPath)
    except AttributeError:
        path = info.location(info.TranslationsPath)
    translator = QtCore.QTranslator(qapp)
    if translator.load(QtCore.QLocale("ru_RU"), "qtbase", "_", path):
        qapp.installTranslator(translator)
        qapp._qt_translator = translator


def set_language(qapp, setting: str) -> str:
    lang = i18n.set_language(setting)
    install_translator(qapp, lang)
    qapp.setApplicationDisplayName(app_name())
    return lang


def run(allow_download: bool = True, open_settings: bool = False) -> int:
    store = ConfigStore()
    cfg = store.load()
    i18n.set_language(cfg.general.language)
    qapp = QtWidgets.QApplication.instance() or QtWidgets.QApplication([app_name()])
    qapp.setApplicationName(APP_ID)
    qapp.setQuitOnLastWindowClosed(False)
    kde.init_icon_theme()
    qapp.setWindowIcon(icons.app_icon(theme.use_black_icons(cfg.general.tray_icon_color)))
    if hasattr(qapp, "setDesktopFileName"):
        qapp.setDesktopFileName(autostart.MENU_FILE[:-len(".desktop")])  # связь окон с пунктом меню
    set_language(qapp, cfg.general.language)
    if send_ipc("settings" if open_settings else "ping"):
        log.info("%s уже запущен", app_name())
        return 0
    if not store.path.exists():
        store.save(cfg)
    app = TrayApp(qapp, store, cfg, allow_download)
    app.start()
    if not auth.is_configured(cfg.auth) or open_settings:
        QtCore.QTimer.singleShot(1500, app.open_settings)
    # периодически возвращаем управление интерпретатору, чтобы обрабатывались SIGTERM/SIGINT
    sig_timer = QtCore.QTimer()
    sig_timer.timeout.connect(lambda: None)
    sig_timer.start(1000)
    t0 = time.monotonic()
    try:
        code = exec_(qapp)
    finally:
        app.shutdown()
        log.info("Работа завершена (%.0f с)", time.monotonic() - t0)
    return int(code or 0)
