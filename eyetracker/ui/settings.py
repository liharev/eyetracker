"""Окно программы: состояние контроля и настройки (открывается после ввода логина и пароля).

Устроено как окна настроек KDE: слева — список страниц по группам, справа — страница с заголовком,
внизу — «Справка», «OK», «Применить», «Отмена». Сообщения о результате действий и ошибках
показываются на самой странице (встроенным сообщением), а не отдельными окнами.
"""
from __future__ import annotations

import copy
import glob
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

from .. import APP_ID
from .. import mailer as mailer_mod
from .. import modes as modes_mod
from .. import monitors as mon
from .. import sound as sound_mod
from ..config import EVENT_CATEGORIES, Config, MonitorConfig, category_title
from ..events import events_to_csv
from ..i18n import N_, tr
from ..policy import stage_text
from ..qt import QShortcut, Qt, QtCore, QtGui, QtWidgets, Signal
from . import kde
from .diagnostics import DiagnosticsTab
from .enroll import EnrollDialog
from .help import HelpWindow, apply_tooltips
from .login import SetCredentialsDialog, run_dialog
from .widgets import ColorButton, FrameView, dspin, ispin

# Страницы окна: (ключ, название — ключ tr и раздела справки, значок). None — заголовок группы.
PAGES = [
    (None, N_("Контроль"), ""),
    ("status", N_("Состояние"), "security-high"),
    ("lock", N_("Блокировка экрана"), "system-lock-screen"),
    ("gaze", N_("Контроль взгляда"), "view-visible"),
    ("monitors", N_("Мониторы"), "video-display"),
    ("alerts", N_("Сигнализация"), "preferences-desktop-sound"),
    ("faces", N_("Авторизованные лица"), "system-users"),
    (None, N_("Оповещения"), ""),
    ("notify", N_("Уведомления"), "preferences-desktop-notification"),
    ("mail", N_("Почта"), "mail-message"),
    ("server", N_("Сервер событий"), "network-server"),
    ("journal", N_("Журнал событий"), "view-history"),
    (None, N_("Система"), ""),
    ("general", N_("Общие"), "preferences-system"),
    ("camera", N_("Камера"), "camera-web"),
    ("performance", N_("Производительность"), "speedometer"),
    ("diag", N_("Диагностика"), "utilities-system-monitor"),
    ("account", N_("Учётная запись"), "user-identity"),
]
PAGE_TITLES = {key: title for key, title, _ in PAGES if key}

# параметры режима контроля → элементы окна, где они настраиваются
MODE_WIDGETS = {"presence.leave_debounce_s": "leave_debounce", "presence.absence_timeout_s": "abs_timeout",
                "authorized.timeout_s": "unauth_timeout", "stranger.confirm_s": "stranger_confirm",
                "lock.relock_interval_s": "relock", "gaze.t1_s": "t1", "gaze.t2_s": "t2", "gaze.t3_s": "t3",
                "gaze.t4_s": "t4", "gaze.return_debounce_s": "ret_debounce", "gaze.face_lost_is_away": "lost_away",
                "gaze.eyes_closed_is_away": "closed_away", "gaze.zone_margin": "zone_margin"}


class Page(QtWidgets.QWidget):
    """Страница: заголовок, встроенное сообщение и содержимое (с прокруткой, если нужно)."""

    def __init__(self, key: str, body: QtWidgets.QWidget, scroll: bool = True, parent=None):
        super().__init__(parent)
        self.key = key
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(kde.LARGE * 2, kde.LARGE * 2, kde.LARGE * 2, kde.LARGE)
        lay.setSpacing(kde.LARGE)
        self.title = kde.heading(tr(PAGE_TITLES[key]), 1)
        lay.addWidget(self.title)
        self.message = kde.MessageWidget(self)
        lay.addWidget(self.message)
        if scroll:
            area = QtWidgets.QScrollArea()
            area.setWidgetResizable(True)
            area.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
            area.setWidget(body)
            body.setAutoFillBackground(False)
            area.viewport().setAutoFillBackground(False)
            lay.addWidget(area, 1)
        else:
            lay.addWidget(body, 1)


def _form_page() -> tuple:
    """Содержимое страницы-формы: виджет и QFormLayout в нём (форма прижата к верху)."""
    w = QtWidgets.QWidget()
    outer = QtWidgets.QVBoxLayout(w)
    outer.setContentsMargins(0, 0, 0, 0)
    f = kde.form()
    outer.addLayout(f)
    outer.addStretch(1)
    return w, f


