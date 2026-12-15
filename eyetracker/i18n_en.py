"""Английские переводы строк интерфейса (ключ — исходный русский текст).

Полнота проверяется тестом tests/test_i18n.py; список строк — scripts/i18n_keys.py.
"""

EN = {
    # ------------------------------------------------------------ общее
    "CAMAI бдительность": "CAMAI vigilance",
    "да": "yes",
    "нет": "no",
    "все": "all",
    "Автоматически": "Automatic",
    "Удалить": "Delete",
    "Состояние": "Status",
    "Состояние:": "Status:",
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
    "мигающая рамка": "blinking frame",
    "звуковой сигнал": "sound alert",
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
    "Контроль приостановлен на {n} мин": "Monitoring paused for {n} min",
    "Контроль возобновлён": "Monitoring resumed",
    "В базу авторизованных лиц добавлено лицо": "A face was added to the authorized faces database",
    "Из базы авторизованных лиц удалено лицо «{name}»": "Face “{name}” was removed from the authorized faces database",
    "Журнал событий очищен администратором": "Event log cleared by the administrator",
    "Учётные данные администратора изменены": "Administrator credentials changed",
    "Не удалось заблокировать экран: нет подходящей команды": "Could not lock the screen: no suitable command",

    # ------------------------------------------------------------- трей
    "Запуск…": "Starting…",
    "Приостановить контроль": "Pause Monitoring",
    "Возобновить контроль": "Resume Monitoring",
    "Ошибка: {msg}": "Error: {msg}",
    "Камера: {msg}": "Camera: {msg}",
    "Пауза ({n} мин)": "Paused ({n} min)",
    "перед экраном никого нет": "nobody in front of the screen",
    "контроль не ведётся": "monitoring is off",
    "не анализируется (пауза)": "not analysed (paused)",
    "остановлена на время паузы": "stopped while paused",
    "Контроль на паузе — кадры не анализируются": "Monitoring is paused — frames are not analysed",
    "работает: {fps:.1f} кадр/с с камеры, анализ на паузе": "working: {fps:.1f} fps from the camera, analysis paused",
    "пауза": "paused",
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
    "Qt: НЕ УСТАНОВЛЕН (нужен python3-pyqt6, python3-pyqt5 или PySide6)":
        "Qt: NOT INSTALLED (python3-pyqt6, python3-pyqt5 or PySide6 is required)",
    "  KDE Plasma 6: для оформления окон как у рабочего стола установите python3-pyqt6 (sudo apt install python3-pyqt6)":
        "  KDE Plasma 6: install python3-pyqt6 for windows styled like the desktop (sudo apt install python3-pyqt6)",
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
    "Точка {i} из {n}": "Point {i} of {n}",

    # ------------------------------------------------------- вход в настройки
    "Пароль:": "Password:",
    "Новый пароль:": "New password:",

    # ------------------------------------------------------- добавление лица
    "Лицо не найдено": "No face found",
    "В кадре несколько лиц — должен быть только один человек": "Several faces in view — there must be only one person",
    "Лицо слишком мелкое — подойдите ближе к камере": "The face is too small — move closer to the camera",
    "Нет изображения с камеры": "No camera image",
    "Не удалось открыть изображение": "Could not open the image",
    "Изображения": "Images",
    "Образец {n} снят": "Sample {n} captured",
    "Съёмка завершена": "Capture complete",
    "Образцы похожи на «{name}» (сходство {score:.2f}). Всё равно сохранить?":
        "The samples look like “{name}” (similarity {score:.2f}). Save anyway?",

    # ------------------------------------------------------- окно настроек
    "Общие": "General",
    "Камера": "Camera",
    "Уведомления": "Notifications",
    "Диагностика": "Diagnostics",
    "Учётная запись": "Account",

    "Как в системе": "System default",
    "Белые (для тёмной темы)": "White (for a dark theme)",
    "Чёрные (для светлой темы)": "Black (for a light theme)",
    "Ядро 0": "Core 0",
    "Ядро 1": "Core 1",
    "Ядро 2": "Core 2",
    "Приоритет (nice):": "Priority (nice):",
    "Хранить события:": "Keep events for:",

    "Источник:": "Source:",
    "Поворот:": "Rotation:",

    "Добавить лицо…": "Add Face…",
    "Добавить образцы…": "Add Samples…",
    "Переименовать…": "Rename…",
    "Переименовать": "Rename",
    "Имя:": "Name:",
    "Распознавание": "Recognition",

    "Способ блокировки": "Locking Method",
    "Своя команда": "Custom command",
    "Команда:": "Command:",
    "Заблокировать экран сейчас?": "Lock the screen now?",

    "Допуск:": "Tolerance:",
    "Коэффициент поворота глаз:": "Eye rotation factor:",
    "Сейчас:": "Now:",
    "Калибровка не выполнена": "Calibration failed",
    "Толщина:": "Thickness:",
    "Цвет:": "Color:",
    "Период мигания:": "Blink period:",
    "Показать рамку": "Show Border",
    "Скрыть": "Hide",
    "Звуковой сигнал": "Sound Signal",
    "Сигнал:": "Sound:",
    "Пауза между повторами:": "Pause between repeats:",
    "Громкость:": "Volume:",

    "Куда направлять события": "Where to send events",
    "Событие": "Event",
    "В журнал": "To Log",
    "Сохранять снимок с камеры для событий в журнале": "Save a camera snapshot for log events",
    "Почтовый сервер (SMTP)": "Mail Server (SMTP)",
    "Сервер:": "Server:",
    "Порт:": "Port:",
    "Шифрование:": "Encryption:",
    "Без шифрования": "No encryption",
    "Отправитель:": "Sender:",
    "Префикс темы:": "Subject prefix:",
    "Прикладывать снимок с камеры к письму": "Attach a camera snapshot to the email",
    "Отправить тестовое письмо": "Send Test Email",
    "Тестовое письмо": "Test email",
    "Это тестовое письмо программы {app}.": "This is a test email from {app}.",
    "Отчёт по расписанию": "Scheduled Report",
    "Ежедневно в указанное время": "Daily at the specified times",
    "Интервал:": "Interval:",
    "Отправлять отчёт, даже если новых событий нет": "Send the report even if there are no new events",
    "Следующий отчёт:": "Next report:",
    "Отправить отчёт сейчас": "Send Report Now",

    "Все события": "All events",
    "Обновить": "Refresh",
    "Время": "Time",
    "Категория": "Category",
    "Удалить все события из журнала?": "Delete all events from the log?",



    # ---------------------------------------------------- диагностика
    "повышенная нагрузка": "elevated load",
    "высокая нагрузка": "high load",
    "Программа:": "Program:",
    "Вся система:": "Whole system:",
    "Ядра:": "Cores:",
    "Занятость NPU программой:": "NPU time used by the program:",
    "Подкачка (swap):": "Swap:",
    "Температура": "Temperature",
    "Датчики температуры недоступны": "Temperature sensors are unavailable",
    "Камера и обработка": "Camera & Processing",
    "Камера:": "Camera:",
    "Время обработки кадра:": "Frame processing time:",
    "Свободно на диске:": "Free disk space:",
    "Почта:": "Mail:",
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
        "Program data (models, faces, log, snapshots): {mb:.0f} MB; running for {uptime}",
    "в очереди писем: {n}; последняя ошибка: {err}": "emails queued: {n}; last error: {err}",
    "макс. {value:.1f}": "max {value:.1f}",

    # --------------------------------------------------------- справка
    "Русский": "Русский",          # название языка показывается на нём самом
    "По умолчанию: {value}": "Default: {value}",
    "включено": "on",
    "выключено": "off",
    "не задано": "not set",
    "Ничего не найдено": "Nothing found",

    # --------------------------------------------------------- мониторы
    "Мониторы": "Monitors",
    "Конфигурация мониторов: {n} — {names}.": "Monitor configuration: {n} — {names}.",
    "Изменилась конфигурация мониторов: {n} — {names}": "The monitor configuration changed: {n} — {names}",
    "Позже": "Later",
    "Выполнена калибровка взгляда: {names}": "Gaze calibration completed: {names}",
    "Пока калибровка не выполнена, контроль взгляда приостановлен.":
        "Until calibration is done, gaze control is paused.",
    "контроль взгляда приостановлен: нужна калибровка мониторов": "gaze control paused: monitor calibration needed",
    "Монитор {i} из {n}: {name}": "Monitor {i} of {n}: {name}",
    "Калибровать выбранный…": "Calibrate Selected…",
    "откалиброван": "calibrated",
    ", основной": ", primary",
    "Мониторы не обнаружены — используется зона по умолчанию.": "No monitors detected — the default zone is used.",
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
    'Переносить работу на DX-M1M, когда встроенный NPU загружен':
        'Move work to the DX-M1M when the built-in NPU is busy',
    'Порог загрузки встроенного NPU:': 'Built-in NPU load threshold:',
    'Встроенный нейропроцессор (NPU RK3588)': "Built-in Neural Processor (RK3588 NPU)",
    'Ускоритель DEEPX DX-M1M': "DEEPX DX-M1M Accelerator",
    'Загрузка NPU другими программами:': 'NPU load by other programs:',
    'прошивка {fw}': 'firmware {fw}',
    'Загрузка ядер NPU:': 'NPU core load:',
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
    "{model}: нет {tail} (выходные слои модели) — переустановите модели":
        "{model}: {tail} is missing (output layers of the model) — reinstall the models",
    # ------------------------------------------------------------ окно программы по руководству KDE
    "Контроль":
        "Monitoring",
    "Оповещения":
        "Reporting",
    "Система":
        "System",
    "Блокировка экрана":
        "Screen Locking",
    "Контроль взгляда":
        "Gaze Monitoring",
    "Авторизованные лица":
        "Authorized Faces",
    "Почта":
        "Email",
    "Журнал событий":
        "Event Log",
    "Производительность":
        "Performance",
    "Память":
        "Memory",
    "Процессор":
        "Processor",
    "Настройки":
        "Settings",
    "Страницы":
        "Pages",
    "Справка":
        "Help",
    "Калибровать мониторы":
        "Calibrate Monitors",
    "Калибровать":
        "Calibrate",
    "Открыть окно программы…":
        "Open Program Window…",
    "Открыть окно программы":
        "Open Program Window",
    "Завершить работу…":
        "Quit…",
    "Завершить работу программы":
        "Quit the Program",
    "Завершить работу программы…":
        "Quit the Program…",
    "Завершить работу программы?":
        "Quit the program?",
    "Завершить работу":
        "Quit",
    "Приостановить контроль на {n} мин":
        "Pause Monitoring for {n} min",
    "На {n} мин":
        "For {n} Minutes",
    "Войти как администратор":
        "Sign In as Administrator",
    "Войти":
        "Sign In",
    "Задать имя и пароль администратора":
        "Set Administrator Name and Password",
    "Сменить имя и пароль":
        "Change Name and Password",
    "Сменить имя и пароль…":
        "Change Name and Password…",
    "Добавить лицо":
        "Add Face",
    "Добавить образцы: {name}":
        "Add Samples: {name}",
    "Добавить фотографии":
        "Add Photos",
    "Добавить фотографии…":
        "Add Photos…",
    "Сохранить образцы":
        "Save Samples",
    "Сохранить":
        "Save",
    "Снять с камеры":
        "Capture from Camera",
    "Начать заново":
        "Start Over",
    "Удалить лицо":
        "Delete Face",
    "Удалить…":
        "Delete…",
    "Добавить звук":
        "Add Sound",
    "Добавить звук…":
        "Add Sound…",
    "Удалить звук":
        "Delete Sound",
    "Экспортировать журнал":
        "Export Log",
    "Экспортировать в CSV…":
        "Export to CSV…",
    "Очистить журнал":
        "Clear Log",
    "Очистить журнал…":
        "Clear Log…",
    "Удалить события":
        "Delete Events",
    "Заблокировать экран":
        "Lock Screen",
    "Заблокировать":
        "Lock",
    "Заблокировать экран для проверки…":
        "Lock Screen to Test…",
    "Выбрать цвет рамки":
        "Choose Border Color",
    "Снимок: {event}":
        "Snapshot: {event}",
    "Калибровать все…":
        "Calibrate All…",
    "Калибровать…":
        "Calibrate…",
    "Сбросить калибровку":
        "Reset Calibration",
    "Показать мигающую":
        "Show Blinking",
    "Прослушать":
        "Play",
    "Остановить":
        "Stop",
    "Закрыть":
        "Close",
    "Пояснение":
        "Explanation",
    "Показать пароль":
        "Show Password",
    "Скрыть пароль":
        "Hide Password",
    "Возобновить":
        "Resume",
    "Повторить":
        "Try Again",
    "Открыть диагностику":
        "Open Diagnostics",
    "Открыть состояние":
        "Open Status",
    "Перейти к настройке":
        "Go to Settings",
    "Настроить почту":
        "Configure Email",
    "Настроить камеру":
        "Configure Camera",
    "Сразу на почту":
        "Email Now",
    "В отчёт":
        "To Report",
    "Когда блокировать экран":
        "When to Lock the Screen",
    "Когда взгляд не на экране":
        "When the Gaze Leaves the Screen",
    "Что считать взглядом мимо экрана":
        "What Counts as Looking Away",
    "Зона взгляда выбранного монитора":
        "Gaze Zone of the Selected Monitor",
    "Рамка по краю экрана":
        "Screen Border",
    "Письма":
        "Messages",
    "Интерфейс":
        "Interface",
    "Нейросети":
        "Neural Networks",
    "Частота анализа":
        "Analysis Rate",
    "Считать, что человек ушёл, через:":
        "Consider the person gone after:",
    "Если перед экраном никого нет":
        "If nobody is in front of the screen",
    "Через:":
        "After:",
    "Если перед экраном нет авторизованного лица":
        "If no authorized face is in front of the screen",
    "Если появилось постороннее лицо":
        "If a stranger’s face appears",
    "Если виден дольше:":
        "If visible longer than:",
    "Способ:":
        "Method:",
    "Повторно блокировать через:":
        "Lock again after:",
    "Блокировать экран:":
        "Lock the screen:",
    "Следить, чтобы авторизованный пользователь смотрел на экран":
        "Check that the authorized user is looking at the screen",
    "Мигать рамкой через:":
        "Blink the border after:",
    "Включить звуковой сигнал через:":
        "Play a sound signal after:",
    "Отправить письмо через:":
        "Send email after:",
    "Считать, что взгляд вернулся, через:":
        "Consider the gaze returned after:",
    "Взгляд не на экране, если:":
        "The gaze is off the screen if:",
    "Лицо пропало из кадра (человек отвернулся)":
        "The face left the frame (the person turned away)",
    "Глаза закрыты":
        "The eyes are closed",
    "Мониторы для контроля взгляда":
        "Monitors for gaze monitoring",
    "По горизонтали:":
        "Horizontal:",
    "По вертикали:":
        "Vertical:",
    "По горизонтали, от":
        "Horizontal, from",
    "По горизонтали, до":
        "Horizontal, to",
    "По вертикали, от":
        "Vertical, from",
    "По вертикали, до":
        "Vertical, to",
    "Порог сходства:":
        "Similarity threshold:",
    "Порог обнаружения лица:":
        "Face detection threshold:",
    "Минимальный размер лица:":
        "Minimum face size:",
    "Перепроверять известные лица каждые:":
        "Recheck known faces every:",
    "Отправлять:":
        "Send:",
    "Через равные промежутки":
        "At regular intervals",
    "Время:":
        "Time:",
    "Имя пользователя:":
        "User name:",
    "Получатели:":
        "Recipients:",
    "Язык:":
        "Language:",
    "Значок в системном лотке:":
        "System tray icon:",
    "Только когда требуется внимание":
        "Only when attention is needed",
    "Всегда":
        "Always",
    "Цвет значков:":
        "Icon color:",
    "Запуск:":
        "Startup:",
    "Запускать при входе в систему":
        "Start at login",
    "Бессрочно":
        "Forever",
    "Способ захвата:":
        "Capture method:",
    "Разрешение:":
        "Resolution:",
    "Ширина":
        "Width",
    "Высота":
        "Height",
    "Частота кадров:":
        "Frame rate:",
    "Отражать по горизонтали":
        "Mirror horizontally",
    "Выполнять на:":
        "Run on:",
    "Встроенный NPU RK3588":
        "Built-in RK3588 NPU",
    "DEEPX DX-M1M":
        "DEEPX DX-M1M",
    "Ядро встроенного NPU:":
        "Built-in NPU core:",
    "Точно оценивать взгляд по радужке":
        "Estimate the gaze precisely from the iris",
    "Перед экраном есть люди:":
        "Someone in front of the screen:",
    "Перед экраном никого нет:":
        "Nobody in front of the screen:",
    "Оценка взгляда без тревоги:":
        "Gaze estimation without alarm:",
    "Просматривать весь кадр каждые:":
        "Scan the whole frame every:",
    "Ширина кадра для поиска лиц:":
        "Frame width for face detection:",
    "Ядра процессора:":
        "Processor cores:",
    "Все ядра":
        "All cores",
    "Имя администратора:":
        "Administrator name:",
    "Ещё раз:":
        "Repeat:",
    "Перед экраном:":
        "In front of the screen:",
    "Взгляд:":
        "Gaze:",
    "Обработка:":
        "Processing:",
    "Программа за 2 мин:":
        "Program, last 2 min:",
    "Загрузка за 2 мин:":
        "Load, last 2 min:",
    "Показывать":
        "Show",
    "Искать":
        "Search",
    "Иванов Иван Иванович":
        "Jane Doe",
    "Образцов: %v из %m":
        "Samples: %v of %m",
    "Изображение с камеры":
        "Camera image",
    "Звуковые файлы":
        "Sound files",
    "Общее состояние: {state}.":
        "Overall status: {state}.",
    "Цвет шкалы: зелёный — норма, оранжевый — повышенная нагрузка, красный — высокая. Данные обновляются раз в секунду, пока открыта эта страница.":
        "Bar color: green — normal, orange — elevated load, red — high. The data is updated every second while this page is open.",
    "не работает: {msg}":
        "not working: {msg}",
    "Сядьте перед экраном так, как обычно работаете, и во время съёмки медленно поворачивайте голову немного влево, вправо, вверх и вниз. В кадре должен быть только один человек.":
        "Sit in front of the screen the way you usually work, and while capturing slowly turn your head a little left, right, up and down. Only one person must be in the frame.",
    "Не удалось обработать фотографии: {err}":
        "Could not process the photos: {err}",
    "Образцы сильно отличаются друг от друга. Всё равно сохранить?":
        "The samples differ a lot from each other. Save anyway?",
    "Возможно, в кадр попали разные люди. Надёжнее нажать «Начать заново» и снять образцы ещё раз.":
        "Perhaps different people were in the frame. It is safer to click “Start Over” and capture the samples again.",
    "Не использованы фотографии (выберите другие):":
        "These photos were not used (choose others):",
    "Выберите раздел или параметр слева либо воспользуйтесь поиском. Подсказка по параметру появляется и при наведении на него указателя, а клавиша F1 и кнопка «Справка» открывают раздел о текущей странице.":
        "Choose a section or setting on the left, or use the search. A tip for a setting also appears when you hover over it, and the F1 key and the “Help” button open the section about the current page.",
    "Введите имя и пароль администратора программы.":
        "Enter the program administrator’s name and password.",
    "Пароли не совпадают.":
        "The passwords do not match.",
    "Первый запуск: задайте имя и пароль администратора. Они понадобятся, чтобы открыть окно программы, приостановить контроль или завершить работу программы.":
        "First start: set the administrator name and password. They are needed to open the program window, pause monitoring or quit the program.",
    "На время паузы экран не блокируется и взгляд не контролируется. Приостановка записывается в журнал.":
        "While paused, the screen is not locked and the gaze is not monitored. The pause is recorded in the log.",
    "Столько времени лица не должно быть видно — короткие пропадания не считаются.":
        "The face must be missing this long — brief losses do not count.",
    "Второе и третье условия работают, только если есть хотя бы одно авторизованное лицо. Блокировка при постороннем срабатывает, даже если рядом авторизованный пользователь.":
        "The second and third conditions work only if there is at least one authorized face. Locking on a stranger works even if an authorized user is nearby.",
    "Автоматически: loginctl, D-Bus, xflock4 и другие известные команды.":
        "Automatic: loginctl, D-Bus, xflock4 and other known commands.",
    "Если после разблокировки причина блокировки сохраняется.":
        "If the reason for locking persists after unlocking.",
    "Время отсчитывается с момента, когда взгляд ушёл с экрана. Когда взгляд возвращается, рамка и звук выключаются.":
        "Time is counted from the moment the gaze leaves the screen. When the gaze returns, the border and sound turn off.",
    "Отметьте мониторы, на которых контролируется взгляд. Взгляд на монитор без отметки считается взглядом мимо экрана.":
        "Check the monitors where the gaze is monitored. Looking at an unchecked monitor counts as looking away.",
    "Углы взгляда относительно направления на камеру. Камера над экраном, поэтому взгляд вниз — отрицательные углы. Зону задаёт калибровка: 5 точек на мониторе.":
        "Gaze angles relative to the direction to the camera. The camera is above the screen, so looking down gives negative angles. The zone is set by calibration: 5 points on the monitor.",
    "Файлы WAV, OGG, MP3 и FLAC (для MP3 нужен ffplay или mpv).":
        "WAV, OGG, MP3 and FLAC files (MP3 needs ffplay or mpv).",
    "Авторизованных лиц нет":
        "No Authorized Faces",
    "Пока список пуст, не работают блокировка при отсутствии авторизованного лица, блокировка при постороннем лице и контроль взгляда.":
        "While the list is empty, locking when no authorized face is present, locking on a stranger and gaze monitoring do not work.",
    "Выше — строже: меньше ложных «своих», но чаще «посторонний». Обычно 0,36–0,45.":
        "Higher is stricter: fewer false matches, but more “stranger” results. Usually 0.36–0.45.",
    "Лица мельче учитываются только как присутствие человека.":
        "Smaller faces only count as a person being present.",
    "Часы и минуты через запятую.":
        "Hours and minutes, separated by commas.",
    "Адреса через запятую.":
        "Addresses separated by commas.",
    "Требуется внимание: тревога, посторонний, пауза или ошибка. Окно программы всегда можно открыть из меню приложений.":
        "Attention is needed on an alarm, a stranger, a pause or an error. The program window can always be opened from the application menu.",
    "Номер камеры, устройство или конвейер GStreamer (для MIPI-камеры).":
        "Camera number, device or GStreamer pipeline (for a MIPI camera).",
    "Изменения камеры вступают в силу после нажатия «Применить».":
        "Camera changes take effect after clicking “Apply”.",
    "Поиск и распознавание лиц и оценка взгляда выполняются на нейроускорителе, чтобы не занимать процессор другим программам.":
        "Face detection, recognition and gaze estimation run on a neural accelerator to keep the processor free for other programs.",
    "Автоматически: встроенный NPU, а если другие программы загрузят его выше порога — DX-M1M. Без ускорителей — процессор.":
        "Automatic: the built-in NPU, or the DX-M1M if other programs load it above the threshold. Without accelerators — the processor.",
    "Когда показана рамка — на каждом кадре, чтобы она сразу исчезала.":
        "While the border is shown — on every frame, so that it disappears at once.",
    "Между полными просмотрами лицо ищется только рядом с уже найденными лицами.":
        "Between full scans, faces are searched for only near the faces already found.",
    "auto — только энергоэффективные ядра (на RK3588 — A55, cpu0–3); номера через запятую или диапазон, например 0-3.":
        "auto — only the energy-efficient cores (A55, cpu0–3 on the RK3588); numbers separated by commas or a range, for example 0-3.",
    "Ядра и приоритет применяются после перезапуска программы.":
        "Cores and priority are applied after the program restarts.",
    "Имя и пароль нужны, чтобы открыть это окно, приостановить контроль и завершить работу программы. Пароль хранится в виде хеша PBKDF2-SHA256.":
        "The name and password are needed to open this window, pause monitoring and quit the program. The password is stored as a PBKDF2-SHA256 hash.",
    "Чтобы отправлять письмо, отметьте «Сразу на почту» для контроля взгляда на странице «Уведомления».":
        "To send an email, check “Email Now” for gaze monitoring on the “Notifications” page.",
    "никого нет":
        "nobody",
    "{fps:.1f} кадр/с; нейросети: {acc}":
        "{fps:.1f} fps; neural networks: {acc}",
    "Экран перестанет блокироваться, а взгляд — контролироваться до следующего запуска.":
        "The screen will not be locked and the gaze will not be monitored until the next start.",
    "Монитор откалиброван.":
        "The monitor is calibrated.",
    "Монитор не откалиброван — показана зона по умолчанию.":
        "The monitor is not calibrated — the default zone is shown.",
    "Откалиброваны мониторы: {names}. Нажмите «Применить», чтобы сохранить.":
        "Calibrated monitors: {names}. Click “Apply” to save.",
    "Удалить «{name}» из авторизованных лиц?":
        "Delete “{name}” from the authorized faces?",
    "Образцы лица будут удалены. Чтобы вернуть лицо, его придётся снять заново.":
        "The face samples will be deleted. To restore the face, it will have to be captured again.",
    "Выполняется…":
        "Working…",
    "Снимки с камеры тоже будут удалены. Очистка журнала сама записывается в журнал.":
        "Camera snapshots will be deleted too. Clearing the log is itself recorded in the log.",
    "Событий нет":
        "No Events",
    "Показаны последние 2000 событий. Двойной щелчок по событию со значком снимка открывает снимок с камеры.":
        "The last 2000 events are shown. Double-click an event with a snapshot icon to open the camera snapshot.",
    "Укажите команду блокировки или выберите способ «Автоматически».":
        "Enter a lock command or choose the “Automatic” method.",
    "Письма не отправляются: не указан почтовый сервер или получатели. До настройки события для отчёта накапливаются в журнале.":
        "Emails are not sent: the mail server or recipients are missing. Until then, report events are collected in the log.",
    "Почта не настроена — письма не отправляются.":
        "Email is not configured — no emails are sent.",
    "Контроль не работает: {msg}":
        "Monitoring is not working: {msg}",
    "нужна калибровка мониторов":
        "monitor calibration is needed",
    "Хотя бы один монитор должен быть отмечен: иначе взгляд всегда будет «мимо экрана».":
        "At least one monitor must be checked: otherwise the gaze will always be “off the screen”.",
    "Калибровать нельзя: камера не работает или контроль приостановлен.":
        "Cannot calibrate: the camera is not working or monitoring is paused.",
    "Калибровка не выполнена: нет подходящих мониторов.":
        "Calibration failed: no suitable monitors.",
    "Удалить звук «{name}»?":
        "Delete the sound “{name}”?",
    "{name}\nобразцов: {n}":
        "{name}\nsamples: {n}",
    "Модели распознавания лиц не загружены — добавить лицо нельзя.":
        "Face recognition models are not loaded — a face cannot be added.",
    "Укажите почтовый сервер и получателей.":
        "Enter the mail server and recipients.",
    "Письмо отправлено. Проверьте почтовый ящик получателя.":
        "The email was sent. Check the recipient’s mailbox.",
    "Чтобы продолжить работу, экран нужно будет разблокировать паролем пользователя.":
        "To continue working, the screen will have to be unlocked with the user’s password.",
    "Имя и пароль изменены.":
        "The name and password were changed.",
    "Анализ {fps:.1f} кадр/с · нейросети: {acc} · лиц: {faces} · оценка взгляда: {gaze}":
        "Analysis {fps:.1f} fps · neural networks: {acc} · faces: {faces} · gaze estimation: {gaze}",
    "Камера не работает: {msg}":
        "The camera is not working: {msg}",
    "зона по умолчанию, рекомендуется калибровка":
        "default zone, calibration recommended",
    "Калибровка не выполнена.":
        "Calibration failed.",
    "Не удалось добавить звук: {err}":
        "Could not add the sound: {err}",
    "Не удалось удалить звук: {err}":
        "Could not delete the sound: {err}",
    "Экран заблокирован — способ блокировки работает.":
        "The screen was locked — the locking method works.",
    "Ни одна команда блокировки не сработала. Выберите «Своя команда» и укажите команду блокировки для этого рабочего стола.":
        "No lock command worked. Choose “Custom command” and enter the lock command for this desktop.",
    "Укажите время отчёта, например 09:00, 18:00.":
        "Enter the report time, for example 09:00, 18:00.",
    "Двойной щелчок — открыть снимок":
        "Double-click to open the snapshot",
    "Не удалось сохранить файл: {err}. Выберите другую папку.":
        "Could not save the file: {err}. Choose another folder.",
    "по горизонтали {yaw:+.1f}°, по вертикали {pitch:+.1f}° — {where}{closed}":
        "horizontal {yaw:+.1f}°, vertical {pitch:+.1f}° — {where}{closed}",
    "Контроль приостановлен ещё на {n} мин.":
        "Monitoring is paused for {n} more min.",
    "Контроль взгляда приостановлен: нужна калибровка мониторов.":
        "Gaze monitoring is paused: monitor calibration is needed.",
    "Нет авторизованных лиц — работает только блокировка при отсутствии людей.":
        "No authorized faces — only locking when nobody is present works.",
    "Перед экраном посторонний.":
        "A stranger is in front of the screen.",
    "Взгляд не на экране: {stage}.":
        "The gaze is off the screen: {stage}.",
    "Контроль работает.":
        "Monitoring is working.",
    # ------------------------------------------------------------ сервер событий
    "Сервер событий":
        "Event Server",
    "Камера снова работает":
        "The camera works again",
    "На сервер":
        "To Server",
    "Отправлять события на сервер":
        "Send events to the server",
    "Адрес:":
        "Address:",
    "Идентификатор устройства:":
        "Device ID:",
    "Идентификатор камеры:":
        "Camera ID:",
    "Отправить тестовое событие":
        "Send Test Event",
    "Диск, почта и сервер":
        "Disk, Mail & Server",
    "Сервер событий:":
        "Event server:",
    "отправка выключена":
        "sending is off",
    "отправлено: {sent}; в очереди: {queued}; последняя ошибка: {err}":
        "sent: {sent}; queued: {queued}; last error: {err}",
    "отправлено: {sent}; в очереди: {queued}":
        "sent: {sent}; queued: {queued}",
    "Для контроля взгляда «Сразу на почту» — одно письмо, если взгляд не на экране дольше времени, заданного на странице «Контроль взгляда». «На сервер» действует, если отправка включена на странице «Сервер событий».":
        "For gaze monitoring, “Email Now” sends one email if the gaze stays off the screen longer than the time set on the “Gaze Monitoring” page. “To Server” works if sending is enabled on the “Event Server” page.",
    "Каждое событие уходит отдельным запросом HTTP POST в формате JSON. Какие события отправлять — столбец «На сервер» на странице «Уведомления».":
        "Each event is sent as a separate HTTP POST request in JSON format. Which events to send is set by the “To Server” column on the “Notifications” page.",
    "Сервер":
        "Server",
    "Поле cameraId.":
        "The cameraId field.",
    "Отправка":
        "Sending",
    "Укажите адрес сервера, например http://192.168.52.172:9996/bsai/core/analyzer/event.":
        "Enter the server address, for example http://192.168.52.172:9996/bsai/core/analyzer/event.",
    "сервер недоступен: {err}":
        "server unavailable: {err}",
    "последняя отправка: {t}":
        "last sent: {t}",
    "Сервер принял тестовое событие: {msg}":
        "The server accepted the test event: {msg}",
    "Сервер не принял тестовое событие: {err}. Проверьте адрес и что сервер доступен с этого компьютера.":
        "The server did not accept the test event: {err}. Check the address and that the server is reachable from this computer.",
    "В payload: person_id — имя распознанного лица, «unknown» — лицо не из базы; temp — температура лица с тепловизора; mask — маска на лице (true/false). Пустая строка — значения нет.":
        "In payload: person_id — the name of the recognized face, “unknown” — a face not in the database; temp — face temperature from a thermal camera; mask — a mask on the face (true/false). An empty string means no value.",
    "Типы событий (eventType):":
        "Event types (eventType):",
    "Сервер событий недоступен: {err}. Событий в очереди: {n}.":
        "The event server is unavailable: {err}. Events queued: {n}.",
    "Открыть настройки сервера":
        "Open Server Settings",
    "Модель маски на лице: {where}":
        "Face mask model: {where}",
    "Сервер событий: {state}":
        "Event server: {state}",
    "нет — поле mask будет пустым":
        "none — the mask field will be empty",
    "выключен":
        "off",
    "Поле analyzerId и заголовок запроса Analyzer-Id. Латинские буквы, цифры и знаки . _ : @ -; если не задан — имя компьютера.":
        "The analyzerId field and the Analyzer-Id request header. Latin letters, digits and . _ : @ -; if empty — the computer name.",
    "Идентификатор устройства — только латинские буквы, цифры и знаки . _ : @ - (он передаётся в заголовке запроса Analyzer-Id).":
        "The device ID may contain only Latin letters, digits and . _ : @ - (it is sent in the Analyzer-Id request header).",
    # ------------------------------------------------------------ калибровка с движением головы
    "Для правильного контроля взгляда выполните калибровку каждого монитора, на котором контролируется взгляд ({n}): сначала около 20 секунд движений головой по образцу на экране, затем на каждом мониторе по очереди 5 точек, около 15 секунд на монитор.":
        "For correct gaze monitoring, calibrate each monitor where the gaze is monitored ({n}): first about 20 seconds of head movements following the example on the screen, then 5 dots on each monitor in turn, about 15 seconds per monitor.",
    "Не удалось определить взгляд: лицо не найдено или плохо освещено.":
        "Could not determine the gaze: the face was not found or is poorly lit.",
    "Смотрите, как двигаться":
        "Watch How to Move",
    "Попробуем ещё раз.":
        "Let’s try again.",
    "Калибровка взгляда":
        "Gaze Calibration",
    "Сначала — движения головой: смотрите на точку на лице фигуры и повторяйте её движения.\nПотом — 5 точек на экране: просто смотрите на них.":
        "First — head movements: look at the dot on the figure’s face and repeat its movements.\nThen — 5 dots on the screen: just look at them.",
    "Сядьте в обычное рабочее положение и смотрите на появляющиеся точки — так же, как при работе.":
        "Sit in your usual working position and look at the dots as they appear — the same way you do while working.",
    "Чтобы отменить калибровку, нажмите Esc.":
        "To cancel the calibration, press Esc.",
    "Поворачивайте голову влево и вправо":
        "Turn your head left and right",
    "Наклоняйте голову к левому и правому плечу":
        "Tilt your head to the left and right shoulder",
    "Кивайте: голову вверх и вниз":
        "Nod: head up and down",
    "Глаза — всё время на точке":
        "Keep your eyes on the dot all the time",
    "Осталось {n} с":
        "{n} s left",
    "Взгляд уходил с точки. Двигайте только головой, а глазами всё время смотрите на точку.":
        "The gaze left the dot. Move only your head and keep your eyes on the dot all the time.",
    "Только для мониторов, откалиброванных без движений головой; при новой калибровке подбирается сам.":
        "Only for monitors calibrated without head movements; a new calibration finds it automatically.",
    "поворот":
        "turn",
    "наклон к плечам":
        "tilt to the shoulders",
    "кивок":
        "nod",
    "Не засчитано: {what}. Повторяйте движения за фигурой на экране — сильнее, но плавно, не сводя глаз с точки.":
        "Not counted: {what}. Repeat the movements of the figure on the screen — more widely but smoothly, without taking your eyes off the dot.",
    "Поворот":
        "Turn",
    "Наклон":
        "Tilt",
    "Кивок":
        "Nod",
    # ------------------------------------------------------------ версия 1.10
    "Сигнализация":
        "Alerts",
    "Режим:":
        "Mode:",
    "Комфортный":
        "Comfortable",
    "Рабочий":
        "Working",
    "Параноидальный":
        "Paranoid",
    "Сохранить как режим…":
        "Save as Mode…",
    "Удалить режим…":
        "Delete Mode…",
    "Показать рамку через:":
        "Show the border after:",
    "Копировать пример запроса":
        "Copy Example Request",
    "Очистить очередь…":
        "Clear Queue…",
    "Версия программы:":
        "Program version:",
    "Мягкие пороги: экран блокируется через 3 минуты отсутствия, рамка — через 15 с взгляда мимо экрана, отвернуться или закрыть глаза можно без предупреждений.":
        "Lenient thresholds: the screen locks after 3 minutes of absence, the border appears after 15 s of looking away; you can turn away or close your eyes without warnings.",
    "Настройки по умолчанию: блокировка через минуту отсутствия, рамка — через 5 с взгляда мимо экрана.":
        "Default settings: locking after a minute of absence, the border after 5 s of looking away.",
    "Строгие пороги: блокировка через 20 с отсутствия, посторонний — через 1 с, рамка — через 2 с взгляда мимо экрана; отвернуться или закрыть глаза — уже нарушение.":
        "Strict thresholds: locking after 20 s of absence, a stranger after 1 s, the border after 2 s of looking away; turning away or closing your eyes already counts as a violation.",
    "рамка":
        "border",
    "Взгляд не на экране {sec:.1f} с":
        "The gaze is off the screen for {sec:.1f} s",
    "Что нового":
        "What's New",
    "Версия {version}":
        "Version {version}",
    "Режим контроля":
        "Monitoring Mode",
    "Мониторы, на которых контролируется взгляд, и их калибровка — на странице «Мониторы»; рамка и звуковой сигнал — на странице «Сигнализация».":
        "The monitors where the gaze is monitored and their calibration are on the “Monitors” page; the border and sound signal are on the “Alerts” page.",
    "{version} (Qt {qt}, {api})":
        "{version} (Qt {qt}, {api})",
    "Свой режим.":
        "Your own mode.",
    "Сохранить как режим":
        "Save as Mode",
    "Название режима:":
        "Mode name:",
    "Режим «{name}» сохранён. Нажмите «Применить», чтобы он остался после закрытия окна.":
        "The mode “{name}” was saved. Click “Apply” to keep it after closing the window.",
    "Пример запроса скопирован в буфер обмена (заголовки и тело JSON с текущими настройками).":
        "An example request was copied to the clipboard (headers and JSON body with the current settings).",
    "Очередь событий для сервера очищена администратором: удалено {n}":
        "The event server queue was cleared by the administrator: {n} deleted",
    "Настройки изменены вручную и отличаются от режима — после «Применить» действуют изменённые значения.":
        "The settings were changed by hand and differ from the mode — after “Apply” the changed values are used.",
    "Режим «{name}» встроенный — выберите другое название.":
        "“{name}” is a built-in mode — choose another name.",
    "Удалить режим":
        "Delete Mode",
    "Удалить режим «{name}»?":
        "Delete the mode “{name}”?",
    "Текущие значения настроек не изменятся.":
        "The current setting values will not change.",
    "Очистить очередь":
        "Clear Queue",
    "Удалить из очереди {n} неотправленных событий?":
        "Delete {n} unsent events from the queue?",
    "Очистить":
        "Clear",
    "Эти события не будут отправлены на сервер. В журнале программы они останутся.":
        "These events will not be sent to the server. They stay in the program log.",
    # получение настроек с сервера
    "lock.method=custom без lock.custom_command": "lock.method=custom without lock.custom_command",
    "Адрес сервера настроек:": "Settings server address:",
    "Настройки на сервере не изменились (версия {v})": "The settings on the server have not changed (version {v})",
    "Настройки передаются без шифрования (http://) — в сети их могут подменить\n(например, отключить блокировку экрана). Используйте https:// или доверенную сеть.":
        "Settings travel unencrypted (http://) — they can be tampered with on the network\n"
        "(for example, to turn off screen locking). Use https:// or a trusted network.",
    "Настройки с сервера (версия {v}) совпадают с текущими": "The settings from the server (version {v}) match the current ones",
    "Настройки с сервера отклонены: {reason}": "Settings from the server rejected: {reason}",
    "Настройки с сервера применены (версия {v}, изменено параметров: {n})":
        "Settings from the server applied (version {v}, parameters changed: {n})",
    "Получать настройки с сервера": "Get settings from the server",
    "Получение настроек": "Getting Settings",
    "Получение настроек с сервера выключено.": "Getting settings from the server is off.",
    "Получить настройки сейчас": "Get Settings Now",
    "Последнее обращение:": "Last contact:",
    "При запуске программы и по кнопке ниже: регистрация (POST …/analyzer/connect) и запрос настроек (GET …/analyzer/data). Не меняются с сервера: имя и пароль администратора, база лиц, калибровка мониторов и сами настройки получения.":
        "At program startup and with the button below: registration (POST …/analyzer/connect) and a settings "
        "request (GET …/analyzer/data). The server cannot change the administrator name and password, the face "
        "database, monitor calibration or the retrieval options themselves.",
    "Пусто — тот же сервер, что для событий.": "Empty — the same server as for events.",
    "Регистрация на сервере выполнена": "Registered on the server",
    "Укажите адрес сервера настроек (или сервера событий), например http://192.168.52.172:9996.":
        "Enter the settings server (or event server) address, for example http://192.168.52.172:9996.",
    "настройки для другого устройства: analyzerId={aid}": "settings for another device: analyzerId={aid}",
    "настройки не получены: {err}": "settings not received: {err}",
    "не указан bsaiHost": "bsaiHost is not specified",
    "не указан адрес сервера настроек": "the settings server address is not specified",
    "неверное значение {name}: {value}": "invalid value {name}: {value}",
    "неверный размер или частота кадров камеры": "invalid camera frame size or rate",
    "ответ сервера слишком большой": "the server response is too large",
    "ответ сервера — не JSON": "the server response is not JSON",
    "ответ сервера — не объект JSON": "the server response is not a JSON object",
    "регистрация на {base} не выполнена: {err}": "registration on {base} failed: {err}",
    "Подключиться к серверу": "Connect to Server",
    "Сервер не принял регистрацию ({url}): {err}. Проверьте адрес и что сервер доступен с этого компьютера.":
        "The server did not accept the registration ({url}): {err}. Check the address and that the server is "
        "reachable from this computer.",
    "Регистрация на сервере выполнена: {url}, Analyzer-Id: {aid}, Analyzer-IP: {ip}":
        "Registered on the server: {url}, Analyzer-Id: {aid}, Analyzer-IP: {ip}",
}
