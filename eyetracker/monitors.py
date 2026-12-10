"""Несколько мониторов: идентификация, зоны взгляда, необходимость калибровки (без Qt).

Каждый монитор имеет свою зону взгляда (углы относительно камеры), полученную калибровкой
по 5 точкам на этом мониторе. Взгляд относится к ближайшему монитору (в пределах допуска):
включённый монитор — «на экране», исключённый в настройках или никакой — «мимо экрана».
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional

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
    alt: Dict[str, GazeZone] = field(default_factory=dict)   # зоны той же калибровки на других ускорителях

    def for_backend(self, backend: str) -> "MonitorZone":
        """Зона для ускорителя, на котором сейчас оценивается взгляд (если для него есть калибровка)."""
        z = self.alt.get(backend)
        return self if z is None else MonitorZone(self.key, self.label, z, self.enabled, self.calibrated, self.alt)

    def angles(self, sample) -> tuple:
        """Углы образца взгляда в системе зоны (с её моделью глаза, если она есть)."""
        return self.zone.angles(sample)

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


def _eye(values) -> Optional[tuple]:
    try:
        kx, ky, v0 = (float(x) for x in values)
    except (TypeError, ValueError):
        return None
    return (kx, ky, v0) if kx > 0 and ky > 0 else None


def zone_of(mc: MonitorConfig, margin: float = 0.0) -> GazeZone:
    return GazeZone(mc.yaw_min, mc.yaw_max, mc.pitch_min, mc.pitch_max, margin, eye=_eye(mc.eye))


def accel_zones_of(mc: MonitorConfig) -> Dict[str, GazeZone]:
    out = {}
    for backend, v in (mc.accel_zones or {}).items():
        try:
            vals = [float(x) for x in v]
            a, b, c, d = vals[:4]
        except (TypeError, ValueError):
            continue
        if a < b and c < d:
            out[str(backend)] = GazeZone(a, b, c, d, eye=_eye(vals[4:7]) if len(vals) >= 7 else None)
    return out


def store_calibration(mc: MonitorConfig, zone: GazeZone) -> None:
    """Записать результат калибровки: основная зона + зоны на всех ускорителях, где оценивался взгляд."""
    mc.yaw_min, mc.yaw_max, mc.pitch_min, mc.pitch_max = zone.yaw_min, zone.yaw_max, zone.pitch_min, zone.pitch_max
    mc.eye = [round(x, 4) for x in zone.eye] if zone.eye else []
    mc.accel_zones = {}
    for backend, z in ([(zone.backend, zone)] if zone.backend else []) + list(zone.alt.items()):
        mc.accel_zones[backend] = [round(z.yaw_min, 2), round(z.yaw_max, 2), round(z.pitch_min, 2),
                                   round(z.pitch_max, 2)] + ([round(x, 4) for x in z.eye] if z.eye else [])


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
            res.zones.append(MonitorZone(s.key, s.label, zone_of(mc), mc.enabled, True, accel_zones_of(mc)))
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


def classify_sample(zones: List[MonitorZone], sample, margin: float) -> Optional[MonitorZone]:
    """Как classify, но углы образца считаются для каждой зоны по её модели глаза."""
    best, best_d = None, None
    for z in zones:
        d = z.distance(*z.angles(sample))
        if d <= margin and (best_d is None or d < best_d or (d == best_d and z.enabled and not best.enabled)):
            best, best_d = z, d
    return best


def on_screen(zones: List[MonitorZone], yaw: float, pitch: float, margin: float) -> bool:
    m = classify(zones, yaw, pitch, margin)
    return m is not None and m.enabled