class SettingsDialog(QtWidgets.QDialog):
    _async_done = Signal(str, bool, str)  # (страница, успех, текст)

    def __init__(self, app, parent=None, page: str = "status"):
        super().__init__(parent)
        self.app = app
        self.cfg: Config = app.cfg.copy()
        self.setWindowTitle(tr("Настройки"))
        self.setWindowFlag(Qt.WindowType.WindowMinMaxButtonsHint, True)
        self._async_done.connect(self._on_async_done)
        self._help: Optional[HelpWindow] = None

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        body = QtWidgets.QHBoxLayout()
        body.setSpacing(0)
        root.addLayout(body, 1)

        self.sidebar = QtWidgets.QListWidget()
        self.sidebar.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.sidebar.setIconSize(QtCore.QSize(kde.ICON_SMALL_MEDIUM, kde.ICON_SMALL_MEDIUM))
        self.sidebar.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.sidebar.setAccessibleName(tr("Страницы"))
        body.addWidget(self.sidebar)
        line = QtWidgets.QFrame()
        line.setFrameShape(QtWidgets.QFrame.Shape.VLine)
        line.setFrameShadow(QtWidgets.QFrame.Shadow.Sunken)
        body.addWidget(line)
        self.stack = QtWidgets.QStackedWidget()
        body.addWidget(self.stack, 1)

        builders = {"status": (self._page_status, True), "lock": (self._page_lock, True),
                    "gaze": (self._page_gaze, True), "monitors": (self._page_monitors, True),
                    "alerts": (self._page_alerts, True), "faces": (self._page_faces, False),
                    "notify": (self._page_notify, True), "mail": (self._page_mail, True),
                    "server": (self._page_server, True),
                    "journal": (self._page_journal, False), "general": (self._page_general, True),
                    "camera": (self._page_camera, False), "performance": (self._page_performance, True),
                    "diag": (self._page_diag, True), "account": (self._page_account, True)}
        self.pages: Dict[str, Page] = {}
        self._rows: Dict[str, int] = {}
        for key, title, icon_name in PAGES:
            item = QtWidgets.QListWidgetItem(tr(title))
            if key is None:
                # заголовок группы: не выбирается, мелкий полужирный текст
                item.setFlags(Qt.ItemFlag.NoItemFlags)
                f = item.font()
                f.setWeight(QtGui.QFont.Weight.DemiBold)
                f.setPointSizeF(f.pointSizeF() * 0.9)
                item.setFont(f)
                if self.sidebar.count():
                    item.setSizeHint(QtCore.QSize(0, kde.grid_unit() * 2))
                self.sidebar.addItem(item)
                continue
            build, scroll = builders[key]
            page_widget = Page(key, build(), scroll)
            self.pages[key] = page_widget
            self.stack.addWidget(page_widget)
            item.setIcon(kde.icon(icon_name, "preferences-other"))
            item.setData(Qt.ItemDataRole.UserRole, key)
            self._rows[key] = self.sidebar.count()
            self.sidebar.addItem(item)
        g = kde.grid_unit()
        self.sidebar.setFixedWidth(max(g * 11, self.sidebar.sizeHintForColumn(0) + g * 2))
        self.sidebar.currentItemChanged.connect(self._page_changed)

        line = QtWidgets.QFrame()
        line.setFrameShape(QtWidgets.QFrame.Shape.HLine)
        line.setFrameShadow(QtWidgets.QFrame.Shadow.Sunken)
        root.addWidget(line)
        SB = QtWidgets.QDialogButtonBox.StandardButton
        self.buttons = QtWidgets.QDialogButtonBox(SB.Help | SB.Ok | SB.Apply | SB.Cancel)
        self.buttons.setContentsMargins(kde.LARGE, kde.LARGE, kde.LARGE, kde.LARGE)
        self.buttons.accepted.connect(self._ok)
        self.buttons.rejected.connect(self.reject)
        self.buttons.helpRequested.connect(self.show_help)
        self.buttons.button(SB.Apply).clicked.connect(self._apply)
        root.addWidget(self.buttons)

        apply_tooltips(self)
        QShortcut(QtGui.QKeySequence(QtGui.QKeySequence.StandardKey.HelpContents), self, self.show_help)

        self._load()
        self.app.engine.preview_enabled = True
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(200)
        self._restore_geometry()
        self.show_page(page)

    # ================================================================ навигация
    def show_page(self, key: str) -> None:
        self.sidebar.setCurrentRow(self._rows.get(key, self._rows["status"]))

    def current_page(self) -> str:
        item = self.sidebar.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else "status"

    def _page_changed(self, cur, _prev=None) -> None:
        if cur is None:
            return
        key = cur.data(Qt.ItemDataRole.UserRole)
        self.stack.setCurrentWidget(self.pages[key])
        # заголовок окна описывает то, что в нём видно (название программы Qt добавит сам)
        self.setWindowTitle(tr(PAGE_TITLES[key]))
        if key == "journal":
            self._refresh_journal()
        self._tick()

    def _msg(self, page: str, kind: int, text: str, actions=()) -> None:
        self.pages[page].message.show_message(kind, text, actions)

    def _restore_geometry(self) -> None:
        g = kde.grid_unit()
        self.resize(g * 52, g * 40)
        geo = QtCore.QSettings(APP_ID, "window").value("settings/geometry")
        if geo is not None:
            self.restoreGeometry(geo)

    # ================================================================ страницы
    def _page_status(self) -> QtWidgets.QWidget:
        w, f = _form_page()
        self.state_msg = kde.MessageWidget(closable=False)
        f.addRow(self.state_msg)
        self.st_people = kde.value_label()
        self.st_gaze = kde.value_label()
        self.st_engine = kde.value_label()
        f.addRow(tr("Перед экраном:"), self.st_people)
        f.addRow(tr("Взгляд:"), self.st_gaze)
        f.addRow(tr("Обработка:"), self.st_engine)

        kde.add_section(f, tr("Режим контроля"))
        self.mode_combo = QtWidgets.QComboBox()
        self.mode_combo.setAccessibleName(tr("Режим контроля"))
        self.mode_save_btn = kde.button(tr("Сохранить как режим…"), "document-save-as", self._mode_save)
        self.mode_del_btn = kde.button(tr("Удалить режим…"), "edit-delete", self._mode_delete)
        f.addRow(tr("Режим:"), kde.hbox(self.mode_combo, self.mode_save_btn, self.mode_del_btn))
        self.mode_hint = kde.add_hint(f, "")
        self.mode_combo.activated.connect(self._mode_chosen)

        kde.add_section(f, tr("Контроль"))
        self.pause_btn = kde.button(tr("Приостановить контроль"), "media-playback-pause")
        menu = QtWidgets.QMenu(self.pause_btn)
        for minutes in (5, 15, 30, 60):
            kde.menu_action(menu, tr("На {n} мин", n=minutes), "chronometer", lambda m=minutes: self._pause(m))
        self.pause_btn.setMenu(menu)
        self.resume_btn = kde.button(tr("Возобновить контроль"), "media-playback-start", self._resume)
        f.addRow("", kde.hbox(self.pause_btn, self.resume_btn))
        kde.add_hint(f, tr("На время паузы экран не блокируется и взгляд не контролируется. "
                           "Приостановка записывается в журнал."))
        self.quit_btn = kde.button(tr("Завершить работу программы…"), "application-exit", self._quit)
        f.addRow("", kde.hbox(self.quit_btn))
        return w

    def _page_lock(self) -> QtWidgets.QWidget:
        w, f = _form_page()
        kde.add_section(f, tr("Когда блокировать экран"), first=True)
        self.leave_debounce = dspin(0.5, 60, 0.5, 1, tr(" с"))
        f.addRow(tr("Считать, что человек ушёл, через:"), self.leave_debounce)
        kde.add_hint(f, tr("Столько времени лица не должно быть видно — короткие пропадания не считаются."))

        self.lock_abs = QtWidgets.QCheckBox(tr("Если перед экраном никого нет"))
        self.abs_timeout = dspin(1, 86400, 5, 0, tr(" с"))
        self.lock_unauth = QtWidgets.QCheckBox(tr("Если перед экраном нет авторизованного лица"))
        self.unauth_timeout = dspin(1, 86400, 1, 0, tr(" с"))
        self.lock_stranger = QtWidgets.QCheckBox(tr("Если появилось постороннее лицо"))
        self.stranger_confirm = dspin(0, 60, 0.5, 1, tr(" с"))
        rows = ((self.lock_abs, tr("Через:"), self.abs_timeout),
                (self.lock_unauth, tr("Через:"), self.unauth_timeout),
                (self.lock_stranger, tr("Если виден дольше:"), self.stranger_confirm))
        first = True
        for box, text, spin in rows:
            f.addRow(tr("Блокировать экран:") if first else "", box)
            first = False
            label = QtWidgets.QLabel(text)
            label.setBuddy(spin)
            f.addRow("", kde.indented(kde.hbox(label, spin), box))
            box.toggled.connect(lambda on, a=label, b=spin: (a.setEnabled(on), b.setEnabled(on)))
        kde.add_hint(f, tr("Второе и третье условия работают, только если есть хотя бы одно авторизованное "
                           "лицо. Блокировка при постороннем срабатывает, даже если рядом авторизованный "
                           "пользователь."))

        kde.add_section(f, tr("Способ блокировки"))
        self.lock_method = QtWidgets.QComboBox()
        self.lock_method.addItem(tr("Автоматически"), "auto")
        self.lock_method.addItem(tr("Своя команда"), "custom")
        self.lock_cmd = QtWidgets.QLineEdit()
        self.lock_cmd.setPlaceholderText("loginctl lock-session")
        self.lock_method.currentIndexChanged.connect(
            lambda *_: self.lock_cmd.setEnabled(self.lock_method.currentData() == "custom"))
        self.relock = dspin(3, 3600, 1, 0, tr(" с"))
        f.addRow(tr("Способ:"), self.lock_method)
        kde.add_hint(f, tr("Автоматически: loginctl, D-Bus, xflock4 и другие известные команды."))
        f.addRow(tr("Команда:"), self.lock_cmd)
        f.addRow(tr("Повторно блокировать через:"), self.relock)
        kde.add_hint(f, tr("Если после разблокировки причина блокировки сохраняется."))
        f.addRow("", kde.hbox(kde.button(tr("Заблокировать экран для проверки…"), "system-lock-screen",
                                         self._test_lock)))
        return w

    def _page_gaze(self) -> QtWidgets.QWidget:
        w, f = _form_page()
        self.gaze_on = QtWidgets.QCheckBox(tr("Следить, чтобы авторизованный пользователь смотрел на экран"))
        f.addRow(self.gaze_on)
        self._gaze_widgets = []

        kde.add_section(f, tr("Когда взгляд не на экране"))
        self.t1 = dspin(0, 3600, 0.5, 1, tr(" с"))
        self.t2 = dspin(0, 3600, 0.5, 1, tr(" с"))
        self.t3 = dspin(0, 3600, 0.5, 1, tr(" с"))
        self.t4 = dspin(1, 86400, 5, 0, tr(" с"))
        # мигание — не раньше рамки, звук — не раньше мигания: ошибку нельзя ввести
        self.t1.valueChanged.connect(lambda v: self.t2.setMinimum(v))
        self.t2.valueChanged.connect(lambda v: self.t3.setMinimum(v))
        self.t4_label = QtWidgets.QLabel(tr("Отправить письмо через:"))
        f.addRow(tr("Показать рамку через:"), self.t1)
        f.addRow(tr("Мигать рамкой через:"), self.t2)
        f.addRow(tr("Включить звуковой сигнал через:"), self.t3)
        f.addRow(self.t4_label, self.t4)
        self.t4_hint = kde.add_hint(f, "")
        kde.add_hint(f, tr("Время отсчитывается с момента, когда взгляд ушёл с экрана. Когда взгляд "
                           "возвращается, рамка и звук выключаются."))
        self.ret_debounce = dspin(0, 5, 0.1, 1, tr(" с"))
        f.addRow(tr("Считать, что взгляд вернулся, через:"), self.ret_debounce)

        kde.add_section(f, tr("Что считать взглядом мимо экрана"))
        self.lost_away = QtWidgets.QCheckBox(tr("Лицо пропало из кадра (человек отвернулся)"))
        self.closed_away = QtWidgets.QCheckBox(tr("Глаза закрыты"))
        f.addRow(tr("Взгляд не на экране, если:"), self.lost_away)
        f.addRow("", self.closed_away)
        kde.add_hint(f, tr("Мониторы, на которых контролируется взгляд, и их калибровка — на странице "
                           "«Мониторы»; рамка и звуковой сигнал — на странице «Сигнализация»."))
        self._gaze_widgets = [self.t1, self.t2, self.t3, self.ret_debounce, self.lost_away, self.closed_away]
        self.gaze_on.toggled.connect(self._gaze_toggled)
        return w

    def _page_monitors(self) -> QtWidgets.QWidget:
        w, f = _form_page()
        self.monitor_list = QtWidgets.QListWidget()
        self.monitor_list.setMaximumHeight(kde.grid_unit() * 7)
        self.monitor_list.setAlternatingRowColors(True)
        self.monitor_list.itemChanged.connect(self._monitor_toggled)
        self.monitor_list.currentItemChanged.connect(lambda *_: self._monitor_selected())
        f.addRow(self.monitor_list)
        kde.add_hint(f, tr("Отметьте мониторы, на которых контролируется взгляд. Взгляд на монитор без отметки "
                           "считается взглядом мимо экрана."), span=True)
        self.calib_all_btn = kde.button(tr("Калибровать все…"), "crosshairs", lambda: self._calibrate(None))
        self.calib_one_btn = kde.button(tr("Калибровать выбранный…"), "crosshairs",
                                        lambda: self._calibrate([self._selected_monitor()]
                                                                if self._selected_monitor() else None))
        self.reset_btn = kde.button(tr("Сбросить калибровку"), "edit-reset", self._reset_zone)
        f.addRow(kde.hbox(self.calib_all_btn, self.calib_one_btn, self.reset_btn))

        kde.add_section(f, tr("Зона взгляда выбранного монитора"))
        self.calib_state = kde.value_label()
        f.addRow(self.calib_state)
        self.yaw_min = dspin(-90, 90, 1, 1, "°")
        self.yaw_max = dspin(-90, 90, 1, 1, "°")
        self.pitch_min = dspin(-90, 90, 1, 1, "°")
        self.pitch_max = dspin(-90, 90, 1, 1, "°")
        for spin in (self.yaw_min, self.yaw_max, self.pitch_min, self.pitch_max):
            spin.valueChanged.connect(self._zone_edited)
        self.yaw_min.setAccessibleName(tr("По горизонтали, от"))
        self.yaw_max.setAccessibleName(tr("По горизонтали, до"))
        self.pitch_min.setAccessibleName(tr("По вертикали, от"))
        self.pitch_max.setAccessibleName(tr("По вертикали, до"))
        f.addRow(tr("По горизонтали:"), kde.hbox(self.yaw_min, "–", self.yaw_max))
        f.addRow(tr("По вертикали:"), kde.hbox(self.pitch_min, "–", self.pitch_max))
        kde.add_hint(f, tr("Углы взгляда относительно направления на камеру. Камера над экраном, поэтому "
                           "взгляд вниз — отрицательные углы. Зону задаёт калибровка: 5 точек на мониторе."))
        self.zone_margin = dspin(0, 30, 0.5, 1, "°")
        self.eye_gain = dspin(0.5, 5, 0.1, 1)
        f.addRow(tr("Допуск:"), self.zone_margin)
        f.addRow(tr("Коэффициент поворота глаз:"), self.eye_gain)
        kde.add_hint(f, tr("Только для мониторов, откалиброванных без движений головой; при новой калибровке "
                           "подбирается сам."))
        self.gaze_live = kde.value_label("—")
        f.addRow(tr("Сейчас:"), self.gaze_live)
        return w

    def _page_alerts(self) -> QtWidgets.QWidget:
        w, f = _form_page()
        kde.add_section(f, tr("Рамка по краю экрана"), first=True)
        self.border_w = ispin(2, 100, " px")
        self.border_color = ColorButton(title=tr("Выбрать цвет рамки"))
        self.blink_ms = ispin(100, 3000, tr(" мс"))
        f.addRow(tr("Толщина:"), self.border_w)
        f.addRow(tr("Цвет:"), self.border_color)
        f.addRow(tr("Период мигания:"), self.blink_ms)
        f.addRow("", kde.hbox(kde.button(tr("Показать рамку"), "view-visible", lambda: self._preview_border(1)),
                              kde.button(tr("Показать мигающую"), "view-visible", lambda: self._preview_border(2)),
                              kde.button(tr("Скрыть"), "view-hidden", lambda: self._preview_border(0))))

        kde.add_section(f, tr("Звуковой сигнал"))
        self.sound = QtWidgets.QComboBox()
        self.sound.currentIndexChanged.connect(self._sound_selected)
        self.sound_del_btn = kde.icon_button(tr("Удалить звук"), "edit-delete", self._sound_delete)
        f.addRow(tr("Сигнал:"), kde.hbox(self.sound, kde.icon_button(tr("Прослушать"), "media-playback-start",
                                                                      self._sound_play),
                                         kde.icon_button(tr("Остановить"), "media-playback-stop", self._sound_stop),
                                         self.sound_del_btn, stretch=False))
        f.addRow("", kde.hbox(kde.button(tr("Добавить звук…"), "document-open", self._sound_upload)))
        kde.add_hint(f, tr("Файлы WAV, OGG, MP3 и FLAC (для MP3 нужен ffplay или mpv)."))
        self.sound_repeat = dspin(0, 60, 0.5, 1, tr(" с"))
        self.volume = QtWidgets.QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setMaximumWidth(kde.grid_unit() * 14)
        self.volume_spin = ispin(0, 100, " %")
        self.volume.valueChanged.connect(self.volume_spin.setValue)
        self.volume_spin.valueChanged.connect(self.volume.setValue)
        f.addRow(tr("Пауза между повторами:"), self.sound_repeat)
        f.addRow(tr("Громкость:"), kde.hbox(self.volume, self.volume_spin, stretch=False))
        return w

    def _page_faces(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(kde.LARGE)
        self.face_add_btn = kde.button(tr("Добавить лицо…"), "list-add-user", self._face_add)
        self.face_more_btn = kde.button(tr("Добавить образцы…"), "list-add", self._face_more)
        self.face_rename_btn = kde.button(tr("Переименовать…"), "edit-rename", self._face_rename)
        self.face_del_btn = kde.button(tr("Удалить…"), "edit-delete", self._face_remove)
        v.addWidget(kde.hbox(self.face_add_btn, self.face_more_btn, self.face_rename_btn, self.face_del_btn))
        self.faces_stack = QtWidgets.QStackedWidget()
        self.faces = QtWidgets.QListWidget()
        self.faces.setIconSize(QtCore.QSize(kde.ICON_HUGE, kde.ICON_HUGE))
        self.faces.setAlternatingRowColors(True)
        self.faces.currentItemChanged.connect(lambda *_: self._faces_selection())
        self.faces.itemDoubleClicked.connect(lambda *_: self._face_rename())
        self.faces_empty = kde.PlaceholderMessage(
            "system-users", tr("Авторизованных лиц нет"),
            tr("Пока список пуст, не работают блокировка при отсутствии авторизованного лица, блокировка при "
               "постороннем лице и контроль взгляда."),
            (tr("Добавить лицо…"), "list-add-user", self._face_add))
        frame = QtWidgets.QFrame()
        frame.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
        frame.setBackgroundRole(QtGui.QPalette.ColorRole.Base)
        frame.setAutoFillBackground(True)
        QtWidgets.QVBoxLayout(frame).addWidget(self.faces_empty)
        self.faces_stack.addWidget(self.faces)
        self.faces_stack.addWidget(frame)
        v.addWidget(self.faces_stack, 1)

        f = kde.form()
        kde.add_section(f, tr("Распознавание"), first=True)
        self.rec_thr = dspin(0.2, 0.9, 0.01, 2)
        self.det_thr = dspin(0.3, 0.99, 0.01, 2)
        self.min_face = ispin(20, 400, " px")
        self.rec_interval = dspin(0.5, 30, 0.5, 1, tr(" с"))
        f.addRow(tr("Порог сходства:"), self.rec_thr)
        kde.add_hint(f, tr("Выше — строже: меньше ложных «своих», но чаще «посторонний». Обычно 0,36–0,45."))
        f.addRow(tr("Порог обнаружения лица:"), self.det_thr)
        f.addRow(tr("Минимальный размер лица:"), self.min_face)
        kde.add_hint(f, tr("Лица мельче учитываются только как присутствие человека."))
        f.addRow(tr("Перепроверять известные лица каждые:"), self.rec_interval)
        v.addLayout(f)
        return w

    def _page_notify(self) -> QtWidgets.QWidget:
        w, f = _form_page()
        grid = QtWidgets.QGridLayout()
        grid.setHorizontalSpacing(kde.LARGE * 2)
        columns = [("email", tr("Сразу на почту")), ("log", tr("В журнал")), ("digest", tr("В отчёт")),
                   ("server", tr("На сервер"))]
        for c, (_, title) in enumerate(columns, 1):
            lbl = QtWidgets.QLabel(title)
            fnt = lbl.font()
            fnt.setWeight(QtGui.QFont.Weight.DemiBold)
            lbl.setFont(fnt)
            grid.addWidget(lbl, 0, c, Qt.AlignmentFlag.AlignHCenter)
        self.routes = {}
        for r, key in enumerate(EVENT_CATEGORIES, 1):
            grid.addWidget(QtWidgets.QLabel(category_title(key)), r, 0)
            boxes = {}
            for c, (col, title) in enumerate(columns, 1):
                cb = QtWidgets.QCheckBox()
                cb.setAccessibleName(f"{category_title(key)}: {title}")
                grid.addWidget(cb, r, c, Qt.AlignmentFlag.AlignHCenter)
                boxes[col] = cb
            # отчёт по расписанию собирается из журнала
            boxes["digest"].toggled.connect(lambda on, b=boxes: on and b["log"].setChecked(True))
            boxes["log"].toggled.connect(lambda on, b=boxes: (not on) and b["digest"].setChecked(False))
            self.routes[key] = boxes
        self.routes["gaze"]["email"].toggled.connect(self._update_t4)
        kde.add_section(f, tr("Куда направлять события"), first=True)
        f.addRow(grid)
        kde.add_hint(f, tr("Для контроля взгляда «Сразу на почту» — одно письмо, если взгляд не на экране "
                           "дольше времени, заданного на странице «Контроль взгляда». «На сервер» действует, "
                           "если отправка включена на странице «Сервер событий»."), span=True)
        self.save_snaps = QtWidgets.QCheckBox(tr("Сохранять снимок с камеры для событий в журнале"))
        f.addRow(self.save_snaps)

        kde.add_section(f, tr("Отчёт по расписанию"))
        self.sched_mode = QtWidgets.QComboBox()
        self.sched_mode.addItem(tr("Через равные промежутки"), "interval")
        self.sched_mode.addItem(tr("Ежедневно в указанное время"), "daily")
        self.sched_interval = ispin(1, 100000, tr(" мин"))
        self.sched_times = QtWidgets.QLineEdit()
        self.sched_times.setPlaceholderText("09:00, 13:00, 18:00")
        self.sched_mode.currentIndexChanged.connect(self._sched_mode_changed)
        self.sched_empty = QtWidgets.QCheckBox(tr("Отправлять отчёт, даже если новых событий нет"))
        f.addRow(tr("Отправлять:"), self.sched_mode)
        f.addRow(tr("Интервал:"), self.sched_interval)
        f.addRow(tr("Время:"), self.sched_times)
        kde.add_hint(f, tr("Часы и минуты через запятую."))
        f.addRow("", self.sched_empty)
        self.sched_next = kde.value_label("—")
        f.addRow(tr("Следующий отчёт:"), self.sched_next)
        f.addRow("", kde.hbox(kde.button(tr("Отправить отчёт сейчас"), "mail-send", self._digest_now)))
        return w

    def _page_mail(self) -> QtWidgets.QWidget:
        w, f = _form_page()
        kde.add_section(f, tr("Почтовый сервер (SMTP)"), first=True)
        self.smtp_host = QtWidgets.QLineEdit()
        self.smtp_host.setPlaceholderText("smtp.example.com")
        self.smtp_port = ispin(1, 65535)
        self.smtp_sec = QtWidgets.QComboBox()
        for key, title in (("starttls", "STARTTLS"), ("ssl", "SSL/TLS"), ("none", tr("Без шифрования"))):
            self.smtp_sec.addItem(title, key)
        self.smtp_user = QtWidgets.QLineEdit()
        self.smtp_pass = kde.password_field()
        f.addRow(tr("Сервер:"), self.smtp_host)
        f.addRow(tr("Порт:"), self.smtp_port)
        f.addRow(tr("Шифрование:"), self.smtp_sec)
        f.addRow(tr("Имя пользователя:"), self.smtp_user)
        f.addRow(tr("Пароль:"), self.smtp_pass)

        kde.add_section(f, tr("Письма"))
        self.smtp_from = QtWidgets.QLineEdit()
        self.smtp_from.setPlaceholderText("camai@example.com")
        self.smtp_to = QtWidgets.QLineEdit()
        self.smtp_to.setPlaceholderText("security@example.com, admin@example.com")
        self.smtp_prefix = QtWidgets.QLineEdit()
        self.attach_snap = QtWidgets.QCheckBox(tr("Прикладывать снимок с камеры к письму"))
        f.addRow(tr("Отправитель:"), self.smtp_from)
        f.addRow(tr("Получатели:"), self.smtp_to)
        kde.add_hint(f, tr("Адреса через запятую."))
        f.addRow(tr("Префикс темы:"), self.smtp_prefix)
        f.addRow("", self.attach_snap)
        f.addRow("", kde.hbox(kde.button(tr("Отправить тестовое письмо"), "mail-send", self._test_mail)))
        return w

    def _page_server(self) -> QtWidgets.QWidget:
        from ..server import EVENT_TYPES, TEST_EVENT_TYPE
        import socket

        w, f = _form_page()
        self.server_on = QtWidgets.QCheckBox(tr("Отправлять события на сервер"))
        f.addRow(self.server_on)
        kde.add_hint(f, tr("Каждое событие уходит отдельным запросом HTTP POST в формате JSON. Какие события "
                           "отправлять — столбец «На сервер» на странице «Уведомления»."), span=True)
        kde.add_section(f, tr("Сервер"))
        self.server_url = QtWidgets.QLineEdit()
        self.server_url.setPlaceholderText("http://192.168.52.172:9996/bsai/core/analyzer/event")
        f.addRow(tr("Адрес:"), self.server_url)
        self.server_analyzer = QtWidgets.QLineEdit()
        self.server_analyzer.setPlaceholderText(socket.gethostname())
        f.addRow(tr("Идентификатор устройства:"), self.server_analyzer)
        kde.add_hint(f, tr("Поле analyzerId и заголовок запроса Analyzer-Id. Латинские буквы, цифры и знаки "
                           ". _ : @ -; если не задан — имя компьютера."))
        self.server_camera = QtWidgets.QLineEdit()
        self.server_camera.setPlaceholderText("camera0")
        f.addRow(tr("Идентификатор камеры:"), self.server_camera)
        kde.add_hint(f, tr("Поле cameraId."))
        types = "\n".join(sorted(set(EVENT_TYPES.values())) + [TEST_EVENT_TYPE])
        f.addRow("", kde.hbox(kde.button(tr("Подключиться к серверу"), "network-connect", self._connect_server),
                              kde.button(tr("Копировать пример запроса"), "edit-copy", self._copy_example)))
        f.addRow("", kde.hbox(kde.button(tr("Отправить тестовое событие"), "document-send", self._test_server),
                              kde.ContextualHelpButton(
                                  tr("Типы событий (eventType):") + "\n" + types + "\n\n"
                                  + tr("В payload: person_id — имя распознанного лица, «unknown» — лицо не из "
                                       "базы; temp — температура лица с тепловизора; mask — маска на лице "
                                       "(true/false). Пустая строка — значения нет.")),
                              spacing=kde.SMALL))
        kde.add_section(f, tr("Отправка"))
        self.server_state = kde.value_label("—")
        f.addRow(tr("Состояние:"), self.server_state)
        self.server_clear_btn = kde.button(tr("Очистить очередь…"), "edit-clear-history", self._clear_server_queue)
        f.addRow("", kde.hbox(self.server_clear_btn))

        kde.add_section(f, tr("Получение настроек"))
        self.config_on = QtWidgets.QCheckBox(tr("Получать настройки с сервера"))
        f.addRow("", self.config_on)
        kde.add_hint(f, tr("При запуске программы и по кнопке ниже: регистрация (POST …/analyzer/connect) и запрос "
                           "настроек (GET …/analyzer/data). Не меняются с сервера: имя и пароль администратора, "
                           "база лиц, калибровка мониторов и сами настройки получения."))
        self.config_url = QtWidgets.QLineEdit()
        f.addRow(tr("Адрес сервера настроек:"), self.config_url)
        # красное предупреждение под адресом: настройки по http:// можно подменить в сети
        self.config_warn = QtWidgets.QLabel(tr(
            "Настройки передаются без шифрования (http://) — в сети их могут подменить\n"
            "(например, отключить блокировку экрана). Используйте https:// или доверенную сеть."))
        pal = self.config_warn.palette()
        pal.setColor(QtGui.QPalette.ColorRole.WindowText, kde.scheme_color("negative"))
        self.config_warn.setPalette(pal)
        self.config_warn.hide()
        f.addRow("", self.config_warn)
        kde.add_hint(f, tr("Пусто — тот же сервер, что для событий."))
        self.config_btn = kde.button(tr("Получить настройки сейчас"), "download", self._fetch_config)
        f.addRow("", kde.hbox(self.config_btn))
        self.config_state = kde.value_label("—")
        f.addRow(tr("Последнее обращение:"), self.config_state)

        self.server_on.toggled.connect(self._server_toggled)
        self.config_on.toggled.connect(self._server_toggled)
        self.server_url.textChanged.connect(self._config_addr_changed)
        self.config_url.textChanged.connect(self._config_addr_changed)
        return w

    def _server_toggled(self, *_) -> None:
        on, cfg_on = self.server_on.isChecked(), self.config_on.isChecked()
        self.server_camera.setEnabled(on)
        # адрес сервера событий — ещё и адрес настроек по умолчанию; идентификатор нужен обоим
        for w in (self.server_url, self.server_analyzer):
            w.setEnabled(on or cfg_on)
        self.config_url.setEnabled(cfg_on)
        self.config_btn.setEnabled(cfg_on)
        self._config_addr_changed()

    def _config_addr_changed(self, *_) -> None:
        from .. import remote_config

        base = remote_config.base_of(self.server_url.text())
        self.config_url.setPlaceholderText(base or "http://192.168.52.172:9996")
        srv = self._collect_server()
        self.config_warn.setVisible(self.config_on.isChecked() and remote_config.insecure(srv))

    def _collect_server(self):
        srv = copy.deepcopy(self.cfg.server)
        srv.enabled = self.server_on.isChecked()
        srv.url = self.server_url.text().strip()
        srv.analyzer_id = self.server_analyzer.text().strip()
        srv.camera_id = self.server_camera.text().strip() or "camera0"
        srv.config_enabled = self.config_on.isChecked()
        srv.config_url = self.config_url.text().strip()
        return srv

    def _fetch_config(self) -> None:
        """«Получить настройки сейчас»: сначала сохраняются изменения в окне (в т.ч. адрес), затем запрос."""
        if not self._apply():
            return
        if self.app.start_remote_sync(manual=True):
            self._msg("server", kde.MessageWidget.INFORMATION, tr("Выполняется…"))
        else:
            self._msg("server", kde.MessageWidget.ERROR, tr("Получение настроек с сервера выключено."))

    def remote_finished(self, ok: bool, text: str, reload: bool = False) -> None:
        """Итог обращения к серверу настроек (вызывает программа). reload — поля окна обновить."""
        if reload:
            self.cfg = self.app.cfg.copy()
            self._load()
        self.config_state.setText(getattr(self.app, "remote_state", "") or "—")
        if text:
            self._msg("server", kde.MessageWidget.POSITIVE if ok else kde.MessageWidget.ERROR, text)

    def _page_journal(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(kde.LARGE)
        self.j_filter = QtWidgets.QComboBox()
        self.j_filter.addItem(tr("Все события"), "")
        for key in EVENT_CATEGORIES:
            self.j_filter.addItem(category_title(key), key)
        self.j_filter.setAccessibleName(tr("Показывать"))
        self.j_filter.currentIndexChanged.connect(self._refresh_journal)
        v.addWidget(kde.hbox(self.j_filter,
                             kde.button(tr("Обновить"), "view-refresh", self._refresh_journal),
                             kde.button(tr("Экспортировать в CSV…"), "document-export", self._export_journal),
                             kde.button(tr("Очистить журнал…"), "edit-clear-history", self._clear_journal)))
        self.journal_stack = QtWidgets.QStackedWidget()
        self.journal = QtWidgets.QTableWidget(0, 3)
        self.journal.setHorizontalHeaderLabels([tr("Время"), tr("Категория"), tr("Событие")])
        self.journal.horizontalHeader().setStretchLastSection(True)
        self.journal.verticalHeader().setVisible(False)
        self.journal.setAlternatingRowColors(True)
        self.journal.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.journal.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.journal.cellDoubleClicked.connect(self._open_snapshot)
        frame = QtWidgets.QFrame()
        frame.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
        frame.setBackgroundRole(QtGui.QPalette.ColorRole.Base)
        frame.setAutoFillBackground(True)
        QtWidgets.QVBoxLayout(frame).addWidget(kde.PlaceholderMessage("view-history", tr("Событий нет")))
        self.journal_stack.addWidget(self.journal)
        self.journal_stack.addWidget(frame)
        v.addWidget(self.journal_stack, 1)
        v.addWidget(kde.explanation(tr("Показаны последние 2000 событий. Двойной щелчок по событию со значком "
                                       "снимка открывает снимок с камеры.")))
        self._journal_events = []
        return w

    def _page_general(self) -> QtWidgets.QWidget:
        w, f = _form_page()
        kde.add_section(f, tr("Интерфейс"), first=True)
        self.language = QtWidgets.QComboBox()
        for key, title in (("system", tr("Как в системе")), ("ru", "Русский"), ("en", "English")):
            self.language.addItem(title, key)
        self.tray_mode = QtWidgets.QComboBox()
        self.tray_mode.addItem(tr("Только когда требуется внимание"), "attention")
        self.tray_mode.addItem(tr("Всегда"), "always")
        self.tray_color = QtWidgets.QComboBox()
        for key, title in (("auto", tr("Автоматически")), ("light", tr("Белые (для тёмной темы)")),
                           ("dark", tr("Чёрные (для светлой темы)"))):
            self.tray_color.addItem(title, key)
        self.autostart = QtWidgets.QCheckBox(tr("Запускать при входе в систему"))
        from .. import __version__
        from ..qt import QT_API, QtCore as _QtCore
        self.version_label = kde.value_label(tr("{version} (Qt {qt}, {api})", version=__version__,
                                                qt=_QtCore.qVersion(), api=QT_API))
        f.addRow(tr("Версия программы:"), self.version_label)
        f.addRow(tr("Язык:"), self.language)
        f.addRow(tr("Значок в системном лотке:"), self.tray_mode)
        kde.add_hint(f, tr("Требуется внимание: тревога, посторонний, пауза или ошибка. Окно программы всегда "
                           "можно открыть из меню приложений."))
        f.addRow(tr("Цвет значков:"), self.tray_color)
        f.addRow(tr("Запуск:"), self.autostart)

        kde.add_section(f, tr("Журнал событий"))
        self.retention = ispin(0, 3650, tr(" дн."))
        self.retention.setSpecialValueText(tr("Бессрочно"))
        f.addRow(tr("Хранить события:"), self.retention)
        return w

    def _page_camera(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        h = QtWidgets.QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(kde.LARGE * 2)
        left = QtWidgets.QWidget()
        f = kde.form()
        left_lay = QtWidgets.QVBoxLayout(left)
        left_lay.setContentsMargins(0, 0, 0, 0)
        left_lay.addLayout(f)
        left_lay.addStretch(1)
        self.cam_source = QtWidgets.QComboBox()
        self.cam_source.setEditable(True)
        for dev in sorted(glob.glob("/dev/video*")):
            self.cam_source.addItem(dev)
        self.cam_backend = QtWidgets.QComboBox()
        for key, title in (("auto", tr("Автоматически")), ("v4l2", "V4L2"), ("gstreamer", "GStreamer"),
                           ("ffmpeg", "FFmpeg")):
            self.cam_backend.addItem(title, key)
        self.cam_w = ispin(160, 3840)
        self.cam_h = ispin(120, 2160)
        self.cam_w.setAccessibleName(tr("Ширина"))
        self.cam_h.setAccessibleName(tr("Высота"))
        self.cam_fps = ispin(1, 60, tr(" кадр/с"))
        self.cam_rotate = QtWidgets.QComboBox()
        for r in (0, 90, 180, 270):
            self.cam_rotate.addItem(f"{r}°", r)
        self.cam_mirror = QtWidgets.QCheckBox(tr("Отражать по горизонтали"))
        f.addRow(tr("Источник:"), self.cam_source)
        kde.add_hint(f, tr("Номер камеры, устройство или конвейер GStreamer (для MIPI-камеры)."))
        f.addRow(tr("Способ захвата:"), self.cam_backend)
        f.addRow(tr("Разрешение:"), kde.hbox(self.cam_w, "×", self.cam_h))
        f.addRow(tr("Частота кадров:"), self.cam_fps)
        f.addRow(tr("Поворот:"), self.cam_rotate)
        f.addRow("", self.cam_mirror)
        kde.add_hint(f, tr("Изменения камеры вступают в силу после нажатия «Применить»."))
        h.addWidget(left, 0)
        right = QtWidgets.QVBoxLayout()
        right.setSpacing(kde.SMALL)
        self.preview = FrameView()
        right.addWidget(self.preview, 1)
        self.preview_info = kde.explanation("")
        self.preview_info.setMaximumWidth(16777215)
        right.addWidget(self.preview_info)
        h.addLayout(right, 1)
        return w

    def _page_performance(self) -> QtWidgets.QWidget:
        w, f = _form_page()
        kde.add_hint(f, tr("Поиск и распознавание лиц и оценка взгляда выполняются на нейроускорителе, чтобы "
                           "не занимать процессор другим программам."))
        kde.add_section(f, tr("Нейросети"))
        self.accel = QtWidgets.QComboBox()
        for key, title in (("auto", tr("Автоматически")), ("npu", tr("Встроенный NPU RK3588")),
                           ("dxm1m", tr("DEEPX DX-M1M")), ("cpu", tr("Процессор"))):
            self.accel.addItem(title, key)
        self.dx_offload = QtWidgets.QCheckBox(tr("Переносить работу на DX-M1M, когда встроенный NPU загружен"))
        self.dx_offload_load = ispin(10, 95, " %")
        self.accel.currentIndexChanged.connect(self._accel_changed)
        self.dx_offload.toggled.connect(self._accel_changed)
        self.npu_core = QtWidgets.QComboBox()
        for key, title in (("auto", tr("Автоматически")), ("0", tr("Ядро 0")), ("1", tr("Ядро 1")),
                           ("2", tr("Ядро 2"))):
            self.npu_core.addItem(title, key)
        self.use_mp = QtWidgets.QCheckBox(tr("Точно оценивать взгляд по радужке"))
        f.addRow(tr("Выполнять на:"), self.accel)
        kde.add_hint(f, tr("Автоматически: встроенный NPU, а если другие программы загрузят его выше порога — "
                           "DX-M1M. Без ускорителей — процессор."))
        f.addRow("", self.dx_offload)
        f.addRow(tr("Порог загрузки встроенного NPU:"), self.dx_offload_load)
        f.addRow(tr("Ядро встроенного NPU:"), self.npu_core)
        f.addRow("", self.use_mp)

        kde.add_section(f, tr("Частота анализа"))
        self.fps = dspin(0.5, 30, 0.5, 1, tr(" кадр/с"))
        self.idle_fps = dspin(0.2, 30, 0.2, 1, tr(" кадр/с"))
        self.gaze_fps = dspin(0.5, 30, 0.5, 1, tr(" раз/с"))
        self.full_scan = dspin(0.2, 10, 0.1, 1, tr(" с"))
        f.addRow(tr("Перед экраном есть люди:"), self.fps)
        f.addRow(tr("Перед экраном никого нет:"), self.idle_fps)
        f.addRow(tr("Оценка взгляда без тревоги:"), self.gaze_fps)
        kde.add_hint(f, tr("Когда показана рамка — на каждом кадре, чтобы она сразу исчезала."))
        f.addRow(tr("Просматривать весь кадр каждые:"), self.full_scan)
        kde.add_hint(f, tr("Между полными просмотрами лицо ищется только рядом с уже найденными лицами."))

        kde.add_section(f, tr("Процессор"))
        self.detect_width = QtWidgets.QComboBox()
        for wv in (240, 320, 480, 640):
            self.detect_width.addItem(f"{wv} px", wv)
        self.cpu_cores = QtWidgets.QLineEdit()
        self.cpu_cores.setPlaceholderText(tr("Все ядра"))
        self.nice = ispin(0, 19)
        f.addRow(tr("Ширина кадра для поиска лиц:"), self.detect_width)
        f.addRow(tr("Ядра процессора:"), self.cpu_cores)
        kde.add_hint(f, tr("auto — только энергоэффективные ядра (на RK3588 — A55, cpu0–3); номера через запятую "
                           "или диапазон, например 0-3."))
        f.addRow(tr("Приоритет (nice):"), self.nice)
        kde.add_hint(f, tr("Ядра и приоритет применяются после перезапуска программы."))
        return w

    def _page_diag(self) -> QtWidgets.QWidget:
        self.diag = DiagnosticsTab(self.app)
        return self.diag

    def _page_account(self) -> QtWidgets.QWidget:
        w, f = _form_page()
        self.acc_label = kde.value_label()
        f.addRow(tr("Имя администратора:"), self.acc_label)
        f.addRow("", kde.hbox(kde.button(tr("Сменить имя и пароль…"), "document-edit", self._change_password)))
        kde.add_hint(f, tr("Имя и пароль нужны, чтобы открыть это окно, приостановить контроль и завершить работу "
                           "программы. Пароль хранится в виде хеша PBKDF2-SHA256."))
        return w

    # ======================================================== загрузка / сохранение
    def _load(self) -> None:
        c = self.cfg
        self.language.setCurrentIndex(max(0, self.language.findData(c.general.language)))
        self.tray_color.setCurrentIndex(max(0, self.tray_color.findData(c.general.tray_icon_color)))
        self.tray_mode.setCurrentIndex(max(0, self.tray_mode.findData(c.general.tray_icon)))
        self.autostart.setChecked(c.general.autostart)
        self.retention.setValue(c.general.log_retention_days)
        p = c.processing
        self.fps.setValue(p.fps)
        self.idle_fps.setValue(p.idle_fps)
        idx = self.detect_width.findData(p.detect_width)
        if idx < 0:
            self.detect_width.addItem(f"{p.detect_width} px", p.detect_width)
            idx = self.detect_width.count() - 1
        self.detect_width.setCurrentIndex(idx)
        self.cpu_cores.setText(p.cpu_cores)
        self.nice.setValue(p.nice)
        self.use_mp.setChecked(p.precise_gaze)
        self.full_scan.setValue(p.full_scan_interval_s)
        self.accel.setCurrentIndex(max(0, self.accel.findData(p.accelerator)))
        self.npu_core.setCurrentIndex(max(0, self.npu_core.findData(str(p.npu_core))))
        self.dx_offload.setChecked(p.dx_offload)
        self.dx_offload_load.setValue(int(p.dx_offload_load))
        self._accel_changed()
        self.gaze_fps.setValue(p.gaze_fps)
        self.rec_thr.setValue(p.recognition_threshold)
        self.det_thr.setValue(p.detect_threshold)
        self.min_face.setValue(p.min_face_size)
        self.rec_interval.setValue(p.recognize_interval_s)

        cam = c.camera
        self.cam_source.setCurrentText(cam.source)
        self.cam_backend.setCurrentIndex(max(0, self.cam_backend.findData(cam.backend)))
        self.cam_w.setValue(cam.width)
        self.cam_h.setValue(cam.height)
        self.cam_fps.setValue(cam.fps)
        self.cam_rotate.setCurrentIndex(max(0, self.cam_rotate.findData(cam.rotate)))
        self.cam_mirror.setChecked(cam.mirror)

        self.leave_debounce.setValue(c.presence.leave_debounce_s)
        self.lock_abs.setChecked(c.presence.lock_on_absence)
        self.abs_timeout.setValue(c.presence.absence_timeout_s)
        self.lock_unauth.setChecked(c.authorized.lock_if_no_authorized)
        self.unauth_timeout.setValue(c.authorized.timeout_s)
        self.lock_stranger.setChecked(c.stranger.lock_on_stranger)
        self.stranger_confirm.setValue(c.stranger.confirm_s)
        for box in (self.lock_abs, self.lock_unauth, self.lock_stranger):
            box.toggled.emit(box.isChecked())
        self.lock_method.setCurrentIndex(max(0, self.lock_method.findData(c.lock.method)))
        self.lock_cmd.setText(c.lock.custom_command)
        self.lock_cmd.setEnabled(c.lock.method == "custom")
        self.relock.setValue(c.lock.relock_interval_s)

        g = c.gaze
        self.gaze_on.setChecked(g.enabled)
        self.t1.setValue(g.t1_s)
        self.t2.setValue(g.t2_s)
        self.t3.setValue(g.t3_s)
        self.t4.setValue(g.t4_s)
        self.ret_debounce.setValue(g.return_debounce_s)
        self.lost_away.setChecked(g.face_lost_is_away)
        self.closed_away.setChecked(g.eyes_closed_is_away)
        self.zone_margin.setValue(g.zone_margin)
        self.eye_gain.setValue(g.eye_gain)
        self.reload_monitors()
        self.border_w.setValue(g.border_width)
        self.border_color.set_color(g.border_color)
        self.blink_ms.setValue(g.blink_interval_ms)
        self._reload_sounds(g.sound)
        self.sound_repeat.setValue(g.sound_repeat_s)
        self.volume.setValue(g.volume)

        e = c.email
        self.smtp_host.setText(e.smtp_host)
        self.smtp_port.setValue(e.smtp_port)
        self.smtp_sec.setCurrentIndex(max(0, self.smtp_sec.findData(e.security)))
        self.smtp_user.setText(e.username)
        self.smtp_pass.setText(e.password)
        self.smtp_from.setText(e.sender)
        self.smtp_to.setText(e.recipients)
        self.smtp_prefix.setText(e.subject_prefix)
        self.attach_snap.setChecked(e.attach_snapshot)
        for key, boxes in self.routes.items():
            route = c.notify.routes[key]
            boxes["email"].setChecked(route.email)
            boxes["log"].setChecked(route.log)
            boxes["digest"].setChecked(route.digest)
            boxes["server"].setChecked(route.server)
        self.save_snaps.setChecked(c.notify.save_snapshots)
        self.server_on.setChecked(c.server.enabled)
        self.server_url.setText(c.server.url)
        self.server_analyzer.setText(c.server.analyzer_id)
        self.server_camera.setText(c.server.camera_id)
        self.config_on.setChecked(c.server.config_enabled)
        self.config_url.setText(c.server.config_url)
        self._server_toggled()
        s = c.schedule
        self.sched_mode.setCurrentIndex(max(0, self.sched_mode.findData(s.mode)))
        self.sched_interval.setValue(s.interval_min)
        self.sched_times.setText(s.daily_times)
        self.sched_empty.setChecked(s.send_empty)
        self._sched_mode_changed()
        self.acc_label.setText(c.auth.username)
        self._user_modes = {k: dict(v) for k, v in c.modes.items()}
        self._mode_key = c.general.control_mode
        self._reload_modes()
        for attr in MODE_WIDGETS.values():
            w = getattr(self, attr)
            (w.toggled if isinstance(w, QtWidgets.QCheckBox) else w.valueChanged).connect(self._mode_refresh)
        self._reload_faces()
        self._gaze_toggled(g.enabled)
        self._update_t4()

    def _accel_changed(self, *_):
        """Перенос на DX-M1M и порог имеют смысл только в режиме «Автоматически»;
        ядро NPU — только когда может использоваться встроенный NPU."""
        acc = self.accel.currentData()
        self.dx_offload.setEnabled(acc == "auto")
        self.dx_offload_load.setEnabled(acc == "auto" and self.dx_offload.isChecked())
        self.npu_core.setEnabled(acc in ("auto", "npu"))

    def _gaze_toggled(self, on: bool) -> None:
        for w in self._gaze_widgets:
            w.setEnabled(on)
        self._update_t4()

    def _sched_mode_changed(self, *_) -> None:
        daily = self.sched_mode.currentData() == "daily"
        self.sched_interval.setEnabled(not daily)
        self.sched_times.setEnabled(daily)

    def _collect(self) -> Config:
        c = self.cfg.copy()
        c.general.language = self.language.currentData()
        c.general.tray_icon_color = self.tray_color.currentData()
        c.general.tray_icon = self.tray_mode.currentData()
        c.general.autostart = self.autostart.isChecked()
        c.general.log_retention_days = self.retention.value()
        p = c.processing
        p.fps = self.fps.value()
        p.idle_fps = self.idle_fps.value()
        p.detect_width = int(self.detect_width.currentData())
        p.cpu_cores = self.cpu_cores.text().strip()
        p.nice = self.nice.value()
        p.precise_gaze = self.use_mp.isChecked()
        p.full_scan_interval_s = self.full_scan.value()
        p.accelerator = self.accel.currentData()
        p.npu_core = self.npu_core.currentData()
        p.dx_offload = self.dx_offload.isChecked()
        p.dx_offload_load = self.dx_offload_load.value()
        p.gaze_fps = self.gaze_fps.value()
        p.recognition_threshold = self.rec_thr.value()
        p.detect_threshold = self.det_thr.value()
        p.min_face_size = self.min_face.value()
        p.recognize_interval_s = self.rec_interval.value()
        cam = c.camera
        cam.source = self.cam_source.currentText().strip() or "0"
        cam.backend = self.cam_backend.currentData()
        cam.width, cam.height, cam.fps = self.cam_w.value(), self.cam_h.value(), self.cam_fps.value()
        cam.rotate = int(self.cam_rotate.currentData())
        cam.mirror = self.cam_mirror.isChecked()
        c.presence.leave_debounce_s = self.leave_debounce.value()
        c.presence.lock_on_absence = self.lock_abs.isChecked()
        c.presence.absence_timeout_s = self.abs_timeout.value()
        c.authorized.lock_if_no_authorized = self.lock_unauth.isChecked()
        c.authorized.timeout_s = self.unauth_timeout.value()
        c.stranger.lock_on_stranger = self.lock_stranger.isChecked()
        c.stranger.confirm_s = self.stranger_confirm.value()
        c.lock.method = self.lock_method.currentData()
        c.lock.custom_command = self.lock_cmd.text().strip()
        c.lock.relock_interval_s = self.relock.value()
        g = c.gaze
        g.enabled = self.gaze_on.isChecked()
        g.t1_s, g.t2_s, g.t3_s = self.t1.value(), self.t2.value(), self.t3.value()
        g.t4_s = self.t4.value()
        g.return_debounce_s = self.ret_debounce.value()
        g.face_lost_is_away = self.lost_away.isChecked()
        g.eyes_closed_is_away = self.closed_away.isChecked()
        g.monitors = copy.deepcopy(self._mon)
        g.zone_margin = self.zone_margin.value()
        g.eye_gain = self.eye_gain.value()
        g.calibrated = g.calibrated or any(m.calibrated for m in g.monitors.values())
        g.border_width = self.border_w.value()
        g.border_color = self.border_color.color()
        g.blink_interval_ms = self.blink_ms.value()
        g.sound = self.sound.currentData() or "builtin:beep"
        g.sound_repeat_s = self.sound_repeat.value()
        g.volume = self.volume.value()
        e = c.email
        e.smtp_host = self.smtp_host.text().strip()
        e.smtp_port = self.smtp_port.value()
        e.security = self.smtp_sec.currentData()
        e.username = self.smtp_user.text().strip()
        e.password = self.smtp_pass.text()
        e.sender = self.smtp_from.text().strip()
        e.recipients = self.smtp_to.text().strip()
        e.subject_prefix = self.smtp_prefix.text()
        e.attach_snapshot = self.attach_snap.isChecked()
        for key, boxes in self.routes.items():
            r = c.notify.routes[key]
            r.email, r.log, r.digest, r.server = (boxes[k].isChecked() for k in ("email", "log", "digest", "server"))
        c.notify.save_snapshots = self.save_snaps.isChecked()
        c.general.control_mode = self._mode_key
        c.modes = {k: dict(v) for k, v in self._user_modes.items()}
        c.server.enabled = self.server_on.isChecked()
        c.server.url = self.server_url.text().strip()
        c.server.analyzer_id = self.server_analyzer.text().strip()
        c.server.camera_id = self.server_camera.text().strip()
        c.server.config_enabled = self.config_on.isChecked()
        c.server.config_url = self.config_url.text().strip()
        s = c.schedule
        s.mode = self.sched_mode.currentData()
        s.interval_min = self.sched_interval.value()
        s.daily_times = self.sched_times.text().strip()
        s.send_empty = self.sched_empty.isChecked()
        c.validate()
        return c

    def _validate(self, c: Config) -> bool:
        """Ошибки — на странице, где их исправлять; окно не закрывается, пока они есть."""
        for page in ("notify", "lock", "mail", "server"):
            if self.pages[page].message.kind == kde.MessageWidget.ERROR:
                self.pages[page].message.hide()
        problem = None
        if c.schedule.mode == "daily":
            try:
                if not mailer_mod.parse_times(c.schedule.daily_times):
                    problem = ("notify", tr("Укажите время отчёта, например 09:00, 18:00."))
            except ValueError as exc:
                problem = ("notify", str(exc))
        if problem is None and c.server.enabled and not c.server.url.lower().startswith(("http://", "https://")):
            problem = ("server", tr("Укажите адрес сервера, например http://192.168.52.172:9996/bsai/core/analyzer/event."))
        if problem is None and c.server.config_enabled:
            from .. import remote_config
            if not remote_config.config_base(c.server):
                problem = ("server", tr("Укажите адрес сервера настроек (или сервера событий), например "
                                        "http://192.168.52.172:9996."))
        if problem is None and (c.server.enabled or c.server.config_enabled):
            from ..server import valid_analyzer_id
            if not valid_analyzer_id(c.server.analyzer_id):
                problem = ("server", tr("Идентификатор устройства — только латинские буквы, цифры и знаки . _ : @ - "
                                        "(он передаётся в заголовке запроса Analyzer-Id)."))
        if problem is None and c.lock.method == "custom" and not c.lock.custom_command:
            problem = ("lock", tr("Укажите команду блокировки или выберите способ «Автоматически»."))
        if problem is not None:
            self.show_page(problem[0])
            self._msg(problem[0], kde.MessageWidget.ERROR, problem[1])
            return False
        uses_mail = any(r.email or r.digest for r in c.notify.routes.values())
        if uses_mail and not mailer_mod.is_configured(c.email):
            self._msg("mail", kde.MessageWidget.WARNING,
                      tr("Письма не отправляются: не указан почтовый сервер или получатели. До настройки "
                         "события для отчёта накапливаются в журнале."),
                      [(tr("Перейти к настройке"), "go-next", lambda: self.show_page("mail"))])
            self._msg("notify", kde.MessageWidget.WARNING,
                      tr("Почта не настроена — письма не отправляются."),
                      [(tr("Настроить почту"), "mail-message", lambda: self.show_page("mail"))])
        else:
            for page in ("mail", "notify"):
                if self.pages[page].message.kind == kde.MessageWidget.WARNING:
                    self.pages[page].message.hide()
        return True

    def _apply(self) -> bool:
        c = self._collect()
        if not self._validate(c):
            return False
        lang_changed = c.general.language != self.cfg.general.language
        self.cfg = c
        self.app.apply_config(c)
        if lang_changed:
            # окно пересоздаётся на новом языке, открытая страница сохраняется
            QtCore.QTimer.singleShot(0, lambda k=self.current_page(): self.app.reopen_settings(k))
        return True

    def _ok(self) -> None:
        if self._apply():
            self.accept()

    def done(self, r):  # noqa: D401
        QtCore.QSettings(APP_ID, "window").setValue("settings/geometry", self.saveGeometry())
        self._timer.stop()
        self.diag.stop()
        self.app.engine.preview_enabled = False
        self.app.sound.stop()
        self.app.refresh_gaze_outputs()
        if self._help is not None:
            self._help.close()
        super().done(r)

    # ============================================================ вспомогательное
    def show_help(self) -> None:
        """Справка по текущей странице (кнопка «Справка» и F1)."""
        if self._help is None:
            self._help = HelpWindow(self)
        self._help.show_section(PAGE_TITLES[self.current_page()])
        self._help.show()
        self._help.raise_()
        self._help.activateWindow()

    def _update_t4(self, *_) -> None:
        on = self.routes["gaze"]["email"].isChecked() and self.gaze_on.isChecked()
        self.t4.setEnabled(on)
        self.t4_label.setEnabled(on)
        self.t4_hint.setText(tr("Чтобы отправлять письмо, отметьте «Сразу на почту» для контроля взгляда на "
                                "странице «Уведомления»."))
        self.t4_hint.setVisible(self.gaze_on.isChecked() and not self.routes["gaze"]["email"].isChecked())

    def _tick(self) -> None:
        eng = self.app.engine
        st = eng.status
        cur = self.current_page()
        if cur == "status":
            self._refresh_status(st)
        elif cur == "camera":
            self.preview.show_frame(eng.get_preview())
            if st.state == "paused":
                self.preview_info.setText(tr("Контроль на паузе — кадры не анализируются"))
            else:
                self.preview_info.setText(tr("Анализ {fps:.1f} кадр/с · нейросети: {acc} · лиц: {faces} · "
                                             "оценка взгляда: {gaze}", fps=st.fps, acc=st.accelerator or "—",
                                             faces=st.faces, gaze=st.gaze_method or "—"))
        elif cur == "monitors":
            lg = eng.latest_gaze()
            if lg is not None:
                s = lg[1]
                backend = getattr(eng, "active_backend", "")
                zones = [z.for_backend(backend) for z in self._preview_zones()]
                looked = mon.classify_sample(zones, s, self.zone_margin.value())
                # углы — в системе выбранного монитора (у его зоны может быть своя модель глаза)
                sel = next((z for z in zones if z.key == self._selected_monitor()), None)
                yaw, pitch = sel.angles(s) if sel is not None else (s.yaw, s.pitch)
                if looked is None:
                    where = tr("мимо мониторов")
                elif looked.enabled:
                    where = tr("на мониторе {name}", name=looked.label) if looked.label else tr("на экране")
                else:
                    where = tr("на исключённом мониторе {name}", name=looked.label)
                self.gaze_live.setText(
                    tr("по горизонтали {yaw:+.1f}°, по вертикали {pitch:+.1f}° — {where}{closed}",
                       yaw=yaw, pitch=pitch, where=where,
                       closed=tr(" (глаза закрыты)") if s.eyes_closed else ""))
        elif cur == "notify" and self.app.scheduler.next_run:
            self.sched_next.setText(self.app.scheduler.next_run.strftime("%Y-%m-%d %H:%M"))
        elif cur == "server":
            self.server_state.setText(self._server_text())
            self.config_state.setText(getattr(self.app, "remote_state", "") or "—")
            srv = getattr(self.app, "server", None)
            self.server_clear_btn.setEnabled(bool(srv and srv.queued))

    def _refresh_status(self, st) -> None:
        M = kde.MessageWidget
        fix = []
        if st.state == "error":
            kind, text = M.ERROR, tr("Контроль не работает: {msg}", msg=st.message)
            fix = [(tr("Открыть диагностику"), "utilities-system-monitor", lambda: self.show_page("diag"))]
        elif st.state == "camera_error":
            kind, text = M.ERROR, tr("Камера не работает: {msg}", msg=st.message)
            fix = [(tr("Настроить камеру"), "camera-web", lambda: self.show_page("camera"))]
        elif st.state == "starting":
            kind, text = M.INFORMATION, tr("Запуск…")
        elif st.state == "paused":
            kind, text = M.WARNING, tr("Контроль приостановлен ещё на {n} мин.", n=int(st.paused_until // 60) + 1)
            fix = [(tr("Возобновить"), "media-playback-start", self._resume)]
        elif self.cfg.gaze.enabled and st.gaze_suspended:
            kind, text = M.WARNING, tr("Контроль взгляда приостановлен: нужна калибровка мониторов.")
            fix = [(tr("Калибровать…"), "crosshairs", lambda: self._calibrate(None))]
        elif self.cfg.server.enabled and getattr(getattr(self.app, "server", None), "last_error", ""):
            srv = self.app.server
            kind, text = M.WARNING, tr("Сервер событий недоступен: {err}. Событий в очереди: {n}.",
                                       err=srv.last_error, n=srv.queued)
            fix = [(tr("Открыть настройки сервера"), "network-server", lambda: self.show_page("server"))]
            if srv.queued:
                fix.insert(0, (tr("Очистить очередь…"), "edit-clear-history", self._clear_server_queue))
        elif not self.app.db.persons():
            kind, text = M.WARNING, tr("Нет авторизованных лиц — работает только блокировка при отсутствии людей.")
            fix = [(tr("Добавить лицо…"), "list-add-user", self._face_add)]
        elif st.unknown:
            kind, text = M.ERROR, tr("Перед экраном посторонний.")
        elif st.gaze_stage > 0:
            kind, text = M.WARNING, tr("Взгляд не на экране: {stage}.", stage=stage_text(st.gaze_stage))
        else:
            kind, text = M.POSITIVE, tr("Контроль работает.")
        msg = self.state_msg
        if msg.isHidden() or msg.kind != kind or msg.text() != text:
            msg.show_message(kind, text, fix)
        paused = st.state == "paused"
        if paused:
            # во время паузы людей и взгляд не анализируем — последние данные «до паузы» вводили бы в заблуждение
            people = tr("не анализируется (пауза)")
        elif st.faces == 0:
            people = tr("никого нет")
        else:
            people = tr("лиц: {n}", n=st.faces)
            if st.authorized:
                people += "; " + tr("авторизованы: {names}", names=", ".join(st.authorized))
            if st.unknown:
                people += "; " + tr("посторонних: {n}", n=st.unknown)
        self.st_people.setText(people)
        if not self.cfg.gaze.enabled:
            gaze = tr("не контролируется")
        elif paused:
            gaze = tr("не анализируется (пауза)")
        elif st.gaze_suspended:
            gaze = tr("нужна калибровка мониторов")
        elif not st.authorized:
            gaze = "—"
        else:
            gaze = tr("на экране") if st.on_screen else tr("не на экране")
        self.st_gaze.setText(gaze)
        if paused:
            self.st_engine.setText(tr("остановлена на время паузы"))
        else:
            self.st_engine.setText(tr("{fps:.1f} кадр/с; нейросети: {acc}", fps=st.fps, acc=st.accelerator or "—"))
        self.pause_btn.setEnabled(st.state in ("running", "paused"))
        self.resume_btn.setEnabled(paused)

    # ------------------------------------------------------------ режимы контроля
    def _mode_values(self, key: str) -> dict:
        if key.startswith("user:"):
            return dict(self._user_modes.get(key[5:], {}))
        return modes_mod.mode_values(self.cfg, key)

    def _widget_mode_values(self) -> dict:
        out = {}
        for field, attr in MODE_WIDGETS.items():
            w = getattr(self, attr)
            out[field] = w.isChecked() if isinstance(w, QtWidgets.QCheckBox) else w.value()
        return out

    def _mode_matches(self, key: str) -> bool:
        want, cur = self._mode_values(key), self._widget_mode_values()
        if not want:
            return False
        for f, v in want.items():
            if f in cur and (bool(cur[f]) != bool(v) if isinstance(v, bool) else abs(float(cur[f]) - float(v)) > 1e-6):
                return False
        return True

    def _reload_modes(self) -> None:
        self.mode_combo.blockSignals(True)
        self.mode_combo.clear()
        tmp = self.cfg.copy()
        tmp.modes = self._user_modes
        for key, title, builtin in modes_mod.all_modes(tmp):
            self.mode_combo.addItem(tr(title) if builtin else title, key)
        idx = self.mode_combo.findData(self._mode_key)
        if idx < 0:
            self._mode_key = modes_mod.DEFAULT
            idx = self.mode_combo.findData(self._mode_key)
        self.mode_combo.setCurrentIndex(idx)
        self.mode_combo.blockSignals(False)
        self._mode_refresh()

    def _mode_refresh(self, *_) -> None:
        key = self._mode_key
        if key in modes_mod.BUILTIN:
            text = tr(modes_mod.BUILTIN[key][1])
        else:
            text = tr("Свой режим.")
        if not self._mode_matches(key):
            text += " " + tr("Настройки изменены вручную и отличаются от режима — после «Применить» действуют "
                             "изменённые значения.")
        self.mode_hint.setText(text)
        self.mode_del_btn.setEnabled(key.startswith("user:"))

    def _mode_chosen(self, *_) -> None:
        """Выбор режима: его значения — в элементы окна (вступят в силу после «Применить»)."""
        self._mode_key = self.mode_combo.currentData()
        values = self._mode_values(self._mode_key)
        for field in sorted(values, key=lambda f: (f not in ("gaze.t1_s", "gaze.t2_s", "gaze.t3_s"), f)):
            w = getattr(self, MODE_WIDGETS.get(field, ""), None)
            if w is None:
                continue
            if isinstance(w, QtWidgets.QCheckBox):
                w.setChecked(bool(values[field]))
            else:
                w.setValue(float(values[field]))
        self._mode_refresh()

    def _mode_save(self) -> None:
        current = self.mode_combo.currentText() if self._mode_key.startswith("user:") else ""
        name, ok = QtWidgets.QInputDialog.getText(self, tr("Сохранить как режим"), tr("Название режима:"),
                                                  text=current)
        name = name.strip() if ok else ""
        if not name:
            return
        builtin_titles = {tr(t).lower() for t, _, _ in modes_mod.BUILTIN.values()}
        if name.lower() in builtin_titles:
            self._msg("status", kde.MessageWidget.ERROR,
                      tr("Режим «{name}» встроенный — выберите другое название.", name=name))
            return
        self._user_modes[name] = self._widget_mode_values()
        self._mode_key = "user:" + name
        self._reload_modes()
        self._msg("status", kde.MessageWidget.POSITIVE,
                  tr("Режим «{name}» сохранён. Нажмите «Применить», чтобы он остался после закрытия окна.", name=name))

    def _mode_delete(self) -> None:
        if not self._mode_key.startswith("user:"):
            return
        name = self._mode_key[5:]
        if not kde.confirm(self, tr("Удалить режим"), tr("Удалить режим «{name}»?", name=name), tr("Удалить"),
                           "edit-delete", tr("Текущие значения настроек не изменятся.")):
            return
        self._user_modes.pop(name, None)
        self._mode_key = modes_mod.DEFAULT
        self._reload_modes()

    # ------------------------------------------------------------ сервер событий
    def _copy_example(self) -> None:
        from ..server import example_request

        QtWidgets.QApplication.clipboard().setText(example_request(self._collect().server))
        self._msg("server", kde.MessageWidget.POSITIVE,
                  tr("Пример запроса скопирован в буфер обмена (заголовки и тело JSON с текущими настройками)."))

    def _clear_server_queue(self) -> None:
        srv = getattr(self.app, "server", None)
        n = srv.queued if srv else 0
        if not n:
            return
        if not kde.confirm(self, tr("Очистить очередь"),
                           tr("Удалить из очереди {n} неотправленных событий?", n=n), tr("Очистить"),
                           "edit-clear-history",
                           tr("Эти события не будут отправлены на сервер. В журнале программы они останутся.")):
            return
        n = srv.clear()
        self.app.publish_system("server_queue_cleared",
                                tr("Очередь событий для сервера очищена администратором: удалено {n}", n=n))
        self._tick()

    def _pause(self, minutes: int) -> None:
        self.app.pause(minutes)
        self._tick()

    def _resume(self) -> None:
        self.app.resume()
        self._tick()

    def _quit(self) -> None:
        if kde.confirm(self, tr("Завершить работу программы"),
                       tr("Завершить работу программы?"),
                       tr("Завершить работу"), "application-exit",
                       tr("Экран перестанет блокироваться, а взгляд — контролироваться до следующего запуска."),
                       warning=True):
            self.app.quit_now()

    # ------------------------------------------------------------ мониторы
    def reload_monitors(self) -> None:
        """Мониторы и их зоны — из текущих настроек программы (после калибровки или изменения мониторов)."""
        sel = self._selected_monitor() if hasattr(self, "_mon") else None
        self._mon = copy.deepcopy(self.app.cfg.gaze.monitors)
        self._screens = list(self.app.monitors.screens)
        for scr in self._screens:
            self._mon.setdefault(scr.key, MonitorConfig(label=scr.label))
        self.monitor_list.blockSignals(True)
        self.monitor_list.clear()
        for scr in self._screens:
            item = QtWidgets.QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, scr.key)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            self.monitor_list.addItem(item)
        self.monitor_list.blockSignals(False)
        self._refresh_monitor_items()
        keys = [s.key for s in self._screens]
        row = keys.index(sel) if sel in keys else next((i for i, s in enumerate(self._screens) if s.primary), 0)
        if keys:
            self.monitor_list.setCurrentRow(row)
        self._monitor_selected()

    def _refresh_monitor_items(self) -> None:
        self.monitor_list.blockSignals(True)
        for i, scr in enumerate(self._screens):
            item = self.monitor_list.item(i)
            mc = self._mon[scr.key]
            if mon.calibration_valid(mc, scr):
                state = tr("откалиброван")
            elif len(self._screens) == 1:
                state = tr("зона по умолчанию, рекомендуется калибровка")
            else:
                state = tr("нужна калибровка") if mc.enabled else tr("не контролируется")
            primary = tr(", основной") if scr.primary else ""
            item.setText(f"{scr.label} ({scr.width} × {scr.height}{primary}) — {state}")
            item.setCheckState(Qt.CheckState.Checked if mc.enabled else Qt.CheckState.Unchecked)
        self.monitor_list.blockSignals(False)

    def _selected_monitor(self):
        item = self.monitor_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _monitor_toggled(self, item) -> None:
        key = item.data(Qt.ItemDataRole.UserRole)
        on = item.checkState() == Qt.CheckState.Checked
        if not on and not any(self._mon[s.key].enabled for s in self._screens if s.key != key):
            self._msg("monitors", kde.MessageWidget.WARNING,
                      tr("Хотя бы один монитор должен быть отмечен: иначе взгляд всегда будет «мимо экрана»."))
            on = True
        self._mon[key].enabled = on
        self._refresh_monitor_items()
        self._monitor_selected()

    def _monitor_selected(self) -> None:
        key = self._selected_monitor()
        widgets = (self.yaw_min, self.yaw_max, self.pitch_min, self.pitch_max)
        for spin in widgets:
            spin.setEnabled(key is not None)
        self.calib_one_btn.setEnabled(key is not None)
        self.reset_btn.setEnabled(key is not None)
        self.calib_all_btn.setEnabled(bool(self._screens))
        if key is None:
            self.calib_state.setText(tr("Мониторы не обнаружены — используется зона по умолчанию."))
            return
        mc = self._mon[key]
        for spin, value in zip(widgets, (mc.yaw_min, mc.yaw_max, mc.pitch_min, mc.pitch_max)):
            spin.blockSignals(True)
            spin.setValue(value)
            spin.blockSignals(False)
        scr = next(s for s in self._screens if s.key == key)
        if mon.calibration_valid(mc, scr):
            text = tr("Монитор откалиброван.")
        else:
            text = tr("Монитор не откалиброван — показана зона по умолчанию.")
        self.calib_state.setText(text)

    def _zone_edited(self) -> None:
        """Ручная правка зоны выбранного монитора (считается настроенной зоной)."""
        key = self._selected_monitor()
        if key is None:
            return
        mc = self._mon[key]
        scr = next(s for s in self._screens if s.key == key)
        new = (self.yaw_min.value(), self.yaw_max.value(), self.pitch_min.value(), self.pitch_max.value())
        if any(abs(a - b) > 0.05 for a, b in zip(new, (mc.yaw_min, mc.yaw_max, mc.pitch_min, mc.pitch_max))):
            mc.accel_zones = {}      # зона задана вручную — одна для всех ускорителей
        mc.yaw_min, mc.yaw_max = self.yaw_min.value(), self.yaw_max.value()
        mc.pitch_min, mc.pitch_max = self.pitch_min.value(), self.pitch_max.value()
        mc.calibrated, mc.width, mc.height = True, scr.width, scr.height
        self._refresh_monitor_items()

    def _preview_zones(self):
        tmp = self.cfg.copy()
        tmp.gaze.monitors = self._mon
        return mon.resolve(tmp, self._screens).zones

    def _calibrate(self, keys) -> None:
        if self.app.engine.status.state != "running":
            self.show_page("monitors")
            self._msg("monitors", kde.MessageWidget.ERROR,
                      tr("Калибровать нельзя: камера не работает или контроль приостановлен."),
                      [(tr("Открыть состояние"), "security-high", lambda: self.show_page("status"))])
            return
        if keys is None:
            keys = [s.key for s in self._screens if self._mon[s.key].enabled]
        self.hide()
        if not self.app.start_calibration(keys, on_done=self._calibrated_done, margin=self.zone_margin.value()):
            self.show()
            self._msg("monitors", kde.MessageWidget.ERROR, tr("Калибровка не выполнена: нет подходящих мониторов."))

    def _calibrated_done(self, results, error) -> None:
        self.show()
        self.raise_()
        self.show_page("monitors")
        if results is None:
            self._msg("monitors", kde.MessageWidget.ERROR, error or tr("Калибровка не выполнена."),
                      [(tr("Повторить"), "view-refresh", lambda: self._calibrate(None))])
            return
        for key, zone in results.items():
            scr = next(s for s in self._screens if s.key == key)
            mc = self._mon[key]
            mon.store_calibration(mc, zone)
            mc.calibrated, mc.width, mc.height, mc.label = True, scr.width, scr.height, scr.label
        self._refresh_monitor_items()
        self._monitor_selected()
        names = ", ".join(next(s.label for s in self._screens if s.key == k) for k in results)
        self._msg("monitors", kde.MessageWidget.POSITIVE,
                  tr("Откалиброваны мониторы: {names}. Нажмите «Применить», чтобы сохранить.", names=names))

    def _reset_zone(self) -> None:
        key = self._selected_monitor()
        if key is None:
            return
        d = Config().gaze
        mc = self._mon[key]
        mc.yaw_min, mc.yaw_max, mc.pitch_min, mc.pitch_max = d.zone_yaw_min, d.zone_yaw_max, d.zone_pitch_min, \
            d.zone_pitch_max
        mc.calibrated = False
        mc.accel_zones = {}
        mc.eye = []
        self._refresh_monitor_items()
        self._monitor_selected()

    def _preview_border(self, stage: int) -> None:
        self.app.overlay.configure(self.border_w.value(), self.border_color.color(), self.blink_ms.value())
        self.app.overlay.set_state(stage > 0, stage > 1)

    # ------------------------------------------------------------ звук
    def _reload_sounds(self, current: str) -> None:
        self.sound.clear()
        for sid, title in sound_mod.list_sounds():
            self.sound.addItem(title, sid)
        self.sound.setCurrentIndex(max(0, self.sound.findData(current)))
        self._sound_selected()

    def _sound_selected(self, *_) -> None:
        sid = self.sound.currentData() or ""
        self.sound_del_btn.setEnabled(bool(sid) and not sid.startswith("builtin:"))

    def _sound_play(self) -> None:
        self.app.sound.play_once(self.sound.currentData(), self.volume.value())

    def _sound_stop(self) -> None:
        self.app.sound.stop()

    def _sound_upload(self) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, tr("Добавить звук"), "",
                                                        tr("Звуковые файлы") + " (*.wav *.ogg *.oga *.mp3 *.flac)")
        if not path:
            return
        try:
            sid = sound_mod.import_sound(Path(path))
        except (OSError, ValueError) as exc:
            self._msg("alerts", kde.MessageWidget.ERROR, tr("Не удалось добавить звук: {err}", err=exc))
            return
        self._reload_sounds(sid)

    def _sound_delete(self) -> None:
        sid = self.sound.currentData()
        title = self.sound.currentText()
        if not kde.confirm(self, tr("Удалить звук"), tr("Удалить звук «{name}»?", name=title),
                           tr("Удалить"), "edit-delete"):
            return
        try:
            sound_mod.delete_sound(sid)
        except (OSError, ValueError) as exc:
            self._msg("alerts", kde.MessageWidget.ERROR, tr("Не удалось удалить звук: {err}", err=exc))
            return
        self._reload_sounds("builtin:beep")

    # ------------------------------------------------------------- лица
    def _reload_faces(self) -> None:
        self.faces.clear()
        for p in self.app.db.persons():
            item = QtWidgets.QListWidgetItem(tr("{name}\nобразцов: {n}", name=p.name, n=p.samples))
            item.setData(Qt.ItemDataRole.UserRole, p.id)
            photo = self.app.db.photo_path(p.id)
            item.setIcon(QtGui.QIcon(str(photo)) if photo.exists() else kde.icon("user-identity"))
            self.faces.addItem(item)
        self.faces_stack.setCurrentIndex(0 if self.faces.count() else 1)
        if self.faces.count() and self.faces.currentRow() < 0:
            self.faces.setCurrentRow(0)
        self._faces_selection()

    def _faces_selection(self) -> None:
        has = self.faces.currentItem() is not None
        for b in (self.face_more_btn, self.face_rename_btn, self.face_del_btn):
            b.setEnabled(has)

    def _selected_face(self):
        item = self.faces.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _face_add(self) -> None:
        if self.app.engine.detector is None:
            self.show_page("faces")
            self._msg("faces", kde.MessageWidget.ERROR,
                      tr("Модели распознавания лиц не загружены — добавить лицо нельзя."),
                      [(tr("Открыть диагностику"), "utilities-system-monitor", lambda: self.show_page("diag"))])
            return
        if run_dialog(EnrollDialog(self.app.engine, self.app.db, None, self)):
            self.app.publish_system("face_added", tr("В базу авторизованных лиц добавлено лицо"))
        self.app.engine.preview_enabled = True
        self._reload_faces()

    def _face_more(self) -> None:
        pid = self._selected_face()
        if pid and self.app.engine.detector is not None:
            run_dialog(EnrollDialog(self.app.engine, self.app.db, pid, self))
            self.app.engine.preview_enabled = True
            self._reload_faces()

    def _face_rename(self) -> None:
        pid = self._selected_face()
        person = self.app.db.get(pid) if pid else None
        if not person:
            return
        name, ok = QtWidgets.QInputDialog.getText(self, tr("Переименовать"), tr("Имя:"), text=person.name)
        if ok and name.strip():
            self.app.db.rename(pid, name)
            self._reload_faces()

    def _face_remove(self) -> None:
        pid = self._selected_face()
        person = self.app.db.get(pid) if pid else None
        if not person:
            return
        if kde.confirm(self, tr("Удалить лицо"), tr("Удалить «{name}» из авторизованных лиц?", name=person.name),
                       tr("Удалить"), "edit-delete",
                       tr("Образцы лица будут удалены. Чтобы вернуть лицо, его придётся снять заново.")):
            self.app.db.remove(pid)
            self.app.publish_system("face_removed",
                                    tr("Из базы авторизованных лиц удалено лицо «{name}»", name=person.name))
            self._reload_faces()

    # ------------------------------------------------------- проверки в фоне
    def _run_async(self, page: str, fn) -> None:
        self._msg(page, kde.MessageWidget.INFORMATION, tr("Выполняется…"))

        def worker():
            try:
                ok, text = fn()
            except Exception as exc:  # noqa: BLE001
                ok, text = False, str(exc)
            self._async_done.emit(page, ok, text)
        threading.Thread(target=worker, daemon=True).start()

    def _on_async_done(self, page: str, ok: bool, text: str) -> None:
        self._msg(page, kde.MessageWidget.POSITIVE if ok else kde.MessageWidget.ERROR, text)

    def _test_mail(self) -> None:
        cfg = self._collect().email
        if not mailer_mod.is_configured(cfg):
            self._msg("mail", kde.MessageWidget.ERROR, tr("Укажите почтовый сервер и получателей."))
            return

        def fn():
            from ..i18n import app_name

            msg = mailer_mod.build_message(cfg, tr("Тестовое письмо"),
                                           tr("Это тестовое письмо программы {app}.", app=app_name()) + "\n"
                                           + mailer_mod.host_info())
            mailer_mod.send_message(cfg, msg)
            return True, tr("Письмо отправлено. Проверьте почтовый ящик получателя.")
        self._run_async("mail", fn)

    def _digest_now(self) -> None:
        if self._apply():
            self._run_async("notify", lambda: self.app.scheduler.send_digest(force=True))

    def _server_text(self) -> str:
        srv = getattr(self.app, "server", None)
        if srv is None or not self.app.cfg.server.enabled:
            return tr("отправка выключена")
        text = tr("отправлено: {sent}; в очереди: {queued}", sent=srv.sent, queued=srv.queued)
        if srv.last_error:
            text += "; " + tr("сервер недоступен: {err}", err=srv.last_error)
        elif srv.last_ok:
            text += "; " + tr("последняя отправка: {t}", t=datetime.fromtimestamp(srv.last_ok).strftime("%H:%M:%S"))
        return text

    def _test_server(self) -> None:
        cfg = self._collect().server
        from ..server import valid_analyzer_id
        if not valid_analyzer_id(cfg.analyzer_id):
            self._msg("server", kde.MessageWidget.ERROR,
                      tr("Идентификатор устройства — только латинские буквы, цифры и знаки . _ : @ - "
                         "(он передаётся в заголовке запроса Analyzer-Id)."))
            return
        if not cfg.url.lower().startswith(("http://", "https://")):
            self._msg("server", kde.MessageWidget.ERROR,
                      tr("Укажите адрес сервера, например http://192.168.52.172:9996/bsai/core/analyzer/event."))
            return
        from ..server import ServerSender

        def fn():
            cfg.enabled = True
            ok, text = ServerSender(cfg).send_test()
            return ok, (tr("Сервер принял тестовое событие: {msg}", msg=text) if ok
                        else tr("Сервер не принял тестовое событие: {err}. Проверьте адрес и что сервер "
                                "доступен с этого компьютера.", err=text))
        self._run_async("server", fn)

    def _connect_server(self) -> None:
        """«Подключиться к серверу»: регистрация (POST …/analyzer/connect) с текущими значениями окна
        (даже если они ещё не применены)."""
        from .. import remote_config
        from ..server import describe_error, valid_analyzer_id

        srv = self._collect_server()
        if not valid_analyzer_id(srv.analyzer_id):
            self._msg("server", kde.MessageWidget.ERROR,
                      tr("Идентификатор устройства — только латинские буквы, цифры и знаки . _ : @ - "
                         "(он передаётся в заголовке запроса Analyzer-Id)."))
            return
        base = remote_config.base_of(srv.url)
        if not base:
            self._msg("server", kde.MessageWidget.ERROR,
                      tr("Укажите адрес сервера, например http://192.168.52.172:9996/bsai/core/analyzer/event."))
            return

        def fn():
            url = base + (srv.connect_path or remote_config.CONNECT_PATH)
            try:
                remote_config.register(srv, base)
            except Exception as exc:  # noqa: BLE001
                return False, tr("Сервер не принял регистрацию ({url}): {err}. Проверьте адрес и что сервер доступен "
                                 "с этого компьютера.", url=url, err=describe_error(exc))
            return True, tr("Регистрация на сервере выполнена: {url}, Analyzer-Id: {aid}, Analyzer-IP: {ip}",
                            url=url, aid=remote_config._analyzer_id(srv), ip=remote_config.local_ip(url) or "—")
        self._run_async("server", fn)

    def _test_lock(self) -> None:
        c = self._collect()
        if not kde.confirm(self, tr("Заблокировать экран"), tr("Заблокировать экран сейчас?"),
                           tr("Заблокировать"), "system-lock-screen",
                           tr("Чтобы продолжить работу, экран нужно будет разблокировать паролем пользователя.")):
            return
        from ..locker import ScreenLocker
        locker = ScreenLocker(c.lock.method, c.lock.custom_command)

        def fn():
            ok = locker.lock()
            return ok, (tr("Экран заблокирован — способ блокировки работает.") if ok else
                        tr("Ни одна команда блокировки не сработала. Выберите «Своя команда» и укажите "
                           "команду блокировки для этого рабочего стола."))
        self._run_async("lock", fn)

    # ------------------------------------------------------------ журнал
    def _refresh_journal(self) -> None:
        cat = self.j_filter.currentData() or None
        self._journal_events = self.app.store.query(limit=2000, category=cat)
        self.journal.setRowCount(len(self._journal_events))
        snap_icon = kde.icon("camera-photo", "image-x-generic")
        for r, ev in enumerate(self._journal_events):
            for c, text in enumerate((ev.time_str, ev.category_title, ev.message)):
                item = QtWidgets.QTableWidgetItem(text)
                if c == 2 and ev.snapshot_path:
                    item.setIcon(snap_icon)
                    item.setToolTip(tr("Двойной щелчок — открыть снимок"))
                self.journal.setItem(r, c, item)
        self.journal.resizeColumnsToContents()
        self.journal_stack.setCurrentIndex(0 if self._journal_events else 1)

    def _export_journal(self) -> None:
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, tr("Экспортировать журнал"), f"camai-{datetime.now():%Y%m%d-%H%M}.csv", "CSV (*.csv)")
        if path:
            cat = self.j_filter.currentData() or None
            try:
                Path(path).write_text(events_to_csv(self.app.store.query(limit=10 ** 9, category=cat)),
                                      encoding="utf-8-sig")
            except OSError as exc:
                self._msg("journal", kde.MessageWidget.ERROR,
                          tr("Не удалось сохранить файл: {err}. Выберите другую папку.", err=exc.strerror or exc))

    def _clear_journal(self) -> None:
        if kde.confirm(self, tr("Очистить журнал"), tr("Удалить все события из журнала?"),
                       tr("Удалить события"), "edit-clear-history",
                       tr("Снимки с камеры тоже будут удалены. Очистка журнала сама записывается в журнал.")):
            self.app.store.clear()
            self.app.publish_system("journal_cleared", tr("Журнал событий очищен администратором"))
            self._refresh_journal()

    def _open_snapshot(self, row: int, _col: int) -> None:
        if 0 <= row < len(self._journal_events):
            ev = self._journal_events[row]
            snap = ev.snapshot_path
            if snap and Path(snap).exists():
                dlg = QtWidgets.QDialog(self)
                dlg.setWindowTitle(tr("Снимок: {event}", event=ev.message))
                dlg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
                lay = QtWidgets.QVBoxLayout(dlg)
                lbl = QtWidgets.QLabel()
                lbl.setPixmap(QtGui.QPixmap(snap))
                lay.addWidget(lbl)
                lay.addWidget(kde.explanation(ev.time_str))
                box = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Close)
                box.rejected.connect(dlg.close)
                lay.addWidget(box)
                dlg.show()

    # ------------------------------------------------------------ учётная запись
    def _change_password(self) -> None:
        auth_copy = self.cfg.auth.__class__(**vars(self.cfg.auth))
        if run_dialog(SetCredentialsDialog(auth_copy, False, self)):
            self.cfg.auth = auth_copy
            self.app.cfg.auth = auth_copy
            self.app.save_config()
            self.acc_label.setText(auth_copy.username)
            self.app.publish_system("password_changed", tr("Учётные данные администратора изменены"))
            self._msg("account", kde.MessageWidget.POSITIVE, tr("Имя и пароль изменены."))
