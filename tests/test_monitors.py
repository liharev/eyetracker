"""Несколько мониторов: зоны взгляда, исключённые мониторы, калибровка при изменениях."""
from eyetracker.config import Config, MonitorConfig
from eyetracker.monitors import ScreenInfo, classify, layout_signature, on_screen, resolve, screen_key, sync_entries

LEFT = ScreenInfo(screen_key("HDMI-A-1", "Dell", "U2419", "A1"), "HDMI-A-1", "HDMI-A-1 — Dell U2419", 1920, 1080,
                  0, 0, True)
RIGHT = ScreenInfo(screen_key("DP-1", "LG", "27UL", "B2"), "DP-1", "DP-1 — LG 27UL", 2560, 1440, 1920, 0)


def calibrate(cfg, s, yaw_min, yaw_max, pitch_min=-40.0, pitch_max=-5.0):
    cfg.gaze.monitors[s.key] = MonitorConfig(s.label, s.width, s.height, True, True, yaw_min, yaw_max,
                                             pitch_min, pitch_max)


def two_monitors():
    cfg = Config()
    sync_entries(cfg, [LEFT, RIGHT])
    calibrate(cfg, LEFT, -40, -5)       # левый монитор — взгляд влево
    calibrate(cfg, RIGHT, 5, 45)        # правый — вправо
    return cfg


def test_looking_at_any_enabled_monitor_is_on_screen():
    cfg = two_monitors()
    res = resolve(cfg, [LEFT, RIGHT])
    assert not res.suspended and len(res.zones) == 2
    m = cfg.gaze.zone_margin
    assert on_screen(res.zones, -20, -20, m)          # левый
    assert on_screen(res.zones, 25, -20, m)           # правый
    assert not on_screen(res.zones, 0, 30, m)         # над мониторами
    assert not on_screen(res.zones, 80, -20, m)       # далеко вправо
    assert classify(res.zones, 25, -20, m).key == RIGHT.key


def test_excluded_monitor_counts_as_away():
    cfg = two_monitors()
    cfg.gaze.monitors[RIGHT.key].enabled = False
    res = resolve(cfg, [LEFT, RIGHT])
    m = cfg.gaze.zone_margin
    assert on_screen(res.zones, -20, -20, m)
    assert not on_screen(res.zones, 25, -20, m)       # взгляд на исключённый монитор — тревога
    # граница: ближе к исключённому монитору — тоже «мимо»
    assert not on_screen(res.zones, 4, -20, m)
    assert on_screen(res.zones, -4, -20, m)


def test_new_monitor_requires_calibration_and_suspends():
    cfg = Config()
    calibrate(cfg, LEFT, -25, 25)
    res = resolve(cfg, [LEFT])
    assert not res.suspended and res.needs_calibration == []
    assert sync_entries(cfg, [LEFT, RIGHT])           # подключили второй монитор — он включён
    assert cfg.gaze.monitors[RIGHT.key].enabled
    res = resolve(cfg, [LEFT, RIGHT])
    assert res.suspended and [s.key for s in res.needs_calibration] == [RIGHT.key]
    # администратор исключил новый монитор — калибровка не нужна, контроль работает
    cfg.gaze.monitors[RIGHT.key].enabled = False
    res = resolve(cfg, [LEFT, RIGHT])
    assert not res.suspended and not on_screen(res.zones, 30, -20, cfg.gaze.zone_margin)


def test_resolution_change_invalidates_calibration():
    cfg = two_monitors()
    bigger = ScreenInfo(RIGHT.key, RIGHT.name, RIGHT.label, 3840, 2160, 1920, 0)
    res = resolve(cfg, [LEFT, bigger])
    assert res.suspended and res.needs_calibration[0].key == RIGHT.key


def test_single_monitor_uses_default_zone():
    cfg = Config()
    sync_entries(cfg, [LEFT])
    res = resolve(cfg, [LEFT])
    assert not res.suspended and len(res.zones) == 1 and not res.zones[0].calibrated
    assert on_screen(res.zones, 0, -15, cfg.gaze.zone_margin)
    assert [s.key for s in res.needs_calibration] == [LEFT.key]   # калибровка рекомендуется


def test_at_least_one_monitor_enabled():
    cfg = two_monitors()
    for mc in cfg.gaze.monitors.values():
        mc.enabled = False
    assert sync_entries(cfg, [LEFT, RIGHT])
    assert cfg.gaze.monitors[LEFT.key].enabled          # основной монитор включён обратно


def test_legacy_calibration_moves_to_primary_monitor():
    cfg = Config.from_dict({"gaze": {"calibrated": True, "zone_yaw_min": -11, "zone_yaw_max": 12}})
    sync_entries(cfg, [RIGHT, LEFT])
    mc = cfg.gaze.monitors[LEFT.key]
    assert mc.calibrated and (mc.yaw_min, mc.yaw_max) == (-11, 12) and (mc.width, mc.height) == (1920, 1080)
    assert not cfg.gaze.monitors[RIGHT.key].calibrated


def test_config_roundtrip_and_signature():
    cfg = two_monitors()
    cfg2 = Config.from_dict(cfg.to_dict())
    assert cfg2.gaze.monitors[RIGHT.key].yaw_min == 5 and cfg2.gaze.monitors[RIGHT.key].calibrated
    moved = ScreenInfo(RIGHT.key, RIGHT.name, RIGHT.label, 2560, 1440, 0, 0)
    assert layout_signature([LEFT, RIGHT]) != layout_signature([LEFT, moved])
    assert layout_signature([LEFT, RIGHT]) == layout_signature([RIGHT, LEFT])


def test_zone_per_accelerator_from_one_calibration():
    """Одна калибровка — своя зона для встроенного NPU и для DX-M1M (INT8 смещает углы взгляда)."""
    from eyetracker.config import ConfigStore
    from eyetracker.monitors import store_calibration
    from eyetracker.vision.gaze import GazeZone

    cfg = Config()
    sync_entries(cfg, [LEFT])
    mc = cfg.gaze.monitors[LEFT.key]
    zone = GazeZone(-20, 20, -30, 0, backend="rk")
    zone.alt["dx"] = GazeZone(-17, 23, -27, 3)            # на DX-M1M те же точки на 3° правее и выше
    store_calibration(mc, zone)
    mc.calibrated, mc.width, mc.height = True, LEFT.width, LEFT.height
    assert (mc.yaw_min, mc.pitch_max) == (-20, 0) and set(mc.accel_zones) == {"rk", "dx"}
    import tempfile
    from pathlib import Path
    store = ConfigStore(Path(tempfile.mkdtemp()) / "c.json")
    store.save(cfg)
    cfg = store.load()                                      # переживает сохранение
    z = resolve(cfg, [LEFT]).zones[0]
    m = 0.0
    # взгляд (22°, 2°): на встроенном NPU — мимо зоны, на DX-M1M — в своей зоне
    assert not on_screen([z.for_backend("rk")], 22, 2, m)
    assert on_screen([z.for_backend("dx")], 22, 2, m)
    assert z.for_backend("cpu").zone == z.zone              # для ускорителя без калибровки — общая зона
    mc = cfg.gaze.monitors[LEFT.key]
    mc.accel_zones = {"dx": ["мусор"]}                      # испорченная запись игнорируется
    assert resolve(cfg, [LEFT]).zones[0].alt == {}
