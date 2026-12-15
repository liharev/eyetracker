"""Основной цикл обработки: камера → лица → распознавание → взгляд → правила → действия."""
from __future__ import annotations

import concurrent.futures
import logging
import queue
import threading
import time
from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple

import cv2
import numpy as np

from . import accel, i18n, models
from .camera import Camera
from .config import Config
from .events import Event, EventDispatcher
from .locker import ScreenLocker
from .policy import AUTHORIZED, PENDING, UNKNOWN, FaceInfo, GazeStage, Observation, Policy
from .vision.detector import FaceDetector, face_size
from .vision.gaze import GazeEstimator, GazeSample, GazeZone
from .vision.recognizer import FaceDatabase, FaceEmbedder
from .vision.tracker import FaceTracker, Track
from . import monitors as mon

log = logging.getLogger(__name__)


def gaze_zone(cfg: Config) -> GazeZone:
    g = cfg.gaze
    return GazeZone(g.zone_yaw_min, g.zone_yaw_max, g.zone_pitch_min, g.zone_pitch_max, g.zone_margin)


@dataclass
class EngineStatus:
    state: str = "starting"         # starting | running | paused | camera_error | error
    message: str = ""
    faces: int = 0
    authorized: Tuple[str, ...] = ()
    unknown: int = 0
    gaze_stage: int = 0
    away_s: float = 0.0
    gaze: Optional[Tuple[float, float]] = None
    on_screen: Optional[bool] = None
    screen_locked: Optional[bool] = None
    fps: float = 0.0
    paused_until: float = 0.0
    db_size: int = 0
    gaze_method: str = ""
    gaze_monitor: str = ""         # монитор, на который направлен взгляд («» — мимо всех)
    gaze_suspended: bool = False   # контроль взгляда приостановлен до калибровки мониторов
    accelerator: str = ""         # где сейчас выполняются нейросети: NPU RK3588 / DX-M1M / CPU
    offload: bool = False         # DX-M1M в резерве на случай загрузки встроенного NPU
    dx_loaded: bool = False       # модели загружены на DX-M1M (иначе его ядра обесточены)
    rk_load: Optional[float] = None   # загрузка встроенного NPU другими программами, %
    rk_load_source: str = ""      # system — по данным драйвера; latency — по задержке наших вызовов
    proc_ms: float = 0.0          # среднее время обработки кадра
    camera_fps: float = 0.0       # частота кадров камеры


