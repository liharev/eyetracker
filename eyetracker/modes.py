"""Режимы контроля: наборы порогов и времени срабатывания (насколько строго следить).

Режим меняет только «строгость» — времена и допуски. Какие правила включены (блокировки, контроль взгляда),
режим не трогает: смена режима не должна неожиданно включать или выключать правила.

Встроенные режимы: «Комфортный», «Рабочий» (= настройки по умолчанию) и «Параноидальный». Пользователь
может сохранить текущие значения как свой режим и удалить свои режимы.
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from .i18n import N_

# параметры режима: «раздел.поле» в Config
FIELDS: Tuple[str, ...] = (
    "presence.leave_debounce_s",
    "presence.absence_timeout_s",
    "authorized.timeout_s",
    "stranger.confirm_s",
    "lock.relock_interval_s",
    "gaze.t1_s",
    "gaze.t2_s",
    "gaze.t3_s",
    "gaze.t4_s",
    "gaze.return_debounce_s",
    "gaze.face_lost_is_away",
    "gaze.eyes_closed_is_away",
    "gaze.zone_margin",
)

DEFAULT = "working"


def _working() -> Dict[str, Any]:
    from .config import Config

    return values_of(Config())


# ключ → (название, описание, значения)
BUILTIN: Dict[str, Tuple[str, str, Dict[str, Any]]] = {
    "comfort": (N_("Комфортный"),
                N_("Мягкие пороги: экран блокируется через 3 минуты отсутствия, рамка — через 15 с взгляда мимо "
                   "экрана, отвернуться или закрыть глаза можно без предупреждений."),
                {"presence.leave_debounce_s": 4.0, "presence.absence_timeout_s": 180.0, "authorized.timeout_s": 30.0,
                 "stranger.confirm_s": 5.0, "lock.relock_interval_s": 60.0, "gaze.t1_s": 15.0, "gaze.t2_s": 30.0,
                 "gaze.t3_s": 45.0, "gaze.t4_s": 300.0, "gaze.return_debounce_s": 0.3, "gaze.face_lost_is_away": False,
                 "gaze.eyes_closed_is_away": False, "gaze.zone_margin": 8.0}),
    "working": (N_("Рабочий"),
                N_("Настройки по умолчанию: блокировка через минуту отсутствия, рамка — через 5 с взгляда мимо "
                   "экрана."),
                {}),          # значения — из Config() (заполняются при первом обращении)
    "paranoid": (N_("Параноидальный"),
                 N_("Строгие пороги: блокировка через 20 с отсутствия, посторонний — через 1 с, рамка — через 2 с "
                    "взгляда мимо экрана; отвернуться или закрыть глаза — уже нарушение."),
                 {"presence.leave_debounce_s": 1.0, "presence.absence_timeout_s": 20.0, "authorized.timeout_s": 3.0,
                  "stranger.confirm_s": 1.0, "lock.relock_interval_s": 5.0, "gaze.t1_s": 2.0, "gaze.t2_s": 4.0,
                  "gaze.t3_s": 6.0, "gaze.t4_s": 20.0, "gaze.return_debounce_s": 0.8, "gaze.face_lost_is_away": True,
                  "gaze.eyes_closed_is_away": True, "gaze.zone_margin": 2.0}),
}


def _get(cfg, field: str):
    section, name = field.split(".")
    return getattr(getattr(cfg, section), name)


def values_of(cfg) -> Dict[str, Any]:
    """Текущие значения параметров режима."""
    return {f: _get(cfg, f) for f in FIELDS}


def apply(cfg, values: Dict[str, Any]) -> None:
    """Записать значения режима в настройки (неизвестные поля пропускаются)."""
    for f, v in values.items():
        if f in FIELDS:
            section, name = f.split(".")
            cur = getattr(getattr(cfg, section), name)
            setattr(getattr(cfg, section), name, bool(v) if isinstance(cur, bool) else type(cur)(v))


def mode_values(cfg, key: str) -> Dict[str, Any]:
    """Значения режима по ключу: встроенный («working», …) или пользовательский («user:Имя»)."""
    if key == "working":
        return _working()
    if key in BUILTIN:
        return dict(BUILTIN[key][2])
    if key.startswith("user:"):
        return dict(cfg.modes.get(key[5:], {}))
    return {}


def all_modes(cfg) -> List[Tuple[str, str, bool]]:
    """[(ключ, название — ключ tr для встроенных, встроенный ли)] в порядке показа."""
    out = [(k, BUILTIN[k][0], True) for k in ("comfort", "working", "paranoid")]
    out += [("user:" + name, name, False) for name in sorted(cfg.modes)]
    return out


def matches(cfg, key: str) -> bool:
    """Совпадают ли текущие настройки со значениями режима (иначе режим «изменён»)."""
    want = mode_values(cfg, key)
    if not want:
        return False
    cur = values_of(cfg)
    for f, v in want.items():
        if f not in cur:
            continue
        a = cur[f]
        if isinstance(a, bool) or isinstance(v, bool):
            if bool(a) != bool(v):
                return False
        elif abs(float(a) - float(v)) > 1e-6:
            return False
    return True
