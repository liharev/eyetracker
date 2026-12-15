"""Справка по настройкам (окно «Справка», всплывающие подсказки, F1 и кнопка «Справка»).

Каждый пункт: поле настроек (для значения по умолчанию и привязки к элементу окна),
подпись — точно как в окне программы (переводится через tr), описание на русском и английском.
Значение по умолчанию берётся из Config() автоматически, поэтому не расходится с программой.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass
class HelpItem:
    label: str                       # подпись в окне настроек (ключ tr)
    ru: str
    en: str
    setting: Optional[str] = None    # "раздел.поле" в Config; None — кнопка/действие/индикатор
    widget: Optional[str] = None     # имя атрибута элемента в SettingsDialog (для подсказки)
    unit: str = ""                   # единица измерения (ключ tr), например " с"
    values: Dict[str, str] = field(default_factory=dict)   # значение → подпись (ключ tr)
    suffix_ru: str = ""              # уточнение заголовка, если подписи совпадают (например, «Таймаут»)
    suffix_en: str = ""


H = HelpItem

# Что нового: (версия, ru, en) — от новой к старой. Первая запись обязана совпадать с номером версии
# программы (проверяет tests/test_help.py): справка обновляется с каждым выпуском.
RELEASES: List[Tuple[str, str, str]] = [
    ("1.11.1",
     "• События снова принимаются сервером BSAI: заголовок запроса Content-Type теперь «application/json» без "
     "«; charset=utf-8» — с этим параметром сервер не разбирал тело и отвечал «HTTP 400». Накопившиеся в "
     "очереди события уйдут после обновления.\n"
     "• В сообщении об ошибке сервера показывается его пояснение (например «Failed to parse analyzer event "
     "(errorCode 118)»), а не только код HTTP.\n"
     "• Настройки с сервера понимаются в его формате {\"configVersion\": N, \"config\": {…}}; пустой или "
     "отсутствующий «config» — изменений нет.",
     "• The BSAI server accepts events again: the Content-Type request header is now “application/json” without "
     "“; charset=utf-8” — with that parameter the server could not parse the body and answered “HTTP 400”. Events "
     "accumulated in the queue are sent after the update.\n"
     "• An error message from the server now shows its explanation (for example “Failed to parse analyzer event "
     "(errorCode 118)”), not only the HTTP code.\n"
     "• Settings from the server are understood in its format {\"configVersion\": N, \"config\": {…}}; an empty or "
     "missing “config” means no changes."),
    ("1.11.0",
     "• Получение настроек с сервера (страница «Сервер событий», «Получать настройки с сервера»): при запуске "
     "программы и по кнопке «Получить настройки сейчас». Принимаются все настраиваемые параметры, кроме имени и "
     "пароля администратора, базы лиц и калибровки мониторов; ответ проверяется целиком. При адресе http:// — "
     "красное предупреждение, что настройки идут без шифрования.\n"
     "• Регистрация на сервере (…/analyzer/connect) при запуске — и тогда, когда включена только отправка "
     "событий.\n"
     "• Кнопка «Подключиться к серверу» на странице «Сервер событий» — регистрация на сервере вручную.\n"
     "• Новые события CONFIG_APPLIED и CONFIG_REJECTED.\n"
     "• Во время паузы контроля в Настройках и трее не показываются устаревшие данные о людях, взгляде и "
     "скорости обработки; нейросети на паузе не работают.",
     "• Getting settings from the server (“Event Server” page, “Get settings from the server”): at program "
     "startup and with the “Get Settings Now” button. All configurable parameters are accepted except the "
     "administrator name and password, the face database and monitor calibration; the response is checked as a "
     "whole. With an http:// address a red warning says the settings travel unencrypted.\n"
     "• Registration on the server (…/analyzer/connect) at startup — also when only sending events is on.\n"
     "• “Connect to Server” button on the “Event Server” page — manual registration on the server.\n"
     "• New CONFIG_APPLIED and CONFIG_REJECTED events.\n"
     "• While monitoring is paused, Settings and the tray no longer show stale data about people, gaze and "
     "processing speed; neural networks do not run while paused."),
    ("1.10.1",
     "• Во время паузы контроля в Настройках и в трее больше не показываются последние данные «до паузы»: кто "
     "перед экраном, куда направлен взгляд и скорость обработки. Вместо них — «не анализируется (пауза)».\n"
     "• На время паузы нейросети не запускаются вовсе — процессор и NPU свободны для других программ; окно "
     "просмотра камеры показывает кадр без разметки лиц.",
     "• While monitoring is paused, Settings and the tray no longer show the last data from before the pause "
     "(who is in front of the screen, where the gaze is, processing speed); they show “not analysed (paused)”.\n"
     "• Neural networks do not run at all while paused, leaving the CPU and NPU to other programs; the camera "
     "preview shows the frame without face markup."),
    ("1.10.0",
     "• Режимы контроля на странице «Состояние»: «Комфортный», «Рабочий» (по умолчанию) и «Параноидальный», а "
     "также свои режимы — сохранить текущие значения и удалить свой режим.\n"
     "• Во время калибровки мониторов рамка и звуковой сигнал не включаются.\n"
     "• Сервер событий: очередь неотправленных событий можно очистить — на странице «Состояние» (в сообщении о "
     "недоступном сервере) и на странице «Сервер событий»; кнопка «Копировать пример запроса».\n"
     "• Страница «Рамка и звук» называется «Сигнализация»; в журнале событий взгляда больше не пишется "
     "«красная рамка» (цвет рамки настраивается).\n"
     "• Версия программы — на странице «Общие»; раздел «Что нового» в справке.",
     "• Monitoring modes on the “Status” page: “Comfortable”, “Working” (default) and “Paranoid”, plus your "
     "own modes — save the current values and delete your own mode.\n"
     "• The border and sound signal do not turn on during monitor calibration.\n"
     "• Event server: the queue of unsent events can be cleared — on the “Status” page (in the message about "
     "the unavailable server) and on the “Event Server” page; a “Copy Example Request” button.\n"
     "• The “Border & Sound” page is now called “Alerts”; gaze events in the log no longer say “red border” "
     "(the border color is configurable).\n"
     "• The program version is on the “General” page; a “What's New” section in the help."),
    ("1.9.2",
     "• Калибровка с движениями головы: движения засчитываются по своим отрезкам, отметки «Поворот ✓ Наклон ✓ "
     "Кивок ✓», точка одного цвета со сжимающимся кольцом.",
     "• Calibration with head movements: each movement is counted on its own segment, “Turn ✓ Tilt ✓ Nod ✓” "
     "marks, a single-color dot with a shrinking ring."),
    ("1.9.0",
     "• Контроль взгляда при наклоне и повороте головы: калибровка начинается с движений головой по образцу на "
     "экране, программа подбирает модель глаза для каждого ускорителя.",
     "• Gaze monitoring with head tilts and turns: calibration starts with head movements following an example "
     "on the screen; the program fits an eye model for each accelerator."),
]

# (название страницы окна — ключ tr, вступление ru, вступление en, пункты)
SECTIONS: List[Tuple[str, str, str, List[HelpItem]]] = [
    ("Состояние",
     "Что происходит сейчас: кто перед экраном, куда направлен взгляд, работает ли камера. Здесь же — "
     "приостановка контроля и завершение работы программы.",
     "What is happening now: who is in front of the screen, where the gaze is directed, whether the camera "
     "works. Monitoring can also be paused here and the program can be quit.",
     [
         H("Приостановить контроль",
           "Приостанавливает блокировку экрана и контроль взгляда на 5, 15, 30 или 60 минут — например, чтобы"
           " отойти от рабочего места, не блокируя экран. Приостановка записывается в журнал; по окончании "
           "времени контроль возобновляется сам.",
           "Pauses screen locking and gaze monitoring for 5, 15, 30 or 60 minutes — for example, to step away"
           " without locking the screen. The pause is recorded in the log; monitoring resumes automatically "
           "when the time is up."),
         H("Возобновить контроль",
           "Возобновляет контроль до окончания паузы.",
           "Resumes monitoring before the pause is over."),
         H("Режим:",
           "Режим контроля — насколько строго следить: времена срабатывания блокировок и рамки, допуск зоны "
           "взгляда и что считать взглядом мимо экрана. «Комфортный» — мягкие пороги, «Рабочий» — настройки "
           "по умолчанию, «Параноидальный» — строгие. Выбор режима подставляет его значения на страницы "
           "«Блокировка экрана», «Контроль взгляда» и «Мониторы»; они вступают в силу после «Применить». Какие "
           "правила включены, режим не меняет. Если после выбора режима изменить его параметры вручную, под "
           "списком появится пометка, что настройки отличаются от режима.",
           "The monitoring mode — how strictly to watch: lock and border times, the gaze zone tolerance and "
           "what counts as looking away. “Comfortable” — lenient thresholds, “Working” — the default settings, "
           "“Paranoid” — strict ones. Choosing a mode fills its values into the “Screen Locking”, “Gaze "
           "Monitoring” and “Monitors” pages; they take effect after “Apply”. The mode does not change which "
           "rules are enabled. If you change the mode's parameters by hand afterwards, a note below the list "
           "says the settings differ from the mode.",
           "general.control_mode", "mode_combo",
           values={"comfort": "Комфортный", "working": "Рабочий", "paranoid": "Параноидальный"}),
         H("Сохранить как режим…",
           "Сохраняет текущие значения параметров режима (в том числе изменённые вручную) как свой режим с "
           "выбранным названием. Свои режимы появляются в списке после встроенных.",
           "Saves the current values of the mode parameters (including ones changed by hand) as your own mode "
           "with the name you choose. Your modes appear in the list after the built-in ones."),
         H("Удалить режим…",
           "Удаляет выбранный свой режим (встроенные удалить нельзя). Текущие значения настроек не меняются, "
           "выбранным становится «Рабочий».",
           "Deletes the selected mode of your own (built-in ones cannot be deleted). The current setting values "
           "do not change; “Working” becomes selected."),
         H("Завершить работу программы…",
           "Останавливает программу: экран больше не блокируется, взгляд не контролируется до следующего "
           "запуска (при входе в систему, если включён автозапуск). Завершение записывается в журнал.",
           "Stops the program: the screen is no longer locked and the gaze is not monitored until the next "
           "start (at login, if autostart is on). Quitting is recorded in the log."),
     ]),
    ("Блокировка экрана",
     "Когда считать, что человек ушёл, и когда блокировать экран (события 1, 3, 4 и 5 журнала).",
     "When a person is considered gone and when to lock the screen (log events 1, 3, 4 and 5).",
     [
         H("Считать, что человек ушёл, через:",
           "Сколько секунд лицо должно отсутствовать, чтобы записать событие «перед экраном никого нет». "
           "Защищает от ложных событий при кратковременной потере лица (наклонился, отвернулся).",
           "How many seconds the face must be absent to record the “nobody in front of the screen” event. "
           "Prevents false events when the face is briefly lost (leaned, turned away).",
           "presence.leave_debounce_s", "leave_debounce", unit=" с"),
         H("Если перед экраном никого нет",
           "Если отмечено, экран блокируется, если перед камерой никого нет дольше заданного времени.",
           "When checked, the screen is locked if nobody is in front of the camera longer than the set time.",
           "presence.lock_on_absence", "lock_abs"),
         H("Через:",
           "Сколько секунд перед экраном никого не должно быть до блокировки.",
           "How many seconds nobody must be in front of the screen before locking.",
           "presence.absence_timeout_s", "abs_timeout", unit=" с", suffix_ru=" (никого нет)", suffix_en=" (nobody present)"),
         H("Если перед экраном нет авторизованного лица",
           "Если отмечено, экран блокируется, если среди лиц в кадре нет ни одного из базы (или лиц нет "
           "вообще) дольше заданного времени.",
           "When checked, the screen is locked if none of the faces in view is from the database (or there "
           "are no faces at all) longer than the set time.",
           "authorized.lock_if_no_authorized", "lock_unauth"),
         H("Через:",
           "Сколько секунд в кадре не должно быть авторизованного лица до блокировки.",
           "How many seconds there must be no authorized face in view before locking.",
           "authorized.timeout_s", "unauth_timeout", unit=" с", suffix_ru=" (нет авторизованного)", suffix_en=" (no authorized face)"),
         H("Если появилось постороннее лицо",
           "Если отмечено, экран блокируется, если в кадре появилось лицо не из базы, даже если рядом "
           "авторизованный пользователь (например, кто-то смотрит из-за плеча).",
           "When checked, the screen is locked when a face not from the database appears, even next to an "
           "authorized user (e.g. someone looking over the shoulder).",
           "stranger.lock_on_stranger", "lock_stranger"),
         H("Если виден дольше:",
           "Сколько секунд постороннее лицо должно быть видно до блокировки — защищает от ложных срабатываний"
           " (блики, кратковременные ошибки распознавания).",
           "How many seconds an unknown face must be visible before locking — prevents false alarms (glare, "
           "brief recognition errors).",
           "stranger.confirm_s", "stranger_confirm", unit=" с"),
         H("Способ:",
           "Как блокировать экран. «Автоматически» — подбирается команда для вашего рабочего стола (KDE, "
           "GNOME, Xfce и др.). «Своя команда» — если автоматика не сработала.",
           "How to lock the screen. “Automatic” — a command suitable for your desktop (KDE, GNOME, Xfce, "
           "etc.) is chosen. “Custom command” — if the automatic one does not work.",
           "lock.method", "lock_method", values={"auto": "Автоматически", "custom": "Своя команда"}),
         H("Команда:",
           "Своя команда блокировки, например «loginctl lock-session» (KDE) или «xflock4» (Xfce). "
           "Используется, если выбран метод «Своя команда».",
           "Custom lock command, e.g. “loginctl lock-session” (KDE) or “xflock4” (Xfce). Used when the "
           "“Custom command” method is selected.",
           "lock.custom_command", "lock_cmd"),
         H("Повторно блокировать через:",
           "Если после разблокировки условие блокировки всё ещё выполняется (например, посторонний остался), "
           "экран блокируется снова через это время. Работает, если рабочий стол сообщает состояние "
           "блокировки.",
           "If the lock condition still holds after unlocking (e.g. the stranger is still there), the screen "
           "is locked again after this time. Works if the desktop reports the lock state.",
           "lock.relock_interval_s", "relock", unit=" с"),
         H("Заблокировать экран для проверки…",
           "Немедленно заблокировать экран выбранным способом — для проверки.",
           "Lock the screen immediately using the selected method — for testing."),
     ]),
    ("Контроль взгляда",
     "Контроль того, что авторизованный пользователь смотрит на экран (событие 6 журнала). Все времена "
     "отсчитываются с момента, когда взгляд ушёл с экрана; когда взгляд возвращается, всё сбрасывается.",
     "Checking that the authorized user is looking at the screen (log event 6). All times are counted from "
     "the moment the gaze leaves the screen; everything is reset when the gaze returns.",
     [
         H("Следить, чтобы авторизованный пользователь смотрел на экран",
           "Включает контроль взгляда авторизованного пользователя.",
           "Enables gaze control of the authorized user.",
           "gaze.enabled", "gaze_on"),
         H("Показать рамку через:",
           "Через сколько секунд после ухода взгляда по краям экрана появляется рамка (толщина и цвет — на "
           "странице «Сигнализация»).",
           "How many seconds after the gaze leaves the screen a border appears around the screen edges "
           "(thickness and color are on the “Alerts” page).",
           "gaze.t1_s", "t1", unit=" с"),
         H("Мигать рамкой через:",
           "Через сколько секунд рамка начинает мигать. Не может быть меньше времени появления рамки.",
           "After how many seconds the border starts blinking. Cannot be less than the border time.",
           "gaze.t2_s", "t2", unit=" с"),
         H("Включить звуковой сигнал через:",
           "Через сколько секунд включается звуковой сигнал (рамка продолжает мигать). Не может быть меньше "
           "времени мигающей рамки.",
           "After how many seconds the sound alert starts (the frame keeps blinking). Cannot be less than the"
           " blinking frame time.",
           "gaze.t3_s", "t3", unit=" с"),
         H("Отправить письмо через:",
           "Через сколько секунд отправляется письмо о том, что взгляд не на экране (одно письмо за эпизод). "
           "Доступно, только если на странице «Уведомления» для события «6. Контроль взгляда» отмечено «Сразу"
           " на почту» и настроен почтовый сервер.",
           "After how many seconds an email about the gaze being off the screen is sent (one email per "
           "episode). Available only if “Email Now” is checked for the “6. Gaze control” event on the "
           "“Notifications” page and the mail server is configured.",
           "gaze.t4_s", "t4", unit=" с"),
         H("Считать, что взгляд вернулся, через:",
           "Сколько секунд взгляд должен быть на экране, чтобы предупреждения сбросились. Защищает от сброса "
           "из-за мимолётного взгляда.",
           "How many seconds the gaze must stay on the screen for the warnings to be reset. Prevents resets "
           "caused by a fleeting glance.",
           "gaze.return_debounce_s", "ret_debounce", unit=" с"),
         H("Лицо пропало из кадра (человек отвернулся)",
           "Если отмечено, если авторизованный пользователь отвернулся так, что лицо пропало из кадра, это "
           "считается отводом взгляда. Если не отмечено, контроль приостанавливается, пока лицо не вернётся.",
           "When checked, if the authorized user turns away so that the face disappears from view, it counts "
           "as looking away. When unchecked, the control pauses until the face returns.",
           "gaze.face_lost_is_away", "lost_away"),
         H("Глаза закрыты",
           "Если отмечено, долго закрытые глаза считаются отводом взгляда (например, задремал). Обычное "
           "моргание не влияет.",
           "When checked, eyes closed for a long time count as looking away (e.g. dozing off). Normal "
           "blinking has no effect.",
           "gaze.eyes_closed_is_away", "closed_away"),
     ]),
    ("Мониторы",
     "Мониторы, на которых контролируется взгляд, и зона взгляда каждого из них (калибровка).",
     "The monitors on which the gaze is monitored and the gaze zone of each (calibration).",
     [
         H("Мониторы для контроля взгляда",
           "Список подключённых мониторов. Отмеченные — мониторы, на которых контролируется взгляд: взгляд на"
           " любой из них считается «на экране», тревоги нет. Взгляд на монитор без отметки вызывает "
           "предупреждения (рамка, звук, письмо) так же, как взгляд мимо мониторов. Хотя бы один монитор "
           "должен быть отмечен. Программа сама следит за подключением, отключением и изменением мониторов и "
           "при каждом изменении предлагает калибровку. Если мониторов два и больше и какой-то отмеченный "
           "монитор не откалиброван, контроль взгляда приостанавливается до калибровки (без ложных тревог); "
           "это записывается в журнал. Мониторы различаются по разъёму, производителю, модели и серийному "
           "номеру; после смены разрешения калибровку нужно повторить.",
           "The list of connected monitors. Checked monitors are the ones where the gaze is monitored: "
           "looking at any of them counts as “on screen”, no alarm. Looking at an unchecked monitor triggers "
           "the warnings (frame, sound, email) just like looking past the monitors. At least one monitor must"
           " be checked. The program tracks monitors being connected, disconnected or changed and offers "
           "calibration after every change. With two or more monitors, if a checked monitor is not "
           "calibrated, gaze control is paused until calibration (no false alarms); this is recorded in the "
           "log. Monitors are identified by connector, manufacturer, model and serial number; calibration"
           " must be repeated after a resolution change.",
           "gaze.monitors", "monitor_list"),
         H("Калибровать все…",
           "Калибровка каждого отмеченного монитора по очереди. Сначала — около 20 секунд движений головой: "
           "на переносице фигуры — точка, а голова фигуры поворачивается, наклоняется к плечам и кивает вокруг "
           "неё; повторяйте движения, не сводя глаз с точки. По этим кадрам программа узнаёт, как ваши "
           "глаза поворачиваются, когда двигается голова, — тогда наклон или поворот головы при взгляде на "
           "экран не включает рамку. Затем на каждом мониторе появляются 5 точек (центр и углы), на которые "
           "нужно посмотреть, около 15 секунд на монитор. Выполняйте сидя в обычном рабочем положении; затем "
           "нажмите «Применить». Калибровка, предложенная программой после изменения "
           "мониторов, сохраняется сразу. Если установлена плата DX-M1M и включён перенос работы на неё, "
           "взгляд во время калибровки оценивается сразу на обоих ускорителях и для каждого сохраняется своя "
           "зона: DX-M1M считает в INT8, и его углы взгляда смещены на 2–3° относительно встроенного NPU. "
           "Ручная правка зоны действует на оба ускорителя.",
           "Calibrates each checked monitor in turn. First — about 20 seconds of head movements: a dot sits on "
           "the bridge of a figure's nose, and the figure's head turns, tilts to the shoulders and nods "
           "around it; repeat the movements without taking your eyes off the dot. From these frames the program "
           "learns how your eyes rotate when the head moves, so that tilting or turning the head while looking "
           "at the screen does not show the border. Then 5 dots (center and corners) appear on each monitor "
           "for you to look at, about 15 seconds per monitor. Do it sitting in your usual working position; "
           "then press “Apply”. Calibration offered by the program after a monitor change is saved immediately. If"
           " a DX-M1M board is installed and moving work to it is enabled, gaze is estimated on both "
           "accelerators at once during calibration and each gets its own zone: the DX-M1M computes in INT8 "
           "and its gaze angles are offset by 2–3° from the built-in NPU. A manual zone edit applies to both "
           "accelerators."),
         H("Калибровать выбранный…",
           "Калибровка только монитора, выбранного в списке (тоже с движениями головой в начале).",
           "Calibrates only the monitor selected in the list (also starting with head movements)."),
         H("Сбросить калибровку",
           "Возвращает выбранному монитору зону по умолчанию и снимает отметку «откалиброван».",
           "Returns the selected monitor to the default zone and clears its “calibrated” status."),
         H("По горизонтали:",
           "Зона взгляда выбранного монитора: левая граница в градусах (влево — отрицательные). Задаётся "
           "калибровкой; ручная правка тоже считается настройкой зоны.",
           "Gaze zone of the selected monitor: left boundary in degrees (left is negative). Set by "
           "calibration; editing it manually also counts as configuring the zone.",
           None, "yaw_min", unit="°", suffix_ru=" (от)", suffix_en=" (from)"),
         H("По горизонтали:",
           "Зона выбранного монитора: правая граница в градусах.",
           "Zone of the selected monitor: right boundary in degrees.",
           None, "yaw_max", unit="°", suffix_ru=" (до)", suffix_en=" (to)"),
         H("По вертикали:",
           "Зона выбранного монитора: нижняя граница в градусах. Камера над экраном, поэтому взгляд на экран "
           "— отрицательные углы.",
           "Zone of the selected monitor: lower boundary in degrees. The camera is above the screen, so "
           "looking at the screen means negative angles.",
           None, "pitch_min", unit="°", suffix_ru=" (от, вниз)", suffix_en=" (from, down)"),
         H("По вертикали:",
           "Зона выбранного монитора: верхняя граница в градусах.",
           "Zone of the selected monitor: upper boundary in degrees.",
           None, "pitch_max", unit="°", suffix_ru=" (до, вверх)", suffix_en=" (to, up)"),
         H("Допуск:",
           "Запас в градусах вокруг зон мониторов. Взгляд относится к ближайшему монитору в пределах допуска:"
           " больше допуск — меньше ложных предупреждений, но взгляд чуть мимо мониторов не будет замечен.",
           "Margin in degrees around the monitor zones. The gaze is assigned to the nearest monitor within "
           "the margin: a larger margin means fewer false warnings, but looking slightly past the monitors "
           "will not be noticed.",
           "gaze.zone_margin", "zone_margin", unit="°"),
         H("Коэффициент поворота глаз:",
           "Насколько смещение радужки переводится в поворот взгляда — только для мониторов, откалиброванных "
           "без движений головой (до версии 1.9). При калибровке с движениями головой коэффициент "
           "подбирается сам — отдельно по горизонтали и вертикали и для каждого ускорителя.",
           "How strongly the iris displacement translates into gaze rotation — only for monitors calibrated "
           "without head movements (before version 1.9). Calibration with head movements finds the factor "
           "itself — separately horizontally and vertically and for each accelerator.",
           "gaze.eye_gain", "eye_gain"),
         H("Сейчас:",
           "Текущие углы взгляда и монитор, на который он направлен (или «мимо мониторов») — удобно для "
           "проверки калибровки.",
           "Current gaze angles and the monitor it is directed at (or “past the monitors”) — handy for "
           "checking the calibration."),
     ]),
    ("Сигнализация",
     "Как программа предупреждает, что взгляд не на экране: рамка по краю всех мониторов и звуковой сигнал.",
     "How the program warns that the gaze is off the screen: a border around all monitors and a sound signal.",
     [
         H("Толщина:",
           "Толщина рамки по краям экрана.",
           "Thickness of the border around the screen edges.",
           "gaze.border_width", "border_w", unit=" px"),
         H("Цвет:",
           "Цвет рамки.",
           "Frame color.",
           "gaze.border_color", "border_color"),
         H("Период мигания:",
           "Скорость мигания рамки: время одного включения или выключения.",
           "Frame blinking speed: duration of one on or off phase.",
           "gaze.blink_interval_ms", "blink_ms", unit=" мс"),
         H("Сигнал:",
           "Звук, который проигрывается, когда взгляд долго не на экране: три встроенных или свой файл "
           "(кнопка «Загрузить…»; WAV, OGG, FLAC, MP3). ▶ — прослушать.",
           "The sound played when the gaze has been off the screen for a long time: three built-in ones or "
           "your own file (the “Upload…” button; WAV, OGG, FLAC, MP3). ▶ — listen.",
           "gaze.sound", "sound", values={"builtin:beep": "Короткий сигнал (3 гудка)", "builtin:chime": "Двухтональный звонок", "builtin:siren": "Сирена"}),
         H("Добавить звук…",
           "Добавить свой звуковой сигнал из файла WAV, OGG, MP3 или FLAC. Добавленный звук можно удалить "
           "кнопкой со значком корзины.",
           "Add your own sound signal from a WAV, OGG, MP3 or FLAC file. An added sound can be deleted with "
           "the trash can button."),
         H("Пауза между повторами:",
           "Пауза между повторениями сигнала, пока взгляд не вернётся.",
           "Pause between sound repetitions until the gaze returns.",
           "gaze.sound_repeat_s", "sound_repeat", unit=" с"),
         H("Громкость:",
           "Громкость сигнала, %.",
           "Sound volume, %.",
           "gaze.volume", "volume"),
     ]),
    ("Авторизованные лица",
     "Люди, которым разрешено работать за этим экраном. Пока список пуст, блокировка при отсутствии "
     "авторизованного лица, блокировка при постороннем и контроль взгляда не действуют (защита от блокировки "
     "самого себя).",
     "People allowed to work at this screen. While the list is empty, locking when no authorized face is "
     "present, locking on a stranger and gaze monitoring are inactive (protection against locking yourself "
     "out).",
     [
         H("Добавить лицо…",
           "Новый авторизованный пользователь: 10 снимков с камеры (во время съёмки медленно поворачивайте "
           "голову) или фотографии. В кадре должен быть один человек.",
           "A new authorized user: 10 camera captures (slowly turn your head while capturing) or photos. Only"
           " one person must be in view."),
         H("Добавить образцы…",
           "Дополнительные снимки для выбранного человека — например, в очках, при другом освещении или после"
           " смены причёски. Повышает надёжность распознавания.",
           "Additional captures for the selected person — e.g. with glasses, in different lighting or after a"
           " new haircut. Improves recognition reliability."),
         H("Переименовать…",
           "Изменить имя выбранного человека (используется в журнале и письмах).",
           "Change the selected person's name (used in the log and emails)."),
         H("Удалить…",
           "Удалить человека и все его образцы. Вернуть лицо можно только сняв его заново.",
           "Delete the person and all their samples. The face can only be restored by capturing it again."),
         H("Порог сходства:",
           "Насколько лицо должно быть похоже на образцы, чтобы считаться авторизованным. Выше — строже: "
           "меньше ошибочных «своих», но чаще «посторонний» для настоящего пользователя. Рекомендуется "
           "0.36–0.45; если вас иногда принимают за постороннего — уменьшите, если посторонних принимают за "
           "вас — увеличьте.",
           "How similar a face must be to the samples to count as authorized. Higher is stricter: fewer false"
           " matches but more often “unknown” for the real user. 0.36–0.45 is recommended; if you are "
           "sometimes taken for a stranger — lower it, if strangers are taken for you — raise it.",
           "processing.recognition_threshold", "rec_thr"),
         H("Порог обнаружения лица:",
           "Уверенность, с которой изображение считается лицом. Ниже — находятся лица в профиль и при плохом "
           "освещении, но возможны ложные «лица»; выше — наоборот.",
           "Confidence at which something is considered a face. Lower finds faces in profile and in poor "
           "lighting but may give false “faces”; higher — the opposite.",
           "processing.detect_threshold", "det_thr"),
         H("Минимальный размер лица:",
           "Лица меньше этого размера (далеко от камеры) не распознаются, а учитываются только как "
           "присутствие человека — это защищает от ошибочного «постороннего» на заднем плане.",
           "Faces smaller than this (far from the camera) are not recognized and only count as a person's "
           "presence — this prevents false “unknown face” alarms from the background.",
           "processing.min_face_size", "min_face", unit=" px"),
         H("Перепроверять известные лица каждые:",
           "Как часто повторно распознаётся уже опознанный человек (на случай подмены). Новые лица "
           "распознаются сразу. Реже — меньше нагрузка.",
           "How often an already identified person is recognized again (in case of substitution). New faces "
           "are recognized immediately. Less often means less load.",
           "processing.recognize_interval_s", "rec_interval", unit=" с"),
     ]),
    ("Уведомления",
     "Куда направлять события (1–6 и служебные) и когда отправлять отчёт.",
     "Where to send events (1–6 and service events) and when to send the report.",
     [
         H("Сразу на почту",
           "Письмо отправляется в момент события. Для контроля взгляда — одно письмо, когда взгляд не на "
           "экране дольше времени «Отправить письмо через».",
           "An email is sent at the moment of the event. For gaze control — one email when the gaze stays off"
           " the screen longer than the “Send email after” time."),
         H("В журнал",
           "Событие записывается в журнал (страница «Журнал событий»).",
           "The event is recorded in the log (the “Event Log” page)."),
         H("В отчёт",
           "Событие записывается в журнал и попадает в отчёт, который отправляется по расписанию (раздел "
           "«Отчёт по расписанию»).",
           "The event is recorded in the log and included in the report sent on schedule (the “Scheduled "
           "report” section)."),
         H("На сервер",
           "Событие отправляется на сервер событий (страница «Сервер событий»), если отправка там включена. "
           "По умолчанию отмечены события 1–6, служебные — по желанию.",
           "The event is sent to the event server (the “Event Server” page) if sending is enabled there. "
           "Events 1–6 are checked by default, service events are optional."),
         H("Сохранять снимок с камеры для событий в журнале",
           "К событиям в журнале сохраняется кадр с камеры (открывается двойным щелчком). Занимает место на "
           "диске; старые снимки удаляются вместе с событиями.",
           "A camera frame is saved with log events (opened with a double-click). Takes disk space; old "
           "snapshots are deleted along with the events.",
           "notify.save_snapshots", "save_snaps"),
         H("Отправлять:",
           "Когда отправлять отчёт о событиях, отмеченных «В отчёт»: через равные промежутки времени или "
           "ежедневно в заданное время. Отчёт содержит сводку и все события во вложении CSV.",
           "When to send the report on events marked “To Report”: at regular intervals or daily at set times."
           " The report contains a summary and all events in a CSV attachment.",
           "schedule.mode", "sched_mode", values={"interval": "Через равные промежутки", "daily": "Ежедневно в указанное время"}),
         H("Интервал:",
           "Для режима «Каждые N минут» — период отправки отчёта.",
           "For the “Every N minutes” mode — the report period.",
           "schedule.interval_min", "sched_interval", unit=" мин"),
         H("Время:",
           "Для режима «Ежедневно» — время отправки, например «09:00, 18:00».",
           "For the “Daily” mode — sending times, e.g. “09:00, 18:00”.",
           "schedule.daily_times", "sched_times"),
         H("Отправлять отчёт, даже если новых событий нет",
           "Если отмечено, отчёт приходит всегда (подтверждает, что программа работает); выключено — только "
           "при наличии новых событий.",
           "When checked, the report always arrives (confirms the program is running); off — only when there "
           "are new events.",
           "schedule.send_empty", "sched_empty"),
         H("Отправить отчёт сейчас",
           "Немедленно отправить отчёт о накопленных событиях.",
           "Send the report on accumulated events immediately."),
     ]),
    ("Почта",
     "Почтовый сервер, через который отправляются письма о событиях и отчёты.",
     "The mail server used to send event emails and reports.",
     [
         H("Сервер:",
           "Адрес почтового сервера (SMTP) для отправки писем, например smtp.yandex.ru.",
           "Mail (SMTP) server address for sending emails, e.g. smtp.gmail.com.",
           "email.smtp_host", "smtp_host"),
         H("Порт:",
           "Порт SMTP: обычно 465 для SSL/TLS и 587 для STARTTLS.",
           "SMTP port: usually 465 for SSL/TLS and 587 for STARTTLS.",
           "email.smtp_port", "smtp_port"),
         H("Шифрование:",
           "Способ защиты соединения с почтовым сервером — как указано в настройках вашей почты.",
           "How the connection to the mail server is protected — as specified by your mail provider.",
           "email.security", "smtp_sec", values={"starttls": "STARTTLS", "ssl": "SSL/TLS", "none": "Без шифрования"}),
         H("Имя пользователя:",
           "Имя пользователя почтового ящика — обычно полный адрес.",
           "Mailbox user name — usually the full address.",
           "email.username", "smtp_user"),
         H("Пароль:",
           "Пароль почтового ящика. Для Яндекса, Mail.ru и Gmail нужен «пароль приложения», созданный в "
           "настройках безопасности ящика. Хранится в файле настроек с доступом только для вас.",
           "Mailbox password. Yandex, Mail.ru and Gmail require an “app password” created in the mailbox "
           "security settings. Stored in the settings file readable only by you.",
           "email.password", "smtp_pass"),
         H("Отправитель:",
           "Адрес отправителя писем; пусто — используется имя пользователя.",
           "Sender address; empty — the user name is used.",
           "email.sender", "smtp_from"),
         H("Получатели:",
           "Кому отправлять письма: один или несколько адресов через запятую.",
           "Who receives the emails: one or several comma-separated addresses.",
           "email.recipients", "smtp_to"),
         H("Префикс темы:",
           "Текст в начале темы каждого письма — удобно для фильтров почты.",
           "Text at the start of every email subject — handy for mail filters.",
           "email.subject_prefix", "smtp_prefix"),
         H("Прикладывать снимок с камеры к письму",
           "К письму о событии прикладывается кадр с камеры.",
           "A camera frame is attached to the event email.",
           "email.attach_snapshot", "attach_snap"),
         H("Отправить тестовое письмо",
           "Проверка настроек почты: отправляется пробное письмо получателям.",
           "Checks the mail settings: a test email is sent to the recipients."),
     ]),
    ("Сервер событий",
     "Отправка событий на сервер: каждое событие — отдельный запрос HTTP POST в формате JSON с "
     "идентификаторами устройства и камеры, типом события, временем, именем лица, температурой и маской. "
     "Здесь же — получение настроек программы с сервера.",
     "Sending events to a server: each event is a separate HTTP POST request in JSON format with the device "
     "and camera identifiers, event type, time, face name, temperature and mask. Also getting the program "
     "settings from the server.",
     [
         H("Отправлять события на сервер",
           "Включает отправку. Какие события отправлять, задаётся столбцом «На сервер» на странице "
           "«Уведомления». События уходят в фоне; пока сервер недоступен, они копятся в очереди на диске "
           "(до 5000) и отправляются по порядку, когда связь восстановится, — в том числе после перезапуска.",
           "Turns sending on. Which events are sent is set by the “To Server” column on the “Notifications” "
           "page. Events are sent in the background; while the server is unavailable they are queued on disk "
           "(up to 5000) and sent in order when the connection is restored — also after a restart.",
           "server.enabled", "server_on"),
         H("Адрес:",
           "Полный адрес приёма событий, например http://192.168.52.172:9996/bsai/core/analyzer/event. "
           "Системный прокси не используется — сервер обычно в локальной сети.",
           "The full address that receives events, for example "
           "http://192.168.52.172:9996/bsai/core/analyzer/event. The system proxy is not used — the server is "
           "usually on the local network.",
           "server.url", "server_url"),
         H("Идентификатор устройства:",
           "Поле analyzerId — откуда пришло событие; то же значение передаётся в заголовке запроса "
           "Analyzer-Id. Только латинские буквы, цифры и знаки . _ : @ -. Если не задан, используется имя "
           "компьютера.",
           "The analyzerId field — where the event came from; the same value is sent in the Analyzer-Id "
           "request header. Latin letters, digits and . _ : @ - only. If empty, the computer name is used.",
           "server.analyzer_id", "server_analyzer"),
         H("Идентификатор камеры:",
           "Поле cameraId — камера, на которой зарегистрировано событие.",
           "The cameraId field — the camera on which the event was registered.",
           "server.camera_id", "server_camera"),
         H("Подключиться к серверу",
           "Регистрирует программу на сервере событий вручную: POST …/bsai/core/analyzer/connect с заголовками "
           "Analyzer-Id и Analyzer-IP (адрес этого компьютера в сети сервера) и телом {\"Analyzer-Id\": …}. "
           "Используются значения в окне, даже если они ещё не применены. Автоматически регистрация выполняется при "
           "запуске программы и при смене адреса.",
           "Registers the program on the event server manually: POST …/bsai/core/analyzer/connect with the "
           "Analyzer-Id and Analyzer-IP headers (this computer's address on the server's network) and the body "
           "{\"Analyzer-Id\": …}. The values in the window are used, even if not applied yet. Registration is "
           "done automatically at program startup and when the address changes."),
         H("Отправить тестовое событие",
           "Сразу отправляет событие TEST_EVENT с текущими настройками (даже если они ещё не применены) и "
           "показывает, принял ли его сервер.",
           "Immediately sends a TEST_EVENT event with the current settings (even if not applied yet) and shows "
           "whether the server accepted it."),
         H("Копировать пример запроса",
           "Копирует в буфер обмена пример запроса с текущими настройками: строку запроса, заголовки (в том "
           "числе Analyzer-Id) и тело JSON — например, чтобы передать формат разработчикам сервера.",
           "Copies an example request with the current settings to the clipboard: the request line, headers "
           "(including Analyzer-Id) and the JSON body — for example, to hand the format to the server "
           "developers."),
         H("Очистить очередь…",
           "Удаляет события, которые ещё не удалось отправить (например, пока сервер был недоступен): они не "
           "будут отправлены. В журнале программы эти события остаются; очистка записывается в журнал. Та же "
           "кнопка есть в сообщении о недоступном сервере на странице «Состояние».",
           "Deletes events that could not be sent yet (for example, while the server was unavailable): they "
           "will not be sent. The events stay in the program log; clearing is recorded in the log. The same "
           "button is in the message about the unavailable server on the “Status” page."),
         H("Получать настройки с сервера",
           "Программа сама запрашивает настройки у сервера — при запуске и по кнопке «Получить настройки "
           "сейчас»: регистрация POST …/bsai/core/analyzer/connect (заголовки Analyzer-Id и Analyzer-IP — адрес "
           "этого компьютера в сети сервера), затем GET …/bsai/core/analyzer/data?configVersion=N (N — версия "
           "последних применённых настроек, 0 — ещё не получали). Если сервер при запуске недоступен, запрос "
           "повторяется раз в 30 с в течение 5 минут. Ответ проверяется целиком: если хоть одно значение "
           "неверное, не применяется ничего (событие CONFIG_REJECTED); иначе — CONFIG_APPLIED. Параметры, "
           "которых нет в ответе, не меняются. С сервера не меняются имя и пароль администратора, база лиц, "
           "калибровка мониторов и сами настройки получения. Регистрация на сервере событий выполняется при "
           "запуске и тогда, когда включена только отправка событий.",
           "The program requests its settings from the server itself — at startup and with the “Get Settings "
           "Now” button: registration POST …/bsai/core/analyzer/connect (Analyzer-Id and Analyzer-IP headers — "
           "this computer's address on the server's network), then GET "
           "…/bsai/core/analyzer/data?configVersion=N (N is the version of the last applied settings, 0 — none "
           "yet). If the server is unavailable at startup, the request is repeated every 30 s for 5 minutes. "
           "The response is checked as a whole: if any value is invalid, nothing is applied (CONFIG_REJECTED "
           "event); otherwise CONFIG_APPLIED. Parameters missing from the response are not changed. The server "
           "cannot change the administrator name and password, the face database, monitor calibration or the "
           "settings retrieval options themselves. Registration on the event server is done at startup also "
           "when only sending events is on.",
           "server.config_enabled", "config_on"),
         H("Адрес сервера настроек:",
           "Например http://192.168.52.172:9996 (пути /bsai/core/analyzer/connect и …/data добавляются сами). "
           "Пусто — тот же сервер, что для событий. При адресе http:// настройки идут без шифрования, и в сети "
           "их могут подменить — об этом предупреждает красное сообщение под полем.",
           "For example http://192.168.52.172:9996 (the /bsai/core/analyzer/connect and …/data paths are added "
           "automatically). Empty — the same server as for events. With an http:// address the settings travel "
           "unencrypted and can be tampered with on the network — the red message under the field warns about "
           "this.",
           "server.config_url", "config_url"),
         H("Получить настройки сейчас",
           "Сохраняет изменения в окне, затем регистрируется на сервере и запрашивает настройки. Если они "
           "применены, поля окна обновляются.",
           "Saves the changes in the window, then registers on the server and requests the settings. If they "
           "are applied, the window fields are updated."),
         H("Последнее обращение:",
           "Когда программа последний раз обращалась к серверу настроек и чем это закончилось.",
           "When the program last contacted the settings server and how it ended."),
     ]),
    ("Журнал событий",
     "События, записанные согласно странице «Уведомления».",
     "Events recorded according to the “Notifications” page.",
     [
         H("Все события",
           "Фильтр журнала по категории события.",
           "Filters the log by event category."),
         H("Экспортировать в CSV…",
           "Сохранение событий (с учётом фильтра) в файл CSV для Excel/LibreOffice.",
           "Saves the events (with the filter applied) to a CSV file for Excel/LibreOffice."),
         H("Очистить журнал…",
           "Удаление всех событий и снимков из журнала (записывается служебное событие).",
           "Deletes all events and snapshots from the log (a service event is recorded)."),
     ]),
    ("Общие",
     "Версия программы, язык, значок в системном лотке, автозапуск и срок хранения журнала.",
     "Program version, language, the system tray icon, autostart and how long the log is kept.",
     [
         H("Версия программы:",
           "Номер установленной версии, версия Qt и привязка Qt (PyQt6 / PyQt5 / PySide6). Что изменилось в "
           "этой версии — в разделе «Что нового» окна справки.",
           "The installed version number, the Qt version and the Qt binding (PyQt6 / PyQt5 / PySide6). What "
           "changed in this version is in the “What's New” section of the help window."),
         H("Язык:",
           "Язык окон, меню системного лотка, событий журнала, писем и отчётов. «Как в системе» — русский, "
           "если язык системы русский, иначе английский. Окно настроек перестраивается сразу после "
           "«Применить». Уже записанные события журнала остаются на том языке, на котором были созданы.",
           "Language of the windows, system tray menu, log events, emails and reports. “System default” — "
           "Russian if the system language is Russian, otherwise English. The settings window is rebuilt "
           "right after “Apply”. Events already in the log stay in the language they were created in.",
           "general.language", "language", values={"system": "Как в системе", "ru": "Русский", "en": "English"}),
         H("Значок в системном лотке:",
           "Когда показывать значок программы в системном лотке. «Только когда требуется внимание» — при "
           "тревоге, постороннем лице, паузе или ошибке (как советует руководство KDE: значок в лотке не "
           "должен висеть постоянно). «Всегда» — значок виден всё время и показывает состояние. Окно "
           "программы всегда можно открыть из меню приложений.",
           "When to show the program icon in the system tray. “Only when attention is needed” — on an alarm, "
           "a stranger, a pause or an error (as the KDE guidelines recommend: a tray icon should not be shown"
           " all the time). “Always” — the icon is always visible and shows the status. The program window "
           "can always be opened from the application menu.",
           "general.tray_icon", "tray_mode", values={"attention": "Только когда требуется внимание", "always": "Всегда"}),
         H("Цвет значков:",
           "Цвет буквы «C» в значке программы в меню приложений, в системном лотке и в заголовках окон. "
           "«Автоматически» — белая на тёмной теме оформления и чёрная на светлой; тема отслеживается во "
           "время работы (в KDE учитывается стиль Plasma, т.е. цвет панели и меню). Выберите вручную, если "
           "автоматика ошиблась.",
           "Color of the “C” in the program icon in the application menu, system tray and window title bars. "
           "“Automatic” — white on a dark theme and black on a light one; the theme is tracked while running "
           "(in KDE the Plasma style, i.e. the panel and menu color, is used). Choose manually if the "
           "automatic choice is wrong.",
           "general.tray_icon_color", "tray_color", values={"auto": "Автоматически", "light": "Белые (для тёмной темы)", "dark": "Чёрные (для светлой темы)"}),
         H("Запускать при входе в систему",
           "Программа запускается в фоне при входе пользователя в графический сеанс. Выключать не "
           "рекомендуется: без запуска контроль не работает.",
           "The program starts in the background when the user logs into the graphical session. Turning it "
           "off is not recommended: monitoring does not work unless the program is running.",
           "general.autostart", "autostart"),
         H("Хранить события:",
           "Сколько дней хранить события и снимки в журнале; более старые удаляются автоматически (кроме ещё "
           "не отправленных в отчёте). 0 — хранить бессрочно.",
           "How many days to keep events and snapshots in the log; older ones are deleted automatically "
           "(except those not yet sent in a report). 0 — keep forever.",
           "general.log_retention_days", "retention", unit=" дн."),
     ]),
    ("Камера",
     "Источник изображения. Изменения вступают в силу после нажатия «Применить»; справа видно изображение с "
     "найденными лицами.",
     "The image source. Changes take effect after “Apply”; the image with detected faces is shown on the "
     "right.",
     [
         H("Источник:",
           "Камера: номер («0»), устройство («/dev/video0») или конвейер GStreamer для MIPI-камеры. Номер "
           "устройства USB-камеры можно узнать командой «v4l2-ctl --list-devices» — нужен первый пункт в её "
           "блоке.",
           "Camera: a number (“0”), a device (“/dev/video0”) or a GStreamer pipeline for a MIPI camera. The "
           "USB camera device can be found with “v4l2-ctl --list-devices” — use the first entry in its block.",
           "camera.source", "cam_source"),
         H("Способ захвата:",
           "Способ доступа к камере. «Автоматически» подходит для USB-камер (используется V4L2). GStreamer "
           "нужен для конвейеров GStreamer (требует сборку OpenCV с GStreamer).",
           "How the camera is accessed. “Automatic” suits USB cameras (V4L2 is used). GStreamer is needed for"
           " GStreamer pipelines (requires an OpenCV build with GStreamer).",
           "camera.backend", "cam_backend", values={"auto": "Автоматически", "v4l2": "V4L2", "gstreamer": "GStreamer", "ffmpeg": "FFmpeg"}),
         H("Разрешение:",
           "Запрашиваемая ширина кадра. 640 — оптимум по нагрузке и точности; больше — лишняя нагрузка.",
           "Requested frame width. 640 is the optimum for load and accuracy; more is unnecessary load.",
           "camera.width", "cam_w", unit=" px", suffix_ru=" (ширина)", suffix_en=" (width)"),
         H("Разрешение:",
           "Запрашиваемая высота кадра (обычно 480).",
           "Requested frame height (usually 480).",
           "camera.height", "cam_h", unit=" px", suffix_ru=" (высота)", suffix_en=" (height)"),
         H("Частота кадров:",
           "Сколько кадров в секунду камера отдаёт. Анализируются не все кадры (см. «Частота анализа»), но "
           "меньшая частота камеры снижает нагрузку на USB и драйвер.",
           "How many frames per second the camera delivers. Not every frame is analyzed (see “Analysis "
           "rate”), but a lower camera rate reduces the USB and driver load.",
           "camera.fps", "cam_fps", unit=" кадр/с"),
         H("Поворот:",
           "Поворот изображения, если камера закреплена боком или вверх ногами.",
           "Image rotation if the camera is mounted sideways or upside down.",
           "camera.rotate", "cam_rotate", unit="°"),
         H("Отражать по горизонтали",
           "Зеркальное отражение изображения. На распознавание не влияет; после изменения выполните "
           "калибровку взгляда заново.",
           "Mirrors the image. Does not affect recognition; recalibrate the gaze after changing it.",
           "camera.mirror", "cam_mirror"),
     ]),
    ("Производительность",
     "Где выполняются нейросети и как часто анализируются кадры — всё, что влияет на нагрузку на одноплатник.",
     "Where the neural networks run and how often frames are analyzed — everything that affects the load on "
     "the single-board computer.",
     [
         H("Выполнять на:",
           "Где выполнять поиск, распознавание лиц и оценку взгляда. Нейроускорители почти не нагружают "
           "процессор: на ROCK 5T нагрузка программы снижается примерно вдвое. «Автоматически» — встроенный "
           "NPU RK3588, а плата DEEPX DX-M1M (если установлена) — в резерве: на неё работа переходит, когда "
           "встроенный NPU загружают другие программы. «Встроенный NPU RK3588» и «DEEPX DX-M1M» — только "
           "выбранный ускоритель, без переключений. Если выбранный ускоритель не запустился, программа сама "
           "работает на процессоре (причина — на странице «Диагностика»).",
           "Where face detection, recognition and gaze estimation run. Neural accelerators barely load the "
           "CPU: on the ROCK 5T the program load drops by about half. “Automatic” — the built-in RK3588 NPU, "
           "with the DEEPX DX-M1M board (if installed) in reserve: work moves to it when other programs load "
           "the built-in NPU. “Built-in RK3588 NPU” and “DEEPX DX-M1M” — only the selected accelerator, no "
           "switching. If the selected accelerator fails to start, the program automatically uses the "
           "processor (the reason is shown on the “Diagnostics” page).",
           "processing.accelerator", "accel", values={"auto": "Автоматически", "npu": "Встроенный NPU RK3588", "dxm1m": "DEEPX DX-M1M", "cpu": "Процессор"}),
         H("Переносить работу на DX-M1M, когда встроенный NPU загружен",
           "Только в режиме «Автоматически». Программа следит, насколько встроенный NPU занят другими "
           "программами, и при устойчивой загрузке выше порога (3 с) переносит поиск и распознавание лиц на "
           "DX-M1M, вместе с оценкой взгляда (модель точек лица и модель радужки 64×64 на каждый глаз). "
           "Модели загружаются на DX-M1M за ~0,1 с, а в резерве не загружены — ядра платы обесточены. Когда "
           "загрузка держится ниже половины порога 20 с, работа возвращается на встроенный NPU. Каждое "
           "переключение записывается в журнал. Если не отмечено, DX-M1M используется, только если "
           "встроенного NPU нет.",
           "“Automatic” mode only. The program watches how busy the built-in NPU is with other programs and, "
           "when the load stays above the threshold (3 s), moves face detection and recognition to the "
           "DX-M1M, together with gaze estimation (the face landmark model and a 64×64 iris model per eye). "
           "The models load onto the DX-M1M in ~0.1 s and are not loaded while in reserve — the board cores "
           "are powered down. When the load stays below half the threshold for 20 s, work returns to the "
           "built-in NPU. Every switch is written to the log. When unchecked, the DX-M1M is used only if "
           "there is no built-in NPU.",
           "processing.dx_offload", "dx_offload"),
         H("Порог загрузки встроенного NPU:",
           "Загрузка встроенного NPU другими программами, при которой работа переходит на DX-M1M. Загрузка "
           "берётся из драйвера NPU, если программе это разрешено (обычно только root), иначе оценивается по "
           "задержке собственных вызовов NPU: занятый NPU ставит задачи в очередь, и они выполняются дольше. "
           "Меньше — раньше переход на DX-M1M; больше — дольше работа на встроенном NPU.",
           "The load of the built-in NPU by other programs at which work moves to the DX-M1M. The load is "
           "read from the NPU driver if the program is allowed to (usually root only), otherwise it is "
           "estimated from the latency of the program's own NPU calls: a busy NPU queues tasks and they take "
           "longer. Lower — earlier move to the DX-M1M; higher — longer work on the built-in NPU.",
           "processing.dx_offload_load", "dx_offload_load", unit=" %"),
         H("Ядро встроенного NPU:",
           "У NPU RK3588 три ядра. «Автоматически» — выбирает драйвер. Укажите конкретное ядро, если другие "
           "программы тоже используют NPU и нужно разнести нагрузку. Задачи программы на NPU всегда идут с "
           "низким приоритетом.",
           "The RK3588 NPU has three cores. “Automatic” — chosen by the driver. Specify a core if other "
           "programs also use the NPU and the load should be separated. The program's NPU tasks always run "
           "with low priority.",
           "processing.npu_core", "npu_core", values={"auto": "Автоматически", "0": "Ядро 0", "1": "Ядро 1", "2": "Ядро 2"}),
         H("Точно оценивать взгляд по радужке",
           "Если отмечено, взгляд оценивается по повороту головы и положению радужек глаз (точнее). Если не "
           "отмечено, только по повороту головы (меньше нагрузка, но взгляд, отведённый одними глазами, не "
           "заметен). После переключения выполните калибровку заново.",
           "When checked, the gaze is estimated from head rotation and the position of the irises (more "
           "precise). When unchecked, from head rotation only (less load, but looking away with the eyes "
           "alone is not noticed). Recalibrate after switching.",
           "processing.precise_gaze", "use_mp"),
         H("Перед экраном есть люди:",
           "Сколько кадров в секунду анализируется, когда перед экраном кто-то есть. Больше — быстрее "
           "реакция, но выше нагрузка. Для таймаутов, измеряемых секундами, достаточно 3–5.",
           "How many frames per second are analyzed when someone is in front of the screen. Higher means "
           "faster reaction but more load. 3–5 is enough for timeouts measured in seconds.",
           "processing.fps", "fps", unit=" кадр/с"),
         H("Перед экраном никого нет:",
           "Частота анализа, когда перед экраном никого нет: программа лишь ждёт появления человека, поэтому "
           "частота снижена ради экономии ресурсов. Влияет на то, как быстро будет замечен подошедший.",
           "Analysis rate when nobody is in front of the screen: the program only waits for someone to "
           "appear, so the rate is lowered to save resources. Affects how quickly an approaching person is "
           "noticed.",
           "processing.idle_fps", "idle_fps", unit=" кадр/с"),
         H("Оценка взгляда без тревоги:",
           "Сколько раз в секунду оценивается взгляд, пока рамки нет. Пока предупреждения нет, частая оценка "
           "не нужна; как только появилась рамка, взгляд оценивается на каждом кадре, чтобы рамка и звук "
           "исчезали сразу при возвращении взгляда.",
           "How many times per second the gaze is estimated while there is no frame. Frequent estimation is "
           "not needed while there is no warning; once the frame appears, the gaze is estimated on every "
           "frame so that the frame and sound disappear as soon as the gaze returns.",
           "processing.gaze_fps", "gaze_fps", unit=" раз/с"),
         H("Просматривать весь кадр каждые:",
           "Как часто проверяется весь кадр. Между полными просмотрами лица ищутся только рядом с уже "
           "найденными — это в несколько раз дешевле. Новое лицо (например, постороннее) будет замечено не "
           "позже, чем через этот интервал. Если лицо потерялось, весь кадр проверяется сразу.",
           "How often the whole frame is checked. Between full scans, faces are searched only near already "
           "found faces — several times cheaper. A new (e.g. unknown) face is noticed within this interval. "
           "If a face is lost, the whole frame is checked immediately.",
           "processing.full_scan_interval_s", "full_scan", unit=" с"),
         H("Ширина кадра для поиска лиц:",
           "До какого размера уменьшается кадр перед поиском лиц на процессоре. Меньше — быстрее, но хуже "
           "находятся мелкие (далёкие) лица. На NPU не используется (там фиксированный размер 320×256).",
           "The size the frame is reduced to before face detection on the CPU. Smaller is faster but small "
           "(distant) faces are found worse. Not used on the NPU (fixed 320×256 there).",
           "processing.detect_width", "detect_width", unit=" px"),
         H("Ядра процессора:",
           "На каких ядрах процессора разрешено работать программе. «auto» — только энергоэффективные ядра "
           "(на RK3588 — Cortex-A55, cpu0–3), чтобы производительные ядра A76 оставались другим программам. "
           "Можно указать список, например «0-3» или «0,1». Пусто — без ограничения. Применяется после "
           "перезапуска программы.",
           "Which CPU cores the program may run on. “auto” — efficiency cores only (on RK3588 — Cortex-A55, "
           "cpu0–3), so that the performance A76 cores remain for other programs. You can enter a list, e.g. "
           "“0-3” or “0,1”. Empty — no restriction. Takes effect after restarting the program.",
           "processing.cpu_cores", "cpu_cores"),
         H("Приоритет (nice):",
           "Приоритет процесса программы: 0 — обычный, 19 — самый низкий. Чем выше число, тем охотнее система"
           " отдаёт процессор другим программам. Применяется после перезапуска программы.",
           "Process priority of the program: 0 — normal, 19 — lowest. The higher the number, the more readily"
           " the system gives the CPU to other programs. Takes effect after restarting the program.",
           "processing.nice", "nice"),
     ]),
    ("Диагностика",
     "Ресурсы одноплатника, которые использует программа, в реальном времени. Цвет шкал: зелёный — норма, "
     "оранжевый — повышенная нагрузка, красный — высокая. Данные собираются, только пока страница открыта.",
     "Resources of the single-board computer used by the program, in real time. Bar colors: green — normal, "
     "orange — elevated load, red — high. Data is collected only while the page is open.",
     [
         H("Процессор",
           "Нагрузка программы (в процентах одного ядра и всех ядер), всей системы и каждого ядра; ядра, "
           "разрешённые программе, выделены рамкой. График — нагрузка программы за 2 минуты.",
           "Load of the program (as a percentage of one core and of all cores), of the whole system and of "
           "each core; cores allowed for the program are outlined. The graph shows the program load over 2 "
           "minutes."),
         H("Встроенный нейропроцессор (NPU RK3588)",
           "Используется ли встроенный NPU, доля его времени, занятая программой, время выполнения каждой "
           "модели и загрузка NPU другими программами. Точная загрузка доступна только с правами "
           "администратора; без них она оценивается по задержке вызовов программы (по ней же решается перенос"
           " работы на DX-M1M).",
           "Whether the built-in NPU is used, the share of its time used by the program, the run time of each"
           " model and the NPU load by other programs. The exact load is only available with root privileges;"
           " without them it is estimated from the latency of the program's calls (the move to the DX-M1M is "
           "decided by the same value)."),
         H("Ускоритель DEEPX DX-M1M",
           "Состояние платы DX-M1M: используется, в резерве или недоступна; загрузка каждого из трёх ядер NPU"
           " (данные службы dxrtd), температура ядер, доля времени платы, занятая программой, частота и "
           "напряжение ядер (0 мВ — ядра обесточены в простое, это нормально), занятая память платы, версия "
           "прошивки и подключение PCIe. Выше 90 °C плата снижает частоту — проверьте охлаждение.",
           "DX-M1M board state: in use, in reserve or unavailable; the load of each of the three NPU cores "
           "(dxrtd service data), core temperatures, the share of the board time used by the program, core "
           "clock and voltage (0 mV — cores are powered down when idle, this is normal), used board memory, "
           "firmware version and PCIe link. Above 90 °C the board lowers its clock — check the cooling."),
         H("Память",
           "Память программы и всей системы, подкачка.",
           "Memory of the program and of the whole system, swap."),
         H("Температура",
           "Температура датчиков SoC (процессор, NPU, GPU и др.). Выше 85 °C — перегрев.",
           "Temperature of the SoC sensors (CPU, NPU, GPU, etc.). Above 85 °C means overheating."),
         H("Время обработки кадра:",
           "Сколько в среднем занимает анализ одного кадра. Должно быть заметно меньше интервала между "
           "кадрами (200 мс при 5 кадр/с).",
           "Average time to analyze one frame. Must be well below the interval between frames (200 ms at 5 "
           "fps)."),
         H("Диск, почта и сервер",
           "Свободное место, объём данных программы, очередь писем и событий для сервера, последние ошибки отправки.",
           "Free space, size of the program data, the email and event server queues and the last sending errors."),
     ]),
    ("Учётная запись",
     "Администратор программы.",
     "The program administrator.",
     [
         H("Сменить имя и пароль…",
           "Имя и пароль администратора нужны, чтобы открыть окно программы, приостановить контроль и "
           "завершить работу программы. Пароль хранится в виде необратимого хеша. После 5 неудачных попыток "
           "вход блокируется на 60 секунд.",
           "The administrator name and password are required to open the program window, pause monitoring and"
           " quit the program. The password is stored as an irreversible hash. After 5 failed attempts "
           "signing in is blocked for 60 seconds."),
     ]),
]