class Engine:
    def __init__(self, cfg: Config, db: FaceDatabase, dispatcher: EventDispatcher,
                 locker: Optional[ScreenLocker] = None, allow_download: bool = True,
                 camera_factory: Callable = Camera):
        self.cfg = cfg.copy()
        self.db = db
        self.dispatcher = dispatcher
        self.locker = locker or ScreenLocker(cfg.lock.method, cfg.lock.custom_command)
        self.allow_download = allow_download
        self.camera_factory = camera_factory
        self.npu_active = False
        self.npu_error = ""
        self.dx_error = ""
        self.active_backend = accel.CPU
        self._sets = {}
        self._gazes = {}
        self._masks = {}             # модель маски по ускорителям (загружается при первом событии)
        self._selector: Optional[accel.OffloadSelector] = None
        self._offload_t = -1e9
        self._probe_t = -1e9
        self._rk_busy_prev = None
        self._dx_ready = False
        self._dx_idle_t = 0.0
        self._last_grabs = 0
        self.started_at = time.time()

        self.on_status: Optional[Callable[[EngineStatus], None]] = None
        self.on_gaze_stage: Optional[Callable[[int], None]] = None

        self._cfg_lock = threading.Lock()
        self._pending_cfg: Optional[Config] = None
        self._tasks: "queue.Queue[Tuple[Callable, concurrent.futures.Future]]" = queue.Queue()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

        self.camera: Optional[Camera] = None
        self.detector: Optional[FaceDetector] = None
        self.embedder: Optional[FaceEmbedder] = None
        self.gaze: Optional[GazeEstimator] = None
        self.tracker = FaceTracker()
        self.policy = Policy(self._effective_cfg(), time.monotonic())

        self._paused_until = 0.0
        self._pause_lock = threading.Lock()
        self.preview_enabled = False
        self.calibration_mode = False
        self._preview: Optional[np.ndarray] = None
        self._last_frame: Optional[np.ndarray] = None
        self._latest_gaze: Optional[Tuple[float, GazeSample]] = None
        self._latest_gaze_alt: dict = {}
        self._data_lock = threading.Lock()
        self._stage = GazeStage.NORMAL
        self._db_version = -1
        self.status = EngineStatus()
        self._target_on_screen: Optional[bool] = None
        self._locking = False
        self._zones: Optional[List[mon.MonitorZone]] = None   # зоны мониторов (None — одна зона по умолчанию)
        self._gaze_suspended = False
        self._pending_monitors = None
        self._last_full_scan = -1e9
        self._expected_faces = 0
        self.full_scans = 0
        self.roi_scans = 0

    # ------------------------------------------------------------ public API
    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="engine", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
        if self.camera:
            self.camera.stop()
        self._drop_gaze()

    def apply_config(self, cfg: Config) -> None:
        with self._cfg_lock:
            self._pending_cfg = cfg.copy()

    def submit(self, fn: Callable) -> concurrent.futures.Future:
        """Выполнить fn(engine) в потоке движка (доступ к нейросетям без гонок)."""
        fut: concurrent.futures.Future = concurrent.futures.Future()
        self._tasks.put((fn, fut))
        return fut

    def pause(self, seconds: float) -> None:
        with self._pause_lock:
            self._paused_until = time.monotonic() + seconds

    def resume(self) -> None:
        with self._pause_lock:
            self._paused_until = 0.0

    @property
    def paused(self) -> bool:
        return time.monotonic() < self._paused_until

    def pause_remaining(self) -> float:
        return max(0.0, self._paused_until - time.monotonic())

    def get_preview(self) -> Optional[np.ndarray]:
        with self._data_lock:
            return None if self._preview is None else self._preview.copy()

    def get_frame(self) -> Optional[np.ndarray]:
        with self._data_lock:
            return None if self._last_frame is None else self._last_frame.copy()

    def latest_gaze(self) -> Optional[Tuple[float, GazeSample]]:
        with self._data_lock:
            return self._latest_gaze

    # ---------------------------------------------------------------- setup
    def set_monitors(self, zones: List[mon.MonitorZone], suspended: bool) -> None:
        """Зоны взгляда подключённых мониторов; suspended — контроль взгляда приостановлен
        (есть включённый монитор без калибровки)."""
        with self._cfg_lock:
            self._pending_monitors = (list(zones), bool(suspended))

    def _effective_cfg(self) -> Config:
        """Без базы лиц правила 4 и 5 отключаются — иначе пользователь заблокирует сам себя.
        Пока мониторы не откалиброваны, контроль взгляда приостановлен (без ложных тревог)."""
        eff = self.cfg.copy()
        if len(self.db) == 0:
            eff.authorized.lock_if_no_authorized = False
            eff.stranger.lock_on_stranger = False
        if getattr(self, "_gaze_suspended", False):
            eff.gaze.enabled = False
        return eff

    def _init_models(self) -> bool:
        """Наборы моделей для доступных ускорителей. Режим «auto»: основной — встроенный NPU,
        DX-M1M — запасной (на него работа уходит, когда встроенный NPU загружен другими программами)."""
        p = self.cfg.processing
        self._drop_gaze()
        self._sets = {}
        for m in self._masks.values():
            if m is not None:
                m.close()
        self._masks = {}
        self.npu_error = self.dx_error = ""
        self._selector = None
        self._dx_ready = False
        if p.accelerator in ("auto", "npu"):
            self._try_set(accel.RK)
        standby = p.accelerator == "auto" and p.dx_offload and accel.RK in self._sets
        if standby:
            # DX-M1M в резерве: модели на плату не загружаются, пока они не нужны, — без загруженных
            # моделей прошивка обесточивает ядра NPU (0 мВ). Загрузка занимает ~0,1 с.
            self._dx_ready = self._try_set(accel.DX, load=False)
        elif p.accelerator == "dxm1m" or (p.accelerator == "auto" and accel.RK not in self._sets):
            self._try_set(accel.DX)
        if p.accelerator == "dxm1m":
            primary = accel.DX if accel.DX in self._sets else accel.CPU
        else:
            primary = accel.RK if accel.RK in self._sets else accel.DX if accel.DX in self._sets else accel.CPU
        if primary == accel.CPU:
            paths = {k: models.ensure(k, self.allow_download) for k in ("yunet", "sface")}
            if not all(paths.values()):
                self._set_status(state="error", message=i18n.tr(
                    "Нет файлов моделей YuNet/SFace. Запустите: {cmd}", cmd="python3 -m eyetracker --download-models"))
                return False
            self._sets[accel.CPU] = (FaceDetector(paths["yunet"], p.detect_threshold, detect_width=p.detect_width),
                                     FaceEmbedder(paths["sface"]))
        if standby and self._dx_ready:
            self._selector = accel.OffloadSelector(self._offload_settings(), start=accel.RK)
            accel.LATENCY.reset()
            log.info("DX-M1M в резерве: работа перейдёт на него при загрузке встроенного NPU от %d%%",
                     p.dx_offload_load)
        self.status.offload = self._selector is not None
        self.status.dx_loaded = accel.DX in self._sets
        self._use(primary)
        # Оценщик взгляда (модель точек лица) загружается лениво —
        # только когда контроль взгляда включён или открыта калибровка/просмотр.
        return True

    def _offload_settings(self) -> "accel.OffloadSettings":
        high = float(self.cfg.processing.dx_offload_load)
        return accel.OffloadSettings(high=high, low=high / 2)

    def _try_set(self, backend: str, load: bool = True) -> bool:
        """Модели поиска и распознавания лиц на ускорителе; при ошибке — причина в npu_error/dx_error.
        load=False — только проверить, что ускоритель и файлы моделей есть."""
        from .vision.detector import NpuFaceDetector
        from .vision.recognizer import NpuFaceEmbedder

        p = self.cfg.processing
        if backend == accel.RK:
            from . import npu as mod
            find, ext, title = models.find_rknn, "rknn", "NPU RK3588"
        else:
            from . import dxrt as mod
            find, ext, title = models.find_dxnn, "dxnn", "DX-M1M"
        ok, why = mod.availability()
        files = {k: find(f"{k}.{ext}") for k in ("yunet_320x256", "yunet_128x128", "sface_112")}
        if ok and not all(files.values()):
            ok, why = False, i18n.tr("нет файлов моделей .{ext} (их устанавливает install.sh)", ext=ext)
        if ok and not load:
            return True
        if ok:
            try:
                det = NpuFaceDetector(files["yunet_320x256"], files["yunet_128x128"], p.detect_threshold,
                                      core=p.npu_core)
                self._sets[backend] = (det, NpuFaceEmbedder(files["sface_112"], core=p.npu_core))
                log.info("%s: модели поиска и распознавания лиц загружены", title)
                self.status.dx_loaded = accel.DX in self._sets
                return True
            except Exception as exc:  # noqa: BLE001
                ok, why = False, str(exc)
        if backend == accel.RK:
            self.npu_error = why
        else:
            self.dx_error = why
        wanted = {accel.RK: "npu", accel.DX: "dxm1m"}[backend] == p.accelerator
        log.log(logging.WARNING if wanted else logging.INFO, "%s не используется: %s", title, why)
        return False

    DX_UNLOAD_S = 60.0   # через сколько после возврата на встроенный NPU выгрузить модели с DX-M1M

    def _unload_dx(self) -> None:
        """Выгрузка моделей с DX-M1M: прошивка обесточит ядра NPU платы (0 мВ)."""
        self._sets.pop(accel.DX, None)
        m = self._masks.pop(accel.DX, None)
        if m is not None:
            m.close()
        g = self._gazes.pop(accel.DX, None)
        if g:
            g.close()
        self.status.dx_loaded = False
        log.info("DX-M1M: модели выгружены, плата в режиме ожидания")

    def _use(self, backend: str) -> None:
        """Переключение на набор моделей ускорителя (модели уже загружены — мгновенно)."""
        self.detector, self.embedder = self._sets[backend]
        self.detector.detect_width = self.cfg.processing.detect_width
        self.active_backend = backend
        self.npu_active = backend != accel.CPU
        self.gaze = self._gazes.get(backend)
        self.status.accelerator = accel.NAMES[backend]
        self.status.gaze_method = self.gaze.method if self.gaze else ""
        log.info("Нейросети выполняются на: %s", accel.NAMES[backend])

    def _drop_gaze(self) -> None:
        for g in getattr(self, "_gazes", {}).values():
            g.close()
        self._gazes = {}
        self.gaze = None

    def _init_gaze(self) -> None:
        self.gaze = self._make_gaze(getattr(self, "active_backend", accel.CPU))
        self.status.gaze_method = self.gaze.method

    def _make_gaze(self, backend: str) -> GazeEstimator:
        p = self.cfg.processing
        old = self._gazes.pop(backend, None)
        if old:
            old.close()
        lm = models.ensure("face_landmarker", self.allow_download) if p.precise_gaze else None
        iris = models.ensure("iris_landmark", self.allow_download) if p.precise_gaze else None
        npu_model = iris_npu = None
        if backend == accel.RK:
            npu_model = models.find_rknn("face_landmarks_256.rknn")
            iris_npu = models.find_rknn("iris_64.rknn")
        elif backend == accel.DX:
            # На DX-M1M (INT8) модель точек лица даёт только поворот головы и положение глаз для вырезки:
            # сами глаза (радужка, уголки, веки) уточняет модель радужки 64×64 — её точность в INT8 высокая.
            npu_model = models.find_dxnn("face_landmarks_256.dxnn")
            iris_npu = models.find_dxnn("iris_64.dxnn")
            if npu_model is None or iris_npu is None:
                npu_model = iris_npu = None     # без обеих моделей — взгляд на CPU
        g = GazeEstimator(lm, p.precise_gaze, self.cfg.gaze.eye_gain,
                          "npu" if npu_model else p.gaze_backend, npu_model, p.npu_core,
                          iris_model=iris, iris_npu=iris_npu)
        self._gazes[backend] = g
        return g

    def _calibration_backends(self) -> List[str]:
        """Другие ускорители, на которые может перейти работа: во время калибровки взгляд оценивается
        и на них — у каждого своя зона (DX-M1M в INT8 смещён относительно встроенного NPU в FP16)."""
        if self._selector is None:
            return []
        return [b for b in (accel.RK, accel.DX) if b != self.active_backend]

    def _alt_gaze(self, frame: np.ndarray, row: np.ndarray, now: float) -> None:
        for b in self._calibration_backends():
            try:
                if b not in self._sets and not self._try_set(b):
                    continue
                if b == accel.DX:
                    self._dx_idle_t = now          # выгрузится через минуту после калибровки
                g = self._gazes.get(b) or self._make_gaze(b)
                sample = g.estimate(frame, row)
            except Exception as exc:  # noqa: BLE001
                log.warning("Калибровка на %s: %s", accel.NAMES[b], exc)
                continue
            if sample is not None:
                with self._data_lock:
                    self._latest_gaze_alt[b] = (now, sample)

    def latest_gaze_alt(self) -> dict:
        """{ускоритель: (время, GazeSample)} — оценки взгляда на других ускорителях (только при калибровке)."""
        with self._data_lock:
            return dict(self._latest_gaze_alt)

    # ------------------------------------------------------- offload to DX-M1M
    PROBE_S = 5.0        # как часто проверять встроенный NPU, пока работа идёт на DX-M1M

    def _rk_load(self, now: float) -> Tuple[Optional[float], str]:
        """Загрузка встроенного NPU другими программами, % и источник («system» / «latency»)."""
        from . import npu

        sysload = accel.rknpu_debugfs_load()
        busy = npu.STATS["busy_s"]
        prev, self._rk_busy_prev = self._rk_busy_prev, (now, busy)
        if sysload is not None:
            own = 0.0
            if prev and now > prev[0]:
                own = 100.0 * (busy - prev[1]) / (now - prev[0]) / max(1, len(sysload[1]))
            return max(0.0, sysload[0] - own), "system"
        return accel.LATENCY.load(now), "latency"

    def _update_offload(self, now: float) -> None:
        sel = self._selector
        if sel is None or now - self._offload_t < 1.0:
            return
        self._offload_t = now
        if self.active_backend == accel.DX and now - self._probe_t >= self.PROBE_S:
            self._probe_t = now
            try:
                self._sets[accel.RK][0].probe()
            except Exception as exc:  # noqa: BLE001
                log.debug("Пробная задача на NPU RK3588: %s", exc)
        load, source = self._rk_load(now)
        self.status.rk_load, self.status.rk_load_source = load, source
        dx_loaded = accel.DX in self._sets
        if self.active_backend == accel.RK:
            if load is not None and load >= sel.s.high and not dx_loaded:
                # загрузка выросла — готовим DX-M1M заранее, пока идёт выдержка перед переключением
                if not self._try_set(accel.DX):
                    log.warning("DX-M1M не загрузился (%s) — работа остаётся на встроенном NPU", self.dx_error)
                    self._selector = None
                    self.status.offload = False
                    return
                self._dx_idle_t = now
            elif dx_loaded and now - self._dx_idle_t >= self.DX_UNLOAD_S and (load is None or load < sel.s.high):
                self._unload_dx()
        new = sel.update(now, load)
        if new is None or new == self.active_backend:
            return
        if new == accel.DX and accel.DX not in self._sets and not self._try_set(accel.DX):
            sel.current = accel.RK
            return
        if new == accel.RK:
            self._dx_idle_t = now
        self._use(new)
        if new == accel.DX:
            msg = i18n.tr("Встроенный NPU загружен другими программами (≈{load:.0f}%) — поиск и распознавание "
                          "лиц переведены на DX-M1M", load=load)
        else:
            msg = i18n.tr("Встроенный NPU освободился (≈{load:.0f}%) — нейросети возвращены на NPU RK3588",
                          load=load)
        log.info(msg)
        self.publish_system("accelerator_switch", msg, {"accelerator": accel.NAMES[new], "rk_load": round(load, 1),
                                                         "source": source})

    def _apply_pending_config(self) -> None:
        with self._cfg_lock:
            new, self._pending_cfg = self._pending_cfg, None
            monitors, self._pending_monitors = self._pending_monitors, None
        if monitors is not None:
            self._zones, self._gaze_suspended = monitors
            self.status.gaze_suspended = self._gaze_suspended
            self.policy.set_config(self._effective_cfg())
        if new is None:
            return
        old = self.cfg
        self.cfg = new
        acc = lambda c: (c.processing.accelerator, c.processing.npu_core, c.processing.dx_offload)  # noqa: E731
        if acc(new) != acc(old):
            self._init_models()
            self.tracker.reset_identities()
        elif self._selector is not None and new.processing.dx_offload_load != old.processing.dx_offload_load:
            self._selector.s = self._offload_settings()
        if new.camera != old.camera and self.camera:
            self.camera.stop()
            self.camera = self.camera_factory(new.camera)
            self.camera.start()
            self.tracker.clear()
        for det, _ in self._sets.values():
            det.detect_width = new.processing.detect_width
            det.set_threshold(new.processing.detect_threshold)
        if self.gaze and (new.processing.precise_gaze != old.processing.precise_gaze
                          or new.processing.gaze_backend != old.processing.gaze_backend or not new.gaze.enabled):
            self._drop_gaze()
        for g in self._gazes.values():
            g.eye_gain = new.gaze.eye_gain
        if new.processing.recognition_threshold != old.processing.recognition_threshold:
            self.tracker.reset_identities()
        self.locker.configure(new.lock.method, new.lock.custom_command)
        self.policy.set_config(self._effective_cfg())
        log.info("Настройки применены")

    # ------------------------------------------------------------- main loop
    def _run(self) -> None:
        try:
            if not self._init_models():
                while not self._stop.is_set():
                    self._process_tasks()
                    self._stop.wait(0.2)
                return
            self.camera = self.camera_factory(self.cfg.camera)
            self.camera.start()
            self._loop()
        except Exception as exc:  # noqa: BLE001
            log.exception("Критическая ошибка движка")
            self._set_status(state="error", message=str(exc))

    def _loop(self) -> None:
        last_seq = -1
        fps_t, fps_n = time.monotonic(), 0
        was_paused = False
        no_frame_since = time.monotonic()
        camera_failed = False
        while not self._stop.is_set():
            loop_start = time.monotonic()
            self._apply_pending_config()
            self._process_tasks()
            if self.db.version != self._db_version:
                self._db_version = self.db.version
                self.tracker.reset_identities()
                self.policy.set_config(self._effective_cfg())

            frame, frame_t, seq = self.camera.read(timeout=1.0)
            if frame is None or seq == last_seq:
                if time.monotonic() - no_frame_since > 3.0:
                    msg = self.camera.last_error or i18n.tr("Нет кадров с камеры")
                    if not camera_failed:
                        camera_failed = True
                        self.publish_system("camera_error", i18n.tr("Камера не работает: {msg}", msg=msg))
                    self._set_status(state="camera_error", message=msg)
                    self._set_stage(GazeStage.NORMAL)
                    self._stop.wait(0.5)
                continue
            if camera_failed:
                camera_failed = False
                self.publish_system("camera_restored", i18n.tr("Камера снова работает"))
            last_seq = seq
            no_frame_since = time.monotonic()
            now = time.monotonic()

            paused = self.paused
            if paused != was_paused:
                was_paused = paused
                if not paused:
                    self.policy.reset(now)
                    log.info("Контроль возобновлён")
                else:
                    log.info("Контроль приостановлен")
            if paused and not self.calibration_mode:
                # Пауза контроля: нейросети не запускаются вовсе (CPU и NPU свободны), а в статусе
                # не остаются последние данные «до паузы» — кто перед экраном, взгляд, скорость.
                # Окно просмотра камеры показывает кадр без разметки лиц.
                self.tracker.clear()
                self._target_on_screen = None
                self._set_stage(GazeStage.NORMAL)
                with self._data_lock:
                    self._last_frame = frame
                    self._preview = frame if self.preview_enabled else None
                if now - fps_t >= 2.0:
                    grabs = getattr(self.camera, "grabs", 0)
                    self.status.camera_fps = (grabs - self._last_grabs) / (now - fps_t)
                    self._last_grabs = grabs
                    fps_t, fps_n = now, 0
                self._set_status(**self._paused_status())
                self._stop.wait(0.2 if self.preview_enabled else 1.0)
                continue
            t_proc = time.perf_counter()
            self._process_frame(frame, now, paused)
            self._update_offload(now)
            dt_ms = (time.perf_counter() - t_proc) * 1000
            if not paused:
                self.status.proc_ms = dt_ms if self.status.proc_ms == 0 else 0.8 * self.status.proc_ms + 0.2 * dt_ms

            fps_n += 1
            if now - fps_t >= 2.0:
                self.status.fps = 0.0 if paused else fps_n / (now - fps_t)
                grabs = getattr(self.camera, "grabs", 0)
                self.status.camera_fps = (grabs - self._last_grabs) / (now - fps_t)
                self._last_grabs = grabs
                fps_t, fps_n = now, 0
            period = 1.0 / self._target_fps(paused)
            self._stop.wait(max(0.0, period - (time.monotonic() - loop_start)))

    def _paused_status(self) -> dict:
        """Поля статуса на время паузы: сведения о людях, взгляде и скорости обработки скрыты."""
        return dict(state="paused", faces=0, authorized=(), unknown=0, gaze_stage=0, away_s=0.0,
                    gaze=None, on_screen=None, gaze_monitor="", fps=0.0, proc_ms=0.0,
                    paused_until=self.pause_remaining())

    def _target_fps(self, paused: bool) -> float:
        """Адаптивная частота анализа: полная — только когда это действительно нужно."""
        p = self.cfg.processing
        if self.preview_enabled or self.calibration_mode or self._stage > GazeStage.NORMAL:
            return max(p.fps, 5.0) if (self.preview_enabled or self.calibration_mode) else p.fps
        if paused or not self.tracker.tracks:
            return p.idle_fps
        return p.fps

    def _process_tasks(self) -> None:
        while True:
            try:
                fn, fut = self._tasks.get_nowait()
            except queue.Empty:
                return
            if fut.set_running_or_notify_cancel():
                try:
                    fut.set_result(fn(self))
                except Exception as exc:  # noqa: BLE001
                    fut.set_exception(exc)

    # ------------------------------------------------------------ per frame
    def _process_frame(self, frame: np.ndarray, now: float, paused: bool) -> None:
        cfg = self.cfg
        dets = self._detect(frame, now)
        tracks = self.tracker.update(dets, now)
        visible = FaceTracker.visible(tracks, now)
        db_empty = len(self.db) == 0

        # --- распознавание
        budget = 3
        for tr in sorted(visible, key=lambda x: -x.area):
            tr.recognizable = face_size(tr.row) >= cfg.processing.min_face_size
            if not tr.recognizable or db_empty or budget <= 0:
                continue
            interval = {PENDING: 0.0, UNKNOWN: 0.5}.get(tr.status, cfg.processing.recognize_interval_s)
            if now - tr.last_recog_t >= interval:
                budget -= 1
                emb = self.embedder.embed(frame, tr.row)
                m = self.db.match(emb, cfg.processing.recognition_threshold)
                tr.add_vote(m.person_id, m.name, m.score, now)

        # --- цель для контроля взгляда: самое крупное авторизованное лицо
        authorized_tracks = [tr for tr in tracks if tr.status == AUTHORIZED]
        target: Optional[Track] = max(authorized_tracks, key=lambda x: x.area) if authorized_tracks else None
        if target is None and self.calibration_mode and tracks:
            target = max(tracks, key=lambda x: x.area)
        need_gaze = (cfg.gaze.enabled or self.calibration_mode or self.preview_enabled) and (not paused or self.calibration_mode)
        on_screen: Optional[bool] = None
        zones = self._zones or [mon.MonitorZone("", "", gaze_zone(cfg), True, cfg.gaze.calibrated)]
        zones = [z.for_backend(self.active_backend) for z in zones]
        if need_gaze and self.gaze is None:
            self._init_gaze()
        # Пока предупреждения нет, взгляд достаточно оценивать 2–3 раза в секунду (таймеры T1–T3
        # измеряются секундами); при активной рамке — на каждом кадре, чтобы она сразу исчезала.
        gaze_period = 0.0 if (self._stage > GazeStage.NORMAL or self.calibration_mode or self.preview_enabled) \
            else 1.0 / max(0.5, cfg.processing.gaze_fps)
        if target is not None and need_gaze:
            fresh = target.gaze_t > -1e8 and now - target.gaze_t < gaze_period - 1e-3
            if target.last_seen == now and not fresh:
                sample = self.gaze.estimate(frame, target.row)
                target.gaze, target.gaze_t = sample, now
                if sample is None:
                    on_screen = False
                else:
                    with self._data_lock:
                        self._latest_gaze = (now, sample)
                    if self.calibration_mode:
                        self._alt_gaze(frame, target.row, now)
                    looked = mon.classify_sample(zones, sample, cfg.gaze.zone_margin)
                    on_screen = looked is not None and looked.enabled
                    self.status.gaze_monitor = looked.label if looked is not None else ""
                    if sample.eyes_closed and cfg.gaze.eyes_closed_is_away:
                        on_screen = False
                self._target_on_screen = on_screen
            else:
                on_screen = self._target_on_screen

        faces = [FaceInfo(tr.id, tr.status if not db_empty else PENDING, tr.person_id, tr.name, tr.score, tr.area)
                 for tr in tracks]
        screen_locked = self.locker.is_locked(max_age_s=2.0)

        if paused:
            self._set_stage(GazeStage.NORMAL)
            result = None
        else:
            gaze_obs = on_screen if target is not None and target.status == AUTHORIZED else None
            if self.calibration_mode and gaze_obs is not None:
                # при калибровке человек нарочно смотрит на точки по краям и на другие мониторы и двигает
                # головой — рамка и звук в это время не включаются
                gaze_obs = True
            obs = Observation(now, faces, gaze_obs, screen_locked)
            result = self.policy.update(obs)
            for pe in result.events:
                details = pe.details
                if self.dispatcher.wants_server(pe.category):
                    details = dict(details, **self._face_fields(pe, tracks, target, frame, db_empty))
                self._publish(pe.category, pe.type, pe.message, details, frame)
            if result.lock_reason:
                self._do_lock()
            self._set_stage(result.gaze_stage)

        with self._data_lock:
            self._last_frame = frame
        if self.preview_enabled:
            preview = self._annotate(frame, tracks, target, on_screen, now)
            with self._data_lock:
                self._preview = preview

        auth_names = tuple(sorted({tr.name for tr in tracks if tr.status == AUTHORIZED and tr.name}))
        sample = target.gaze if target is not None else None
        self._set_status(
            state="paused" if paused else "running",
            message="" if not db_empty else i18n.tr("База авторизованных лиц пуста — правила 4, 5, 6 не работают"),
            faces=len(tracks), authorized=auth_names,
            unknown=sum(1 for tr in tracks if tr.status == UNKNOWN and not db_empty),
            gaze_stage=int(self._stage), away_s=result.away_s if result else 0.0,
            gaze=(sample.yaw, sample.pitch) if sample is not None else None,
            on_screen=on_screen, screen_locked=screen_locked, paused_until=self.pause_remaining(),
            db_size=len(self.db))
        if paused:
            # окно просмотра камеры или калибровка во время паузы: кадры анализируются для них,
            # но в Состоянии и трее сведения о людях и взгляде по-прежнему не показываются
            self._set_status(**self._paused_status())

    def _detect(self, frame: np.ndarray, now: float) -> np.ndarray:
        """Полный просмотр кадра — периодически и когда лиц нет; в остальное время —
        поиск только в окрестностях уже найденных лиц (в ~3 раза дешевле)."""
        p = self.cfg.processing
        known = [tr.row for tr in self.tracker.tracks if now - tr.last_seen <= 0.5]
        full = (not known or now - self._last_full_scan >= p.full_scan_interval_s
                or self.preview_enabled or self.calibration_mode)
        if not full:
            dets = self.detector.detect_rois(frame, known)
            self.roi_scans += 1
            if dets.shape[0] >= self._expected_faces:
                return dets
            # кто-то пропал или сместился за пределы окрестности — проверяем весь кадр сразу
        dets = self.detector.detect(frame)
        self.full_scans += 1
        self._last_full_scan = now
        self._expected_faces = dets.shape[0]
        return dets

    # -------------------------------------------------------------- лицо события
    @staticmethod
    def _event_track(pe, tracks: List[Track], target: Optional[Track]) -> Optional[Track]:
        """Лицо, к которому относится событие (для сервера событий): распознанное, постороннее,
        пользователь, за взглядом которого следим; None — событие без лица."""
        d = pe.details
        if pe.category == "recognition" and pe.type == "authorized_recognized":
            return next((t for t in tracks if t.person_id and t.person_id == d.get("person_id")), None)
        if pe.category == "recognition":
            return next((t for t in tracks if t.id == d.get("track_id")), None)
        if pe.category == "gaze":
            return target
        if pe.category in ("lock_stranger", "lock_unauthorized"):
            unknown = [t for t in tracks if t.status == UNKNOWN]
            return max(unknown or tracks, key=lambda t: t.area, default=None)
        if pe.category == "presence" and pe.type == "person_appeared":
            return max(tracks, key=lambda t: t.area, default=None)
        return None

    def _face_fields(self, pe, tracks: List[Track], target: Optional[Track], frame, db_empty: bool) -> dict:
        """person — имя / «unknown» / «» (лица нет или не распознано); mask — True / False / None."""
        tr = self._event_track(pe, tracks, target)
        if tr is None:
            return {"person": "", "mask": None}
        if tr.status == AUTHORIZED and tr.name:
            person = tr.name
        elif tr.status == UNKNOWN or db_empty:
            person = "unknown"
        else:
            person = ""
        mask = None
        detector = self._mask_detector()
        if detector is not None and frame is not None:
            try:
                mask = bool(detector.check(frame, tr.row))
            except Exception as exc:  # noqa: BLE001
                log.warning("Маска не определена: %s", exc)
        return {"person": person, "mask": mask}

    def mask_chain(self, backend: str) -> List[str]:
        """Порядок ускорителей для модели маски: сначала тот, на котором сейчас работают нейросети.
        В режиме «Автоматически», если модель на нём не запустилась, — второй NPU, затем процессор.
        Если ускоритель выбран вручную, второй NPU не трогаем (он может быть отдан другим программам)."""
        if backend == accel.CPU:
            return [accel.CPU]
        chain = [backend]
        if self.cfg.processing.accelerator == "auto":
            chain += [b for b in (accel.RK, accel.DX) if b != backend]
        return chain + [accel.CPU]

    def _mask_detector(self):
        """Модель маски на том же ускорителе, что и остальные нейросети (загружается при первом событии)."""
        from .vision.mask import MaskDetector

        backend = self.active_backend
        if backend in self._masks:
            return self._masks[backend]
        det = None
        for b in self.mask_chain(backend):
            try:
                if b == accel.CPU:
                    onnx = models.find_in("mask", "face_mask_260.onnx")
                    det = MaskDetector(onnx_path=onnx) if onnx is not None else None
                else:
                    path = models.find_rknn("face_mask_260.rknn") if b == accel.RK else \
                        models.find_dxnn("face_mask_260.dxnn")
                    det = MaskDetector(npu_path=path, core=self.cfg.processing.npu_core) if path else None
            except Exception as exc:  # noqa: BLE001
                log.warning("Модель маски на %s не запустилась: %s", accel.NAMES[b], exc)
                det = None
            if det is not None:
                break
            log.info("Модель маски на %s недоступна — пробую следующий ускоритель", accel.NAMES[b])
        if det is not None:
            log.info("Модель маски: %s", det.method)
        else:
            log.warning("Модель маски не загружена — поле mask будет пустым")
        self._masks[backend] = det
        return det

    # -------------------------------------------------------------- actions
    def _publish(self, category: str, etype: str, message: str, details: dict, frame: Optional[np.ndarray]) -> None:
        snap = None
        if frame is not None and self.dispatcher.wants_snapshot(category):
            snap = encode_jpeg(frame)
        self.dispatcher.publish(Event(category, etype, message, dict(details), snapshot_jpeg=snap))

    def publish_system(self, etype: str, message: str, details: Optional[dict] = None) -> None:
        self.dispatcher.publish(Event("system", etype, message, details or {}))

    def _do_lock(self) -> None:
        if self._locking:
            return
        self._locking = True

        def worker():
            try:
                if not self.locker.lock():
                    self.publish_system("lock_failed",
                                        i18n.tr("Не удалось заблокировать экран: нет подходящей команды"))
            finally:
                self._locking = False

        threading.Thread(target=worker, name="lock", daemon=True).start()

    def _set_stage(self, stage: GazeStage) -> None:
        if stage != self._stage:
            self._stage = stage
            if self.on_gaze_stage:
                self.on_gaze_stage(int(stage))

    def _set_status(self, **kw) -> None:
        for k, v in kw.items():
            setattr(self.status, k, v)
        if self.on_status:
            self.on_status(self.status)

    # -------------------------------------------------------------- preview
    def _annotate(self, frame, tracks: List[Track], target: Optional[Track], on_screen, now) -> np.ndarray:
        img = frame.copy()
        for tr in tracks:
            x, y, w, h = tr.bbox
            if tr.status == AUTHORIZED:
                color, label = (60, 200, 60), f"{tr.name} {tr.score:.2f}"
            elif tr.status == UNKNOWN:
                color, label = (40, 40, 230), i18n.tr("Посторонний {score:.2f}", score=tr.score)
            else:
                color, label = (0, 200, 230), "?" if tr.recognizable else i18n.tr("далеко")
            thick = 3 if tr is target else 1
            cv2.rectangle(img, (x, y), (x + w, y + h), color, thick)
            put_text(img, label, (x, max(0, y - 22)), color)
            for i in range(5):
                cv2.circle(img, (int(tr.row[4 + 2 * i]), int(tr.row[5 + 2 * i])), 2, color, -1)
        if target is not None and target.gaze is not None:
            g: GazeSample = target.gaze
            state = i18n.tr("на экране") if on_screen else i18n.tr("МИМО")
            put_text(img, i18n.tr("Взгляд: yaw {yaw:+.0f}° pitch {pitch:+.0f}° — {state}", yaw=g.yaw, pitch=g.pitch,
                                  state=state)
                     + (i18n.tr(" (глаза закрыты)") if g.eyes_closed else ""), (8, 8),
                     (60, 200, 60) if on_screen else (40, 40, 230))
            x, y, w, h = target.bbox
            cx, cy = x + w // 2, y + h // 2
            dx = int(np.sin(np.radians(g.yaw)) * w)     # yaw > 0 — вправо по изображению
            dy = int(-np.sin(np.radians(g.pitch)) * h)  # pitch > 0 — вверх
            cv2.arrowedLine(img, (cx, cy), (cx + dx, cy + dy), (255, 200, 0), 2, tipLength=0.2)
        return img


