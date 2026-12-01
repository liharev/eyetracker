"""Несколько мониторов: идентификация, зоны взгляда, необходимость калибровки (без Qt).

Каждый монитор имеет свою зону взгляда (углы относительно камеры), полученную калибровкой
по 5 точкам на этом мониторе. Взгляд относится к ближайшему монитору (в пределах допуска):
включённый монитор — «на экране», исключённый в настройках или никакой — «мимо экрана».
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional

from .config import Config, MonitorConfig
from .vision.gaze import GazeZone


@dataclass
class ScreenInfo:
    key: str                 # устойчивый идентификатор монитора
    name: str                # разъём, например HDMI-A-1
    label: str               # для интерфейса: «HDMI-A-1 — Dell U2419»
    width: int
    height: int
    x: int = 0
    y: int = 0
    primary: bool = False


def screen_key(name: str, manufacturer: str = "", model: str = "", serial: str = "") -> str:
    return "|".join(p.strip() for p in (name, manufacturer, model, serial))


def screen_label(name: str, manufacturer: str = "", model: str = "") -> str:
    product = " ".join(p for p in (manufacturer.strip(), model.strip()) if p)
    return f"{name} — {product}" if product and name else (name or product or "?")


def layout_signature(screens: List[ScreenInfo]) -> str:
    return ";".join(sorted(f"{s.key}@{s.width}x{s.height}+{s.x}+{s.y}" for s in screens))


@dataclass
class MonitorZone:
    key: str
    label: str
    zone: GazeZone
    enabled: bool
    calibrated: bool

    def distance(self, yaw: float, pitch: float) -> float:
        """Расстояние (в градусах) от направления взгляда до зоны; 0 — внутри зоны."""
        z = self.zone
        dx = max(z.yaw_min - yaw, 0.0, yaw - z.yaw_max)
        dy = max(z.pitch_min - pitch, 0.0, pitch - z.pitch_max)
        return math.hypot(dx, dy)


@dataclass
class Resolution:
    zones: List[MonitorZone] = field(default_factory=list)
    needs_calibration: List[ScreenInfo] = field(default_factory=list)   # включённые без калибровки
    suspended: bool = False      # контроль взгляда приостановлен до калибровки
    screens: List[ScreenInfo] = field(default_factory=list)


def zone_of(mc: MonitorConfig, margin: float = 0.0) -> GazeZone:
    return GazeZone(mc.yaw_min, mc.yaw_max, mc.pitch_min, mc.pitch_max, margin)


def calibration_valid(mc: Optional[MonitorConfig], s: ScreenInfo) -> bool:
    """Калибровка действительна, если монитор тот же и его размер не менялся."""
    return bool(mc and mc.calibrated and (mc.width, mc.height) == (s.width, s.height))


def sync_entries(cfg: Config, screens: List[ScreenInfo]) -> bool:
    """Записи о подключённых мониторах (новые — включены); перенос калибровки версии 1.3;
    хотя бы один подключённый монитор всегда включён. True — если настройки изменились."""
    g = cfg.gaze
    changed = False
    if not g.monitors and g.calibrated and screens:
        main = next((s for s in screens if s.primary), screens[0])
        g.monitors[main.key] = MonitorConfig(main.label, main.width, main.height, True, True, g.zone_yaw_min,
                                             g.zone_yaw_max, g.zone_pitch_min, g.zone_pitch_max)
        changed = True
    for s in screens:
        mc = g.monitors.get(s.key)
        if mc is None:
            g.monitors[s.key] = MonitorConfig(label=s.label, yaw_min=g.zone_yaw_min, yaw_max=g.zone_yaw_max,
                                              pitch_min=g.zone_pitch_min, pitch_max=g.zone_pitch_max)
            changed = True
        elif mc.label != s.label:
            mc.label = s.label
            changed = True
    if screens and not any(g.monitors[s.key].enabled for s in screens):
        main = next((s for s in screens if s.primary), screens[0])
        g.monitors[main.key].enabled = True
        changed = True
    return changed


def resolve(cfg: Config, screens: List[ScreenInfo]) -> Resolution:
    """Зоны подключённых мониторов и признак приостановки контроля взгляда."""
    g = cfg.gaze
    res = Resolution(screens=list(screens))
    if not screens:      # мониторы неизвестны (нет графического сеанса) — одна зона по умолчанию
        res.zones = [MonitorZone("", "", GazeZone(g.zone_yaw_min, g.zone_yaw_max, g.zone_pitch_min, g.zone_pitch_max),
                                 True, g.calibrated)]
        return res
    single = len(screens) == 1
    for s in screens:
        mc = g.monitors.get(s.key) or MonitorConfig(label=s.label)
        valid = calibration_valid(mc, s)
        if mc.enabled and not valid:
            res.needs_calibration.append(s)
        if valid:
            res.zones.append(MonitorZone(s.key, s.label, zone_of(mc), mc.enabled, True))
        elif single:
            # один монитор без калибровки — зона по умолчанию (как в версиях с одним монитором)
            res.zones.append(MonitorZone(s.key, s.label, GazeZone(g.zone_yaw_min, g.zone_yaw_max, g.zone_pitch_min,
                                                                  g.zone_pitch_max), mc.enabled, False))
    res.suspended = not single and bool(res.needs_calibration)
    return res


def classify(zones: List[MonitorZone], yaw: float, pitch: float, margin: float) -> Optional[MonitorZone]:
    """Монитор, на который направлен взгляд (ближайшая зона в пределах допуска), или None."""
    best, best_d = None, None
    for z in zones:
        d = z.distance(yaw, pitch)
        if d <= margin and (best_d is None or d < best_d or (d == best_d and z.enabled and not best.enabled)):
            best, best_d = z, d
    return best


def on_screen(zones: List[MonitorZone], yaw: float, pitch: float, margin: float) -> bool:
    m = classify(zones, yaw, pitch, margin)
    return m is not None and m.enabled
