"""Английские переводы строк интерфейса (ключ — исходный русский текст).

Полнота проверяется тестом tests/test_i18n.py; список строк — scripts/i18n_keys.py.
"""

EN = {
    # ------------------------------------------------------------ общее
    "CAMAI бдительность": "CAMAI vigilance",
    "да": "yes",
    "нет": "no",
    "все": "all",
    "Ошибка": "Error",
    "Включено": "Enabled",
    "Автоматически": "Automatic",
    "Удалить": "Delete",
    "Удаление": "Deletion",
    "Сбросить": "Reset",
    "Загрузить…": "Upload…",
    "Проверка": "Check",
    "Состояние": "Status",
    "Состояние:": "Status:",
    "Журнал": "Journal",
    "Отчёт": "Report",
    "Блокировка": "Locking",
    "Калибровка": "Calibration",
    " с": " s",
    " мс": " ms",
    " мин": " min",
    " дн.": " days",
    " кадр/с": " fps",
    " раз/с": " per s",
    "{m} мин": "{m} min",
    "{h} ч {m} мин": "{h} h {m} min",

    # ------------------------------------------------------- категории событий
    "1. Обнаружение человека перед экраном": "1. Person detected in front of the screen",
    "2. Распознавание лиц": "2. Face recognition",
    "3. Блокировка: перед экраном никого нет": "3. Lock: nobody in front of the screen",
    "4. Блокировка: нет авторизованного лица": "4. Lock: no authorized face",
    "5. Блокировка: постороннее лицо": "5. Lock: unknown face",
    "6. Контроль взгляда": "6. Gaze control",
    "Служебные (вход в настройки, ошибки, запуск)": "Service (settings login, errors, startup)",

    # --------------------------------------------------------- события (п.1–6)
    "Перед экраном появился человек (лиц в кадре: {n})": "A person appeared in front of the screen (faces in view: {n})",
    "Перед экраном никого нет": "Nobody in front of the screen",
    "Распознано авторизованное лицо: {name} (сходство {score:.2f})":
        "Authorized face recognized: {name} (similarity {score:.2f})",
    "Обнаружено неизвестное лицо (макс. сходство с базой {score:.2f})":
        "Unknown face detected (max. similarity to the database {score:.2f})",
    "Экран заблокирован: перед экраном никого нет": "Screen locked: nobody in front of the screen",
    "Экран заблокирован: перед экраном нет авторизованного лица":
        "Screen locked: no authorized face in front of the screen",
    "Экран заблокирован: обнаружено постороннее лицо": "Screen locked: an unknown face was detected",
    "норма": "normal",
    "красная рамка": "red frame",
    "мигающая рамка": "blinking frame",
    "звуковой сигнал": "sound alert",
    "Взгляд не на экране {sec:.1f} с — {stage}": "Gaze off the screen for {sec:.1f} s — {stage}",
    "Взгляд авторизованного пользователя не на экране дольше {sec:.0f} с":
        "The authorized user's gaze has been off the screen for more than {sec:.0f} s",
    "Взгляд вернулся на экран": "Gaze returned to the screen",
    "Экран заблокирован — предупреждения о взгляде сняты": "Screen locked — gaze warnings cleared",
    "Авторизованное лицо вне кадра — предупреждения о взгляде сняты":
        "Authorized face out of view — gaze warnings cleared",
    "{text} (взгляд отсутствовал {sec:.1f} с)": "{text} (gaze was away for {sec:.1f} s)",

    # ---------------------------------------------------------- служебные
    "{app} запущен (Qt: {qt})": "{app} started (Qt: {qt})",
    "{app} остановлен": "{app} stopped",
    "Настройки изменены администратором": "Settings changed by the administrator",
    "Заданы учётные данные администратора": "Administrator credentials set",
    "Неудачные попытки входа ({purpose}): {n}": "Failed login attempts ({purpose}): {n}",
    "Вход администратора: {purpose}": "Administrator login: {purpose}",
    "Вход в настройки": "Settings login",
    "Приостановка контроля на {n} мин": "Pause monitoring for {n} min",
    "Контроль приостановлен на {n} мин": "Monitoring paused for {n} min",
    "Контроль возобновлён": "Monitoring resumed",
    "Выход из программы": "Exit the program",
    "В базу авторизованных лиц добавлено лицо": "A face was added to the authorized faces database",
    "Из базы авторизованных лиц удалено лицо «{name}»": "Face “{name}” was removed from the authorized faces database",
    "Журнал событий очищен администратором": "Event journal cleared by the administrator",
    "Учётные данные администратора изменены": "Administrator credentials changed",
    "Не удалось заблокировать экран: нет подходящей команды": "Could not lock the screen: no suitable command",

    # ------------------------------------------------------------- трей
    "Запуск…": "Starting…",
    "Настройки…": "Settings…",
    "Приостановить контроль": "Pause monitoring",
    "на {n} мин": "for {n} min",
    "Возобновить контроль": "Resume monitoring",
    "Выход": "Exit",
    "Ошибка: {msg}": "Error: {msg}",
    "Камера: {msg}": "Camera: {msg}",
    "Пауза ({n} мин)": "Paused ({n} min)",
    "перед экраном никого нет": "nobody in front of the screen",
    "лиц: {n}": "faces: {n}",
    "авторизованы: {names}": "authorized: {names}",
    "посторонних: {n}": "unknown: {n}",
    "взгляд: {state}": "gaze: {state}",
    "на экране": "on screen",
    "не на экране": "off screen",

    # ------------------------------------------------------- движок, камера
    "Камера «{source}» недоступна": "Camera “{source}” is not available",
    "Нет кадров с камеры": "No frames from the camera",
    "База авторизованных лиц пуста — правила 4, 5, 6 не работают":
        "The authorized faces database is empty — rules 4, 5, 6 are inactive",
    "Нет файлов моделей YuNet/SFace. Запустите: {cmd}": "YuNet/SFace model files are missing. Run: {cmd}",
    "Посторонний {score:.2f}": "Unknown {score:.2f}",
    "далеко": "too far",
    "МИМО": "OFF",
    "Взгляд: yaw {yaw:+.0f}° pitch {pitch:+.0f}° — {state}": "Gaze: yaw {yaw:+.0f}° pitch {pitch:+.0f}° — {state}",
    " (глаза закрыты)": " (eyes closed)",
    "радужка": "iris",
    "Недостаточно точек калибровки": "Not enough calibration points",

    # ------------------------------------------------------------- NPU
    "готов": "ready",
    "NPU Rockchip доступен только на ARM64 (RK3588)": "The Rockchip NPU is only available on ARM64 (RK3588)",
    "не найдена librknnrt.so (её устанавливает install.sh)": "librknnrt.so not found (install.sh installs it)",
    "{what}: код ошибки {code}": "{what}: error code {code}",
    "не ARM64 — NPU Rockchip недоступен": "not ARM64 — the Rockchip NPU is unavailable",
    "устройство NPU (драйвер rknpu) не найдено": "NPU device (rknpu driver) not found",

    # ------------------------------------------------------- пароли, база лиц
    "Логин не может быть пустым": "The login cannot be empty",
    "Пароль должен содержать не менее 4 символов": "The password must be at least 4 characters long",
    "Неверный логин или пароль.": "Wrong login or password.",
    "Слишком много неудачных попыток. Повторите через {sec} с.": "Too many failed attempts. Try again in {sec} s.",
    "Неверный логин или пароль. Вход заблокирован на {sec} с.": "Wrong login or password. Login is blocked for {sec} s.",
    "Имя не может быть пустым": "The name cannot be empty",
    "Нет образцов лица": "No face samples",

    # ----------------------------------------------------------- звуки
    "Короткий сигнал (3 гудка)": "Short beep (3 tones)",
    "Двухтональный звонок": "Two-tone chime",
    "Сирена": "Siren",
    "Свой: {name}": "Custom: {name}",
    "Неподдерживаемый формат. Допустимо: {formats}": "Unsupported format. Allowed: {formats}",
    "Встроенные сигналы удалить нельзя": "Built-in sounds cannot be deleted",

    # ------------------------------------------------------- модели
    "Получен слишком маленький файл для {name} — проверьте доступ к сети":
        "The downloaded {name} file is too small — check network access",
    "Контрольная сумма {name} не совпадает ({digest})": "Checksum of {name} does not match ({digest})",

    # ------------------------------------------------------ почта и журнал
    "время": "time",
    "категория": "category",
    "тип": "type",
    "сообщение": "message",
    "подробности": "details",
    "снимок": "snapshot",
    "Компьютер: {host}": "Computer: {host}",
    "Время: {value}": "Time: {value}",
    "Категория: {value}": "Category: {value}",
    "Событие: {value}": "Event: {value}",
    "Подробности: {value}": "Details: {value}",
    "Отчёт {app} о событиях": "{app} event report",
    "Период: {start} — {end}": "Period: {start} — {end}",
    "Всего событий: {n}": "Total events: {n}",
    "Отчёт о событиях ({n})": "Event report ({n})",
    "Не настроен SMTP-сервер или адрес получателя": "SMTP server or recipient address is not configured",
    "... и ещё {n} (см. вложение CSV)": "... and {n} more (see the CSV attachment)",
    "Отчёт отправлен ({n} событий)": "Report sent ({n} events)",
    "Неверное время: {value}": "Invalid time: {value}",
    "Новых событий нет — отчёт не отправлялся": "No new events — the report was not sent",
    "SMTP не настроен — события сохранены и будут отправлены позже":
        "SMTP is not configured — events are kept and will be sent later",
    "Ошибка отправки: {error}": "Sending error: {error}",

    # ------------------------------------------------------- самопроверка
    "Камеры:": "Cameras:",
    "Команды блокировки:": "Lock commands:",
    "Состояние блокировки определяется:": "Lock state detection:",
    "Проигрыватели звука:": "Sound players:",
    "Энергоэффективные ядра:": "Efficiency cores:",
    "Сеанс:": "Session:",
    "LiteRT {v}: модель точек лица выполняется через LiteRT (быстрее)":
        "LiteRT {v}: the face landmark model runs on LiteRT (faster)",
    "Модель {key}: {path}": "Model {key}: {path}",
    "NPU RK3588: {why}; модели .rknn: {n} из {total}": "RK3588 NPU: {why}; .rknn models: {n} of {total}",
    "не найдены": "not found",
    "система однородная": "homogeneous system",
    "OpenCV: НЕ УСТАНОВЛЕН": "OpenCV: NOT INSTALLED",
    "LiteRT: нет — модель точек лица будет выполняться через OpenCV DNN (медленнее, но работает)":
        "LiteRT: no — the face landmark model will run on OpenCV DNN (slower, but works)",
    "Qt: НЕ УСТАНОВЛЕН (нужен python3-pyqt5 или PySide6)": "Qt: NOT INSTALLED (python3-pyqt5 or PySide6 is required)",
    " — нейросети будут выполняться на NPU": " — neural networks will run on the NPU",
    "нет (python3 -m eyetracker --download-models)": "missing (python3 -m eyetracker --download-models)",
    "[есть]   {key}: {path}": "[found]  {key}: {path}",
    "[готово] {key}: {path}": "[done]   {key}: {path}",
    "[ошибка] {key}: {error}": "[error]  {key}: {error}",
    "открыть настройки (в т.ч. у запущенного экземпляра)": "open the settings (also of a running instance)",
    "загрузить модели нейросетей и выйти": "download the neural network models and exit",
    "проверить окружение и выйти": "check the environment and exit",
    "обновить значки и пункт меню и выйти": "update the icons and the menu entry and exit",
    "не загружать модели автоматически": "do not download models automatically",
    "подробный журнал": "verbose log",

    # ------------------------------------------------------- калибровка
    "Калибровка отменена": "Calibration cancelled",
    "Не удалось определить взгляд: лицо не найдено или плохо освещено. Сядьте перед камерой и повторите.":
        "Could not determine the gaze: the face was not found or is poorly lit. Sit in front of the camera "
        "and try again.",
    "Калибровка взгляда\n\nСядьте в обычное рабочее положение.\n"
    "Смотрите на появляющиеся точки (только глазами и головой — как при работе).\nEsc — отмена.":
        "Gaze calibration\n\nSit in your usual working position.\n"
        "Look at the dots as they appear (with your eyes and head, as when working).\nEsc — cancel.",
    "Точка {i} из {n}": "Point {i} of {n}",

    # ------------------------------------------------------- вход в настройки
    "{app} — вход": "{app} — login",
    "Логин:": "Login:",
    "Пароль:": "Password:",
    "{app} — учётная запись администратора": "{app} — administrator account",
    "Новый пароль:": "New password:",
    "Повтор пароля:": "Repeat password:",
    "Первый запуск: задайте логин и пароль для входа в настройки. "
    "Без них изменить настройки и закрыть программу будет нельзя.":
        "First start: set a login and password for the settings. "
        "Without them it will not be possible to change the settings or close the program.",
    "Пароли не совпадают": "Passwords do not match",

    # ------------------------------------------------------- добавление лица
    "Лицо не найдено": "No face found",
    "В кадре несколько лиц — должен быть только один человек": "Several faces in view — there must be only one person",
    "Лицо слишком мелкое — подойдите ближе к камере": "The face is too small — move closer to the camera",
    "Нет изображения с камеры": "No camera image",
    "Не удалось открыть изображение": "Could not open the image",
    "Имя (ФИО):": "Name:",
    "Снять с камеры ({n} образцов)": "Capture from camera ({n} samples)",
    "Загрузить фото…": "Upload photos…",
    "Фотографии лица": "Face photos",
    "Изображения": "Images",
    "Добавление образцов: {name}": "Adding samples: {name}",
    "Новое авторизованное лицо": "New authorized face",
    "Сядьте перед экраном так, как обычно работаете. Во время съёмки медленно "
    "поворачивайте голову немного влево/вправо/вверх/вниз. В кадре должен быть "
    "только один человек. Можно также загрузить несколько фотографий.":
        "Sit in front of the screen as you usually work. While capturing, slowly turn your head a little "
        "left/right/up/down. Only one person must be in view. You can also upload several photos.",
    "Часть файлов не обработана": "Some files were not processed",
    "Образец {n} снят": "Sample {n} captured",
    "Съёмка завершена": "Capture complete",
    "Проверка образцов": "Sample check",
    "Образцы сильно отличаются друг от друга (возможно, в кадр попали разные люди). Всё равно сохранить?":
        "The samples differ a lot from each other (perhaps different people were in view). Save anyway?",
    "Похожее лицо уже есть": "A similar face already exists",
    "Образцы похожи на «{name}» (сходство {score:.2f}). Всё равно сохранить?":
        "The samples look like “{name}” (similarity {score:.2f}). Save anyway?",

    # ------------------------------------------------------- окно настроек
    "{app} — настройки": "{app} — settings",
    "Общие": "General",
    "Камера": "Camera",
    "База лиц": "Faces",
    "Взгляд": "Gaze",
    "Уведомления": "Notifications",
    "Диагностика": "Diagnostics",
    "Учётная запись": "Account",

    "Интерфейс и запуск": "Interface and startup",
    "Язык интерфейса:": "Interface language:",
    "Как в системе": "System default",
    "Цвет значков (меню, трей):": "Icon color (menu, tray):",
    "Автоматически (по теме оформления)": "Automatic (follow the theme)",
    "Белые (для тёмной темы)": "White (for a dark theme)",
    "Чёрные (для светлой темы)": "Black (for a light theme)",
    "Запускать автоматически при входе в систему": "Start automatically at login",
    "Нагрузка на систему": "System load",
    "Нейросети выполнять на:": "Run neural networks on:",
    "Только процессор (CPU)": "Processor only (CPU)",
    "Ядро NPU:": "NPU core:",
    "Ядро 0": "Core 0",
    "Ядро 1": "Core 1",
    "Ядро 2": "Core 2",
    "Частота анализа (есть люди):": "Analysis rate (people present):",
    "Частота анализа (никого нет):": "Analysis rate (nobody present):",
    "Ширина кадра для детектора (CPU):": "Detector frame width (CPU):",
    "Ядра CPU:": "CPU cores:",
    "Приоритет (nice):": "Priority (nice):",
    "Полный просмотр кадра каждые:": "Full-frame scan every:",
    "Оценка взгляда (без предупреждения):": "Gaze estimation (no warning):",
    "Точная оценка взгляда по радужке (модель точек лица)": "Precise iris-based gaze estimation (face landmark model)",
    "«auto» — только энергоэффективные ядра (на RK3588: A55, cpu0-3), производительные "
    "ядра A76 остаются другим программам. Пусто — без ограничения. Ядра и приоритет "
    "применяются после перезапуска программы. Между полными просмотрами кадра лицо ищется "
    "только возле уже найденных лиц; новое лицо будет замечено не позже, чем через этот "
    "интервал. Пока рамки нет, взгляд оценивается реже; при появлении рамки — на каждом "
    "кадре, чтобы она сразу исчезала при возврате взгляда.":
        "“auto” — efficiency cores only (on RK3588: A55, cpu0-3); the performance A76 cores remain for other "
        "programs. Empty — no restriction. Cores and priority take effect after restarting the program. "
        "Between full-frame scans, faces are searched only near already found faces; a new face is noticed "
        "within this interval. While there is no frame, the gaze is estimated less often; once the frame "
        "appears — on every frame, so that it disappears as soon as the gaze returns.",
    "Хранить события:": "Keep events for:",
    "0 — хранить бессрочно.": "0 — keep forever.",

    "Источник:": "Source:",
    "Драйвер:": "Driver:",
    "Ширина:": "Width:",
    "Высота:": "Height:",
    "Частота захвата:": "Capture rate:",
    "Поворот:": "Rotation:",
    "Зеркально": "Mirror",
    "Источник: номер камеры (0), устройство (/dev/video0) или конвейер GStreamer "
    "(для MIPI-камеры RK3588). Изменения вступают в силу по кнопке «Применить».":
        "Source: camera number (0), device (/dev/video0) or a GStreamer pipeline (for an RK3588 MIPI camera). "
        "Changes take effect after pressing “Apply”.",
    "Обработка: {fps:.1f} кадр/с · нейросети: {acc} · лиц: {faces} · оценка взгляда: {gaze}":
        "Processing: {fps:.1f} fps · neural networks: {acc} · faces: {faces} · gaze estimation: {gaze}",

    "Добавить лицо…": "Add face…",
    "Добавить образцы…": "Add samples…",
    "Переименовать…": "Rename…",
    "Переименовать": "Rename",
    "Имя:": "Name:",
    "Распознавание": "Recognition",
    "Порог сходства лица:": "Face similarity threshold:",
    "Порог детектора лиц:": "Face detector threshold:",
    "Мин. размер лица для распознавания:": "Min. face size for recognition:",
    "Перепроверка известных лиц каждые:": "Re-check known faces every:",
    "Порог сходства: выше — строже (меньше ложных «своих», но чаще «посторонний»). "
    "Рекомендуется 0.36–0.45. Лица мельче минимального размера учитываются только "
    "как присутствие человека.":
        "Similarity threshold: higher is stricter (fewer false matches, but more “unknown”). "
        "0.36–0.45 is recommended. Faces smaller than the minimum size only count as a person's presence.",
    "{name}  (образцов: {n})": "{name}  (samples: {n})",
    "Модели распознавания не загружены.": "Recognition models are not loaded.",
    "Удалить «{name}» из базы?": "Delete “{name}” from the database?",

    "1. Обнаружение человека": "1. Person detection",
    "Человек считается ушедшим через:": "A person is considered gone after:",
    "3. Блокировка, если перед экраном никого нет": "3. Lock if nobody is in front of the screen",
    "Таймаут:": "Timeout:",
    "4. Блокировка, если нет авторизованного лица (даже при наличии других)":
        "4. Lock if there is no authorized face (even if others are present)",
    "5. Блокировка при появлении постороннего лица (даже рядом с авторизованным)":
        "5. Lock when an unknown face appears (even next to an authorized one)",
    "Время подтверждения:": "Confirmation time:",
    "Постороннее лицо должно быть видно указанное время — это защищает от ложных "
    "срабатываний. Пункты 4 и 5 работают, только если база лиц не пуста.":
        "An unknown face must be visible for this time — this prevents false alarms. "
        "Rules 4 and 5 work only if the faces database is not empty.",
    "Способ блокировки": "Locking method",
    "Метод:": "Method:",
    "Автоматически (loginctl / D-Bus / xflock4 / …)": "Automatic (loginctl / D-Bus / xflock4 / …)",
    "Своя команда": "Custom command",
    "Команда:": "Command:",
    "например: loginctl lock-session": "e.g.: loginctl lock-session",
    "Повторная блокировка через:": "Re-lock after:",
    "Проверить блокировку сейчас": "Test locking now",
    "Повторная блокировка выполняется, если после разблокировки условие "
    "по-прежнему выполняется (и окружение сообщает состояние блокировки).":
        "The screen is locked again if the condition still holds after unlocking "
        "(and the desktop reports the lock state).",
    "Заблокировать экран сейчас?": "Lock the screen now?",
    "Команда блокировки выполнена успешно.": "The lock command completed successfully.",
    "Не найдено работающей команды блокировки — укажите свою команду.":
        "No working lock command found — specify a custom command.",

    "6. Контроль взгляда авторизованного лица": "6. Gaze control of the authorized face",
    "Красная рамка через:": "Red frame after:",
    "Мигающая рамка через:": "Blinking frame after:",
    "Звуковой сигнал через:": "Sound alert after:",
    "Уведомление на e-mail через:": "E-mail notification after:",
    "Недоступно: включите «E-mail сразу» для событий контроля взгляда на вкладке «Уведомления».":
        "Unavailable: enable “E-mail immediately” for gaze control events on the “Notifications” tab.",
    "Время отсчитывается с момента, когда взгляд ушёл с экрана; мигание включается не "
    "раньше красной рамки, а звук — не раньше мигания. При возвращении взгляда таймеры "
    "сбрасываются, рамка и звук отключаются.":
        "Time is counted from the moment the gaze leaves the screen; blinking starts no earlier than the red "
        "frame, and sound no earlier than blinking. When the gaze returns, the timers are reset and the frame "
        "and sound are turned off.",
    "Взгляд считается вернувшимся через:": "Gaze is considered returned after:",
    "Пропажа лица из кадра (отвернулся) = взгляд не на экране": "Face lost from view (turned away) = gaze off screen",
    "Закрытые глаза = взгляд не на экране": "Closed eyes = gaze off screen",
    "По горизонтали от:": "Horizontal from:",
    "По горизонтали до:": "Horizontal to:",
    "По вертикали от (вниз):": "Vertical from (down):",
    "По вертикали до (вверх):": "Vertical to (up):",
    "Допуск:": "Tolerance:",
    "Коэффициент поворота глаз:": "Eye rotation factor:",
    "Сейчас:": "Now:",
    "Камера не работает или контроль приостановлен.": "The camera is not working or monitoring is paused.",
    "Калибровка не выполнена": "Calibration failed",
    "по горизонтали {yaw:+.1f}°, по вертикали {pitch:+.1f}° — {where}{closed}; стадия: {stage}":
        "horizontal {yaw:+.1f}°, vertical {pitch:+.1f}° — {where}{closed}; stage: {stage}",
    "Рамка": "Frame",
    "Толщина:": "Thickness:",
    "Цвет:": "Color:",
    "Цвет рамки": "Frame color",
    "Период мигания:": "Blink period:",
    "Показать рамку": "Show frame",
    "Мигающая": "Blinking",
    "Скрыть": "Hide",
    "Звуковой сигнал": "Sound alert",
    "Сигнал:": "Sound:",
    "Пауза между повторами:": "Pause between repeats:",
    "Громкость:": "Volume:",
    "Свои сигналы: WAV, OGG, MP3, FLAC (для MP3 нужен ffplay или mpv).":
        "Custom sounds: WAV, OGG, MP3, FLAC (MP3 requires ffplay or mpv).",
    "Звуковой файл": "Sound file",
    "Звук": "Sound",

    "Куда направлять события": "Where to send events",
    "Событие": "Event",
    "E-mail сразу": "E-mail immediately",
    "В журнал": "To journal",
    "Журнал + e-mail по расписанию": "Journal + scheduled e-mail",
    "Для контроля взгляда «E-mail сразу» означает одно письмо, если взгляд не на экране "
    "дольше времени, заданного на вкладке «Взгляд» («Уведомление на e-mail через»).":
        "For gaze control, “E-mail immediately” means one e-mail when the gaze stays off the screen longer than "
        "the time set on the “Gaze” tab (“E-mail notification after”).",
    "Сохранять снимок с камеры для событий в журнале": "Save a camera snapshot for journal events",
    "Почтовый сервер (SMTP)": "Mail server (SMTP)",
    "Сервер:": "Server:",
    "Порт:": "Port:",
    "Шифрование:": "Encryption:",
    "Без шифрования": "No encryption",
    "Отправитель:": "Sender:",
    "Получатель(и):": "Recipient(s):",
    "Префикс темы:": "Subject prefix:",
    "Прикладывать снимок с камеры к письму": "Attach a camera snapshot to the e-mail",
    "Отправить тестовое письмо": "Send a test e-mail",
    "Тестовое письмо": "Test e-mail",
    "Это тестовое письмо программы {app}.": "This is a test e-mail from {app}.",
    "Письмо отправлено. Проверьте почтовый ящик.": "The e-mail has been sent. Check your mailbox.",
    "Отчёт по расписанию": "Scheduled report",
    "Расписание:": "Schedule:",
    "Каждые N минут": "Every N minutes",
    "Ежедневно в указанное время": "Daily at the specified times",
    "Интервал:": "Interval:",
    "Время (ЧЧ:ММ через запятую):": "Times (HH:MM, comma-separated):",
    "Отправлять отчёт, даже если новых событий нет": "Send the report even if there are no new events",
    "Следующий отчёт:": "Next report:",
    "Отправить отчёт сейчас": "Send the report now",

    "Все события": "All events",
    "Обновить": "Refresh",
    "Экспорт CSV…": "Export CSV…",
    "Очистить…": "Clear…",
    "Время": "Time",
    "Категория": "Category",
    "Двойной щелчок — открыть снимок с камеры (если сохранён). Показаны последние 2000 событий.":
        "Double-click to open the camera snapshot (if saved). The last 2000 events are shown.",
    "Есть снимок — двойной щелчок": "Snapshot available — double-click",
    "Экспорт журнала": "Export journal",
    "Удалить все события из журнала?": "Delete all events from the journal?",

    "Администратор": "Administrator",
    "Сменить логин/пароль…": "Change login/password…",
    "Логин и пароль требуются для входа в настройки, приостановки контроля и выхода "
    "из программы. Пароль хранится в виде хеша PBKDF2-SHA256.":
        "The login and password are required to open the settings, pause monitoring and exit the program. "
        "The password is stored as a PBKDF2-SHA256 hash.",
    "Логин и пароль изменены.": "Login and password changed.",

    "Мигающая рамка не может включаться раньше красной, а звуковой сигнал — раньше мигающей рамки.":
        "The blinking frame cannot start before the red frame, and the sound alert cannot start before the "
        "blinking frame.",
    "Не указано время отчёта.": "The report time is not specified.",
    "Не указана своя команда блокировки.": "The custom lock command is not specified.",
    "Для отправки событий по e-mail укажите SMTP-сервер и получателя "
    "(до этого события по расписанию будут накапливаться в журнале).":
        "To send events by e-mail, specify the SMTP server and recipient "
        "(until then scheduled events will accumulate in the journal).",
    "E-mail не настроен": "E-mail is not configured",
    "Проверьте настройки": "Check the settings",

    # ---------------------------------------------------- диагностика
    "повышенная нагрузка": "elevated load",
    "высокая нагрузка": "high load",
    "Общее состояние": "Overall status",
    "Процессор (CPU)": "Processor (CPU)",
    "Программа:": "Program:",
    "Вся система:": "Whole system:",
    "Программа, 2 мин:": "Program, 2 min:",
    "Ядра:": "Cores:",
    "Занятость NPU программой:": "NPU time used by the program:",
    "Оперативная память (RAM)": "Memory (RAM)",
    "Подкачка (swap):": "Swap:",
    "Температура": "Temperature",
    "Датчики температуры недоступны": "Temperature sensors are unavailable",
    "Камера и обработка": "Camera and processing",
    "Камера:": "Camera:",
    "Время обработки кадра:": "Frame processing time:",
    "Диск и почта": "Disk and mail",
    "Свободно на диске:": "Free disk space:",
    "Почта:": "Mail:",
    "Цвет: зелёный — норма, жёлтый — повышенная нагрузка, красный — высокая. "
    "Данные обновляются раз в секунду, пока открыта эта вкладка.":
        "Color: green — normal, yellow — elevated load, red — high. "
        "Data is updated once per second while this tab is open.",
    "{v:.1f}% одного ядра ({t:.1f}% всех ядер)": "{v:.1f}% of one core ({t:.1f}% of all cores)",
    "Потоков: {threads}; приоритет (nice): {nice}; программе разрешены ядра: {cores}":
        "Threads: {threads}; priority (nice): {nice}; cores allowed for the program: {cores}",
    " (программе не разрешено)": " (not allowed for the program)",
    "нет NPU": "no NPU",
    "частота NPU: {f} МГц": "NPU frequency: {f} MHz",
    "время вызова: {items}": "call time: {items}",
    "{mb:.0f} МБ": "{mb:.0f} MB",
    "{p:.0f}% из {gb:.1f} ГБ": "{p:.0f}% of {gb:.1f} GB",
    "{used:.0f} из {total:.0f} МБ": "{used:.0f} of {total:.0f} MB",
    "работает: {fps:.1f} кадр/с с камеры, анализ {afps:.1f} кадр/с":
        "working: {fps:.1f} fps from the camera, analysis {afps:.1f} fps",
    "{ms:.1f} мс": "{ms:.1f} ms",
    "Нейросети: {acc}; оценка взгляда: {gaze}; лиц в кадре: {faces}":
        "Neural networks: {acc}; gaze estimation: {gaze}; faces in view: {faces}",
    "{free:.1f} ГБ из {total:.1f} ГБ ({p:.0f}%)": "{free:.1f} GB of {total:.1f} GB ({p:.0f}%)",
    "Данные программы (модели, база лиц, журнал, снимки): {mb:.0f} МБ; работает {uptime}":
        "Program data (models, faces, journal, snapshots): {mb:.0f} MB; running for {uptime}",
    "в очереди писем: {n}; последняя ошибка: {err}": "e-mails queued: {n}; last error: {err}",
    "макс. {value:.1f}": "max {value:.1f}",

    # --------------------------------------------------------- справка
    "Помощь": "Help",
    "Русский": "Русский",          # название языка показывается на нём самом
    "Поиск по настройкам…": "Search the settings…",
    "По умолчанию: {value}": "Default: {value}",
    "включено": "on",
    "выключено": "off",
    "не задано": "not set",
    "Ничего не найдено": "Nothing found",
    "Выберите раздел или параметр слева либо воспользуйтесь поиском. Подсказка по любому "
    "параметру появляется и при наведении на него мыши, а клавиша F1 открывает справку по "
    "текущей вкладке.":
        "Choose a section or a setting on the left, or use the search. Help for any setting also appears when "
        "you hover the mouse over it, and the F1 key opens help for the current tab.",

    # --------------------------------------------------------- мониторы
    "Мониторы": "Monitors",
    "Конфигурация мониторов: {n} — {names}.": "Monitor configuration: {n} — {names}.",
    "Изменилась конфигурация мониторов: {n} — {names}": "The monitor configuration changed: {n} — {names}",
    "Для правильного контроля взгляда выполните калибровку каждого монитора, на котором контролируется взгляд "
    "({n}): на каждом мониторе по очереди появятся 5 точек, около 15 секунд на монитор.":
        "For correct gaze control, calibrate each monitor where the gaze is monitored ({n}): 5 dots will "
        "appear on each monitor in turn, about 15 seconds per monitor.",
    "{app} — мониторы": "{app} — monitors",
    "Калибровать сейчас": "Calibrate now",
    "Позже": "Later",
    "Выполнена калибровка взгляда: {names}": "Gaze calibration completed: {names}",
    "Пока калибровка не выполнена, контроль взгляда приостановлен.":
        "Until calibration is done, gaze control is paused.",
    "Изменилась конфигурация мониторов — нужна калибровка взгляда":
        "The monitor configuration changed — gaze calibration is needed",
    "контроль взгляда приостановлен: нужна калибровка мониторов": "gaze control paused: monitor calibration needed",
    "Монитор {i} из {n}: {name}": "Monitor {i} of {n}: {name}",
    "Калибровать все мониторы…": "Calibrate all monitors…",
    "Калибровать выбранный…": "Calibrate selected…",
    "Сбросить калибровку выбранного": "Reset selected calibration",
    "Выбранный монитор откалиброван; ниже — его зона взгляда.":
        "The selected monitor is calibrated; its gaze zone is shown below.",
    "Выбранный монитор не откалиброван; ниже — зона по умолчанию.":
        "The selected monitor is not calibrated; the default zone is shown below.",
    "Откалиброваны мониторы: {names}.\nНажмите «Применить».": "Calibrated monitors: {names}.\nPress “Apply”.",
    "Отметьте мониторы, на которых контролируется взгляд: взгляд на любой из них — «на экране». Взгляд на "
    "монитор без отметки вызывает предупреждения так же, как взгляд мимо мониторов. Должен быть отмечен хотя бы "
    "один монитор. При подключении, отключении или изменении мониторов программа сама предложит калибровку.":
        "Check the monitors where the gaze is monitored: looking at any of them counts as “on screen”. Looking at "
        "an unchecked monitor triggers the warnings just like looking past the monitors. At least one monitor "
        "must be checked. When monitors are connected, disconnected or changed, the program offers calibration "
        "by itself.",
    "Зона — углы взгляда (градусы относительно направления на камеру), при которых взгляд направлен на выбранный "
    "монитор; задаётся калибровкой (5 точек на мониторе). Камера над экраном, поэтому взгляд вниз — "
    "отрицательные углы. Калибруйте сидя в обычном рабочем положении.":
        "The zone is the range of gaze angles (degrees relative to the camera direction) at which the gaze is "
        "directed at the selected monitor; it is set by calibration (5 dots on the monitor). The camera is above "
        "the screen, so looking down means negative angles. Calibrate sitting in your usual working position.",
    "откалиброван": "calibrated",
    ", основной": ", primary",
    "Должен быть включён хотя бы один монитор.": "At least one monitor must be enabled.",
    "Мониторы не обнаружены — используется зона по умолчанию.": "No monitors detected — the default zone is used.",
    "зона по умолчанию — рекомендуется калибровка": "default zone — calibration recommended",
    "мимо мониторов": "past the monitors",
    "нужна калибровка": "calibration needed",
    "не контролируется": "not monitored",
    "на исключённом мониторе {name}": "on the excluded monitor {name}",
    "на мониторе {name}": "on monitor {name}",
    # ------------------------------------------------------------ DEEPX DX-M1M
    'DEEPX DX-M1M: {why}{board}; модели .dxnn: {n} из {total}':
        'DEEPX DX-M1M: {why}{board}; .dxnn models: {n} of {total}',
    ' — запасной ускоритель, когда встроенный NPU загружен':
        ' — standby accelerator for when the built-in NPU is busy',
    'не найдена libdxrt.so (DX-RT 3.5 или новее)': 'libdxrt.so not found (DX-RT 3.5 or newer)',
    'плата DEEPX не найдена (нет /dev/dxrt0 — драйвер dxrt_driver не загружен)':
        'DEEPX board not found (no /dev/dxrt0 — the dxrt_driver driver is not loaded)',
    'DX-RT не видит устройство (проверьте службу dxrt.service)':
        'DX-RT does not see the device (check the dxrt.service service)',
    '{name}: размер входа {got} байт, модель ожидает {need}':
        '{name}: input size {got} bytes, the model expects {need}',
    '{name}: нет результата': '{name}: no result',
    'Встроенный NPU загружен другими программами (≈{load:.0f}%) — поиск и распознавание лиц переведены на DX-M1M':
        'The built-in NPU is busy with other programs (≈{load:.0f}%) — face detection and recognition moved to the DX-M1M',
    'Встроенный NPU освободился (≈{load:.0f}%) — нейросети возвращены на NPU RK3588':
        'The built-in NPU is free again (≈{load:.0f}%) — neural networks moved back to the RK3588 NPU',
    'нет файлов моделей .{ext} (их устанавливает install.sh)':
        'no .{ext} model files (install.sh installs them)',
    'Автоматически (встроенный NPU, DX-M1M — в резерве)': 'Automatic (built-in NPU, DX-M1M in reserve)',
    'Только встроенный NPU RK3588': 'Built-in RK3588 NPU only',
    'Только DEEPX DX-M1M': 'DEEPX DX-M1M only',
    'Переносить работу на DX-M1M, когда встроенный NPU загружен':
        'Move work to the DX-M1M when the built-in NPU is busy',
    'Порог загрузки встроенного NPU:': 'Built-in NPU load threshold:',
    'Встроенный нейропроцессор (NPU RK3588)': 'Built-in neural processor (RK3588 NPU)',
    'Ускоритель DEEPX DX-M1M': 'DEEPX DX-M1M accelerator',
    'Загрузка NPU другими программами:': 'NPU load by other programs:',
    'прошивка {fw}': 'firmware {fw}',
    'Загрузка ядер NPU:': 'NPU core load:',
    'Загрузка, 2 мин:': 'Load, 2 min:',
    'Температура:': 'Temperature:',
    'Занятость программой:': 'Time used by the program:',
    'используется — нейросети выполняются на встроенном NPU':
        'in use — neural networks run on the built-in NPU',
    'вся система: {cores}': 'whole system: {cores}',
    'не обнаружен (плата DEEPX не установлена или драйвер dxrt_driver не загружен)':
        'not detected (no DEEPX board installed or the dxrt_driver driver is not loaded)',
    '{cores} (служба dxrtd не запущена)': '{cores} (the dxrtd service is not running)',
    'частота ядер: {v} МГц': 'core clock: {v} MHz',
    'память: занято {used:.0f} МБ из {total:.2f} ГБ': 'memory: {used:.0f} MB used of {total:.2f} GB',
    'в резерве — встроенный NPU загружен другими программами, нейросети выполняются на DX-M1M':
        'in reserve — the built-in NPU is busy with other programs, neural networks run on the DX-M1M',
    '≈{v:.0f}% (оценка по задержке вызовов)': '≈{v:.0f}% (estimated from call latency)',
    'нет данных (точная загрузка — только с правами администратора)':
        'no data (the exact load requires root privileges)',
    'недоступен ({why})': 'unavailable ({why})',
    'напряжение: {v} мВ': 'voltage: {v} mV',
    'доступен, но не используется (в настройках выбран другой ускоритель или ошибка: {err})':
        'available but not used (another accelerator is selected in the settings, or error: {err})',
    'используется — нейросети выполняются на DX-M1M': 'in use — neural networks run on the DX-M1M',
    ' (ядра отключены в простое)': ' (cores are powered down when idle)',
    'в резерве, модели загружены — встроенный NPU недавно был загружен; через минуту простоя модели выгрузятся и ядра обесточатся':
        'in reserve, models loaded — the built-in NPU was busy recently; after a minute idle the models are unloaded and the cores powered down',
    'в резерве — модели не загружены, ядра NPU обесточены; включится за ~0,1 с, если встроенный NPU загрузят другие программы':
        'in reserve — no models loaded, NPU cores powered down; takes over in ~0.1 s if other programs load the built-in NPU',
    'исправен, но не используется программой ({why})': 'working, but not used by the program ({why})',
    'так выбрано в настройках': 'as selected in the settings',
    'Поиск, распознавание лиц и оценка взгляда выполняются на нейроускорителе, а не на процессоре: на встроенном NPU RK3588 или на плате DEEPX DX-M1M. «Автоматически» — встроенный NPU; если другие программы загрузят его выше порога, работа перейдёт на DX-M1M и вернётся, когда NPU освободится (вдвое ниже порога). Если ускорителей нет, программа сама работает на CPU.':
        'Face detection, recognition and gaze estimation run on a neural accelerator instead of the CPU: the built-in RK3588 NPU or the DEEPX DX-M1M board. “Automatic” — the built-in NPU; if other programs load it above the threshold, work moves to the DX-M1M and returns when the NPU is free again (below half the threshold). Without accelerators the program automatically uses the CPU.',
    "{model}: нет {tail} (выходные слои модели) — переустановите модели":
        "{model}: {tail} is missing (output layers of the model) — reinstall the models",
}
