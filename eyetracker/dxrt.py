"""Ускоритель DEEPX DX-M1M (M.2, PCIe): запуск моделей .dxnn и состояние платы.

Работает через C-интерфейс libdxrt.so (DX-RT ≥ 3.5, заголовок dxrt_c_api.h) напрямую из ctypes —
Python-пакет dx_engine не нужен и подходит любой Python. Опрос состояния (температура,
загрузка ядер, частота, память) берёт данные службы dxrtd и стоит ~0,02 мс на вызов.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import logging
import math
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Sequence

import numpy as np

from .i18n import tr

log = logging.getLogger(__name__)

DXRT_OK = 0
MAX_DIMS = 8
CHANNELS = 3            # у DX-M1 три ядра NPU, у каждого свой датчик температуры/частоты/напряжения
# DataType из dxrt_cxx_api.h
DTYPES = {1: np.float32, 2: np.uint8, 3: np.int8, 4: np.uint16, 5: np.int16, 6: np.int32, 7: np.int64,
          8: np.uint32, 9: np.uint64}
ERRORS = {-1: "invalid argument", -2: "not found", -3: "device I/O error", -4: "timeout", -5: "out of memory",
          -6: "not supported", -7: "I/O error", -8: "invalid model", -9: "not available", -10: "device removed",
          -99: "internal error"}

# Статистика занятости DX-M1M программой (для самодиагностики), как npu.STATS
STATS = {"busy_s": 0.0, "calls": 0, "models": {}}


class DxError(RuntimeError):
    pass


class _Options(ctypes.Structure):
    _fields_ = [
        ("struct_size", ctypes.c_uint32),
        ("buffer_count", ctypes.c_int),
        ("device_id", ctypes.c_int),
        ("bound_option", ctypes.c_uint32),
        ("use_ort", ctypes.c_int),
        ("show_model_info", ctypes.c_int),
        ("reserved", ctypes.c_uint32 * 5),
    ]


class _TensorInfo(ctypes.Structure):
    _fields_ = [
        ("name", ctypes.c_char * 256),
        ("type", ctypes.c_int),
        ("elem_size", ctypes.c_uint32),
        ("ndim", ctypes.c_int),
        ("shape", ctypes.c_int64 * MAX_DIMS),
        ("size_in_bytes", ctypes.c_uint64),
    ]


class _Slice(ctypes.Structure):
    _fields_ = [
        ("struct_size", ctypes.c_uint32),
        ("data", ctypes.c_void_p),
        ("size_in_bytes", ctypes.c_uint64),
        ("info", _TensorInfo),
        ("reserved", ctypes.c_uint32 * 4),
    ]


_CALLBACK = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(_Slice), ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)


def library_paths() -> List[Path]:
    cands = []
    env = os.environ.get("EYETRACKER_DXRT")
    if env:
        cands.append(Path(env))
    cands += [Path("/usr/local/lib/libdxrt.so"), Path("/usr/lib/libdxrt.so"),
              Path("/usr/lib/aarch64-linux-gnu/libdxrt.so")]
    found = ctypes.util.find_library("dxrt")
    if found:
        cands.append(Path(found))
    return cands


_lib = None
_lib_lock = threading.Lock()
_lib_error = ""


def load_library():
    global _lib, _lib_error
    with _lib_lock:
        if _lib is not None:
            return _lib
        errors = []
        for p in library_paths():
            if "/" in str(p) and not p.exists():
                continue
            try:
                lib = ctypes.CDLL(str(p))
                _declare(lib)
            except (OSError, AttributeError) as exc:
                errors.append(f"{p}: {exc}")
                continue
            _lib = lib
            log.info("DX-M1M: библиотека %s (DX-RT %s)", p, lib.dxrt_version_string().decode(errors="replace"))
            return lib
        _lib_error = tr("не найдена libdxrt.so (DX-RT 3.5 или новее)") + ("; " + "; ".join(errors) if errors else "")
        raise DxError(_lib_error)


def _declare(lib) -> None:
    i, u32, u64, i64, d = ctypes.c_int, ctypes.c_uint32, ctypes.c_uint64, ctypes.c_int64, ctypes.c_double
    p = ctypes.POINTER
    buf = [i, ctypes.c_char_p, ctypes.c_size_t]
    sig = {
        "dxrt_device_get_count": [p(i)],
        "dxrt_device_get_variant": buf, "dxrt_device_get_board_type": buf,
        "dxrt_device_get_firmware_version": buf, "dxrt_device_get_pcie_info": buf,
        "dxrt_device_get_memory_size": buf,
        "dxrt_device_get_temperature": [i, i, p(i)],
        "dxrt_device_get_npu_clock": [i, i, p(u32)],
        "dxrt_device_get_voltage": [i, i, p(u32)],
        "dxrt_device_get_core_utilization": [i, i, p(d)],
        "dxrt_device_get_memory_used": [i, p(u64)],
        "dxrt_device_get_memory_free": [i, p(u64)],
        "dxrt_device_get_memory_size_bytes": [i, p(i64)],
        "dxrt_device_is_monitoring_active": [i, p(i)],
        "dxrt_engine_create": [ctypes.c_char_p, p(_Options), p(ctypes.c_void_p)],
        "dxrt_engine_run": [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p],
        "dxrt_engine_get_input_size": [ctypes.c_void_p, p(u64)],
        "dxrt_engine_get_output_size": [ctypes.c_void_p, p(u64)],
        "dxrt_engine_register_callback": [ctypes.c_void_p, _CALLBACK, ctypes.c_void_p],
    }
    for name, args in sig.items():
        fn = getattr(lib, name)
        fn.argtypes = args
        fn.restype = ctypes.c_int
    lib.dxrt_engine_destroy.argtypes = [ctypes.c_void_p]
    lib.dxrt_engine_destroy.restype = None
    lib.dxrt_version_string.restype = ctypes.c_char_p
    lib.dxrt_last_error_message.restype = ctypes.c_char_p


def _check(lib, ret: int, what: str) -> None:
    if ret != DXRT_OK:
        msg = (lib.dxrt_last_error_message() or b"").decode(errors="replace")
        raise DxError(tr("{what}: код ошибки {code}", what=what, code=f"{ret} {ERRORS.get(ret, '')}".strip())
                      + (f" — {msg}" if msg else ""))


def device_present() -> bool:
    """Есть ли плата DEEPX (драйвер dxrt_driver создаёт /dev/dxrt0 и /sys/class/dxrt)."""
    return any(Path("/dev").glob("dxrt[0-9]*")) or Path("/sys/class/dxrt").exists()


def availability() -> tuple:
    """(доступна ли DX-M1M, пояснение)."""
    if not device_present():
        return False, tr("плата DEEPX не найдена (нет /dev/dxrt0 — драйвер dxrt_driver не загружен)")
    try:
        lib = load_library()
    except DxError as exc:
        return False, str(exc)
    n = ctypes.c_int(0)
    if lib.dxrt_device_get_count(ctypes.byref(n)) != DXRT_OK or n.value < 1:
        return False, tr("DX-RT не видит устройство (проверьте службу dxrt.service)")
    return True, tr("готов")


def last_error() -> str:
    return _lib_error


# ------------------------------------------------------------------ status
@dataclass
class DeviceStatus:
    device_id: int = 0
    variant: str = ""                 # M1M / M1A …
    board: str = ""                   # M.2 …
    firmware: str = ""
    pcie: str = ""                    # Gen3 X2 [11:00:00]
    memory: str = ""                  # 1.92GiB
    temps: List[int] = field(default_factory=list)        # °C по ядрам
    clocks: List[int] = field(default_factory=list)       # МГц
    voltages: List[int] = field(default_factory=list)     # мВ (0 — ядро обесточено в простое)
    utilization: List[float] = field(default_factory=list)  # % по ядрам (данные службы dxrtd)
    mem_used: int = 0
    mem_total: int = 0
    monitoring: bool = False          # работает ли служба dxrtd (без неё загрузка всегда 0)

    @property
    def temp_max(self) -> Optional[int]:
        return max(self.temps) if self.temps else None

    @property
    def util_avg(self) -> float:
        return sum(self.utilization) / len(self.utilization) if self.utilization else 0.0


_static: dict = {}


def read_status(device_id: int = 0) -> Optional[DeviceStatus]:
    """Состояние платы или None, если она недоступна. Не требует прав root."""
    if not device_present():
        return None
    try:
        lib = load_library()
    except DxError:
        return None
    s = DeviceStatus(device_id)
    st = _static.get(device_id)
    if st is None:
        b = ctypes.create_string_buffer(256)

        def text(fn) -> str:
            return b.value.decode(errors="replace") if fn(device_id, b, 256) == DXRT_OK else ""

        total = ctypes.c_int64(0)
        lib.dxrt_device_get_memory_size_bytes(device_id, ctypes.byref(total))
        st = _static[device_id] = dict(variant=text(lib.dxrt_device_get_variant),
                                       board=text(lib.dxrt_device_get_board_type),
                                       firmware=text(lib.dxrt_device_get_firmware_version),
                                       pcie=text(lib.dxrt_device_get_pcie_info),
                                       memory=text(lib.dxrt_device_get_memory_size), mem_total=int(total.value))
        if not st["variant"] and not st["firmware"]:
            _static.pop(device_id, None)
            return None
    for k, v in st.items():
        setattr(s, k, v)
    for ch in range(CHANNELS):
        t, c, v, u = ctypes.c_int(), ctypes.c_uint32(), ctypes.c_uint32(), ctypes.c_double()
        if lib.dxrt_device_get_temperature(device_id, ch, ctypes.byref(t)) == DXRT_OK:
            s.temps.append(int(t.value))
        if lib.dxrt_device_get_npu_clock(device_id, ch, ctypes.byref(c)) == DXRT_OK:
            s.clocks.append(int(c.value))
        if lib.dxrt_device_get_voltage(device_id, ch, ctypes.byref(v)) == DXRT_OK:
            s.voltages.append(int(v.value))
        if lib.dxrt_device_get_core_utilization(device_id, ch, ctypes.byref(u)) == DXRT_OK and u.value >= 0:
            s.utilization.append(float(u.value))
    used, free, act = ctypes.c_uint64(), ctypes.c_uint64(), ctypes.c_int()
    if lib.dxrt_device_get_memory_used(device_id, ctypes.byref(used)) == DXRT_OK:
        s.mem_used = int(used.value)
        if lib.dxrt_device_get_memory_free(device_id, ctypes.byref(free)) == DXRT_OK and not s.mem_total:
            s.mem_total = int(used.value + free.value)
    if lib.dxrt_device_is_monitoring_active(device_id, ctypes.byref(act)) == DXRT_OK:
        s.monitoring = bool(act.value)
    return s


# ------------------------------------------------------------------ models
def _unpad(arr: np.ndarray, info: _TensorInfo, size: int) -> np.ndarray:
    """Выход NPU может быть в «выровненном NHWC» (число каналов дополнено до кратного 64)."""
    shape = [int(info.shape[k]) for k in range(max(0, min(info.ndim, MAX_DIMS)))]
    n = math.prod(shape) if shape else arr.size
    if arr.size == n:
        return arr.reshape(shape) if shape else arr
    c = shape[-1] if shape else 0
    if c and arr.size % (-(-c // 64) * 64) == 0:
        aligned = -(-c // 64) * 64
        out = arr.reshape(-1, aligned)[:, :c]
        if out.size == n:
            return out.reshape(shape)
    return arr[:n].reshape(shape) if arr.size >= n and shape else arr


class DxModel:
    """Модель .dxnn на DX-M1M. Вход — uint8 HxWxC (NHWC, нормализация встроена в модель),
    выход — список массивов в порядке выходов модели (обычно float32). Интерфейс как у npu.RknnModel."""

    def __init__(self, model_path: Path, device_id: int = 0):
        self.lib = load_library()
        self.path = Path(model_path)
        opts = _Options()
        opts.struct_size = ctypes.sizeof(_Options)
        opts.buffer_count = 1            # один буфер — минимум памяти на хосте (кадры идут по одному)
        opts.device_id = int(device_id)
        opts.use_ort = -1
        opts.show_model_info = 0
        self.engine = ctypes.c_void_p()
        _check(self.lib, self.lib.dxrt_engine_create(str(self.path).encode(), ctypes.byref(opts),
                                                     ctypes.byref(self.engine)), f"dxrt_engine_create({self.path.name})")
        try:
            size = ctypes.c_uint64()
            _check(self.lib, self.lib.dxrt_engine_get_input_size(self.engine, ctypes.byref(size)), "input_size")
            self.input_size = int(size.value)
            _check(self.lib, self.lib.dxrt_engine_get_output_size(self.engine, ctypes.byref(size)), "output_size")
            self._out_buf = np.empty(max(1, int(size.value)), np.uint8)
            self._result: Optional[list] = None
            self._cb = _CALLBACK(self._on_done)     # ссылка хранится, иначе сборщик мусора удалит обёртку
            _check(self.lib, self.lib.dxrt_engine_register_callback(self.engine, self._cb, None), "register_callback")
        except Exception:
            self.close()
            raise
        self.output_names: List[str] = []
        self._lock = threading.Lock()

    def _on_done(self, slices, count, user_arg, user_data) -> int:
        out, names = [], []
        for k in range(count):
            s = slices[k]
            dt = DTYPES.get(int(s.info.type), np.uint8)
            size = int(s.size_in_bytes)
            # копия из памяти DX-RT (данные действительны только внутри обратного вызова);
            # from_address + frombuffer в разы дешевле np.ctypeslib.as_array
            raw = np.frombuffer((ctypes.c_uint8 * size).from_address(s.data), np.uint8).copy() if size else \
                np.zeros(0, np.uint8)
            arr = raw.view(dt) if raw.size % np.dtype(dt).itemsize == 0 else raw
            out.append(_unpad(arr, s.info, int(s.size_in_bytes)))
            names.append(s.info.name.decode(errors="replace"))
        self._result = out
        if names and not self.output_names:
            self.output_names = names
        return 0

    def input_shape(self, i: int = 0) -> tuple:
        return (self.input_size,)

    def run(self, images: Sequence[np.ndarray]) -> List[np.ndarray]:
        arr = np.ascontiguousarray(images[0], dtype=np.uint8)
        if arr.nbytes != self.input_size:
            raise DxError(tr("{name}: размер входа {got} байт, модель ожидает {need}", name=self.path.name,
                             got=arr.nbytes, need=self.input_size))
        with self._lock:
            self._result = None
            t0 = time.perf_counter()
            _check(self.lib, self.lib.dxrt_engine_run(self.engine, arr.ctypes.data, self._out_buf.ctypes.data),
                   "dxrt_engine_run")
            dt = time.perf_counter() - t0
            out = self._result
        STATS["busy_s"] += dt
        STATS["calls"] += 1
        m = STATS["models"].setdefault(self.path.name, [0, 0.0])
        m[0] += 1
        m[1] += dt
        if out is None:
            raise DxError(tr("{name}: нет результата", name=self.path.name))
        return out

    def run_named(self, images: Sequence[np.ndarray]) -> dict:
        return dict(zip(self.output_names, self.run(images)))

    def close(self) -> None:
        if getattr(self, "engine", None) is not None and self.engine.value:
            self.lib.dxrt_engine_destroy(self.engine)
            self.engine = ctypes.c_void_p()

    def __del__(self):
        try:
            self.close()
        except Exception:  # noqa: BLE001
            pass