def encode_jpeg(frame: np.ndarray, max_width: int = 800, quality: int = 80) -> Optional[bytes]:
    h, w = frame.shape[:2]
    if w > max_width:
        frame = cv2.resize(frame, (max_width, int(h * max_width / w)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return buf.tobytes() if ok else None


_font_cache = {}


def put_text(img: np.ndarray, text: str, org: Tuple[int, int], color) -> None:
    """Вывод текста с кириллицей: через Qt, если доступен, иначе транслитерация OpenCV."""
    try:
        from .qt import QtGui
        h, w = img.shape[:2]
        x, y = org
        rgb = np.ascontiguousarray(img)
        qimg = QtGui.QImage(rgb.data, w, h, 3 * w, QtGui.QImage.Format.Format_BGR888)
        painter = QtGui.QPainter(qimg)
        font = _font_cache.get("f")
        if font is None:
            font = QtGui.QFont()
            font.setPixelSize(16)
            font.setBold(True)
            _font_cache["f"] = font
        painter.setFont(font)
        metrics = QtGui.QFontMetrics(font)
        rect = metrics.boundingRect(text)
        painter.fillRect(x, y, rect.width() + 8, rect.height() + 4, QtGui.QColor(0, 0, 0, 160))
        painter.setPen(QtGui.QColor(int(color[2]), int(color[1]), int(color[0])))
        painter.drawText(x + 4, y + metrics.ascent() + 2, text)
        painter.end()
        if rgb is not img:
            img[:] = rgb
    except Exception:  # noqa: BLE001
        cv2.putText(img, text.encode("ascii", "replace").decode(), (org[0], org[1] + 16),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)
