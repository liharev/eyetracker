"""Выбор ускорителя нейросетей: встроенный NPU RK3588 или DEEPX DX-M1M.

Режим «Автоматически»: основной — встроенный NPU (он ближе к памяти и не тратит шину PCIe).
Если встроенный NPU заметно загружен другими программами, поиск/распознавание лиц и оценка
взгляда переносятся на DX-M1M, а когда NPU освобождается — возвращаются обратно.

Загрузка встроенного NPU другими программами берётся:
* из /sys/kernel/debug/rknpu/load — если файл доступен (обычно только root);
* иначе — по задержке наших собственных вызовов NPU: занятый чужими задачами NPU ставит
  наши в очередь, и время вызова растёт. Для очереди с одним обслуживающим устройством
  загрузка ρ ≈ 1 − t₀/t, где t₀ — время вызова на свободном NPU (минимум за долгое время),
  t — текущее. Пока программа работает на DX-M1M, встроенный NPU проверяется короткой
  пробной задачей (≈1 мс раз в несколько секунд).
"""
from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Deque, Dict, Optional, Tuple

RK = "rk"     # встроенный NPU RK3588
DX = "dx"     # DEEPX DX-M1M
CPU = "cpu"

NAMES = {RK: "NPU RK3588", DX: "DX-M1M", CPU: "CPU"}


def open_model(path: Path, core: str = "auto"):
    """Модель для NPU: .dxnn — DX-M1M, .rknn — встроенный NPU. Интерфейс одинаковый:
    run(images) → список массивов, output_names."""
    if Path(path).suffix == ".dxnn":
        from .dxrt import DxModel

        return DxModel(path)
    from .npu import RknnModel

    return RknnModel(path, core)


def backend_of(path) -> str:
    return DX if path is not None and Path(path).suffix == ".dxnn" else RK


# ---------------------------------------------------------------- load estimate
class LatencyLoad:
    """Оценка загрузки NPU по задержке собственных вызовов (по каждой модели отдельно)."""

    MIN_SAMPLES = 8          # сколько вызовов нужно, чтобы базовое время t₀ было надёжным
    FRESH_S = 6.0            # оценка устаревает, если вызовов не было дольше

    def __init__(self):
        self._lock = threading.Lock()
        self._m: Dict[str, list] = {}   # имя → [t₀, сглаженное t, число вызовов, время последнего]

    def record(self, name: str, dt: float, now: Optional[float] = None) -> None:
        now = time.monotonic() if now is None else now
        with self._lock:
            m = self._m.get(name)
            if m is None:
                self._m[name] = [dt, dt, 1, now]
                return
            base, ema, n, _ = m
            # t₀ — минимум с очень медленным «всплытием» (частота NPU, температура меняются)
            base = dt if dt < base else base + (dt - base) * 0.002
            ema = ema + (dt - ema) * 0.3
            m[:] = [base, ema, n + 1, now]

    def load(self, now: Optional[float] = None) -> Optional[float]:
        """Загрузка 0..100 % или None, если данных мало/они устарели."""
        now = time.monotonic() if now is None else now
        best = None
        with self._lock:
            for base, ema, n, t in self._m.values():
                if n < self.MIN_SAMPLES or now - t > self.FRESH_S or base <= 0:
                    continue
                rho = max(0.0, 1.0 - base / ema) * 100.0 if ema > 0 else 0.0
                best = rho if best is None else max(best, rho)
        return best

    def reset(self) -> None:
        with self._lock:
            self._m.clear()


LATENCY = LatencyLoad()


def rknpu_debugfs_load() -> Optional[Tuple[float, list]]:
    """Загрузка ядер встроенного NPU из debugfs: (среднее, [по ядрам]) или None (нет прав)."""
    try:
        with open("/sys/kernel/debug/rknpu/load") as fh:
            txt = fh.read()
    except OSError:
        return None
    cores = []
    for part in txt.split(","):
        if "%" in part:
            try:
                cores.append(int(part.split("%")[0].split()[-1]))
            except (ValueError, IndexError):
                pass
    return (sum(cores) / len(cores), cores) if cores else None


# ---------------------------------------------------------------- selector
@dataclass
class OffloadSettings:
    high: float = 60.0       # % загрузки встроенного NPU, при которой работа уходит на DX-M1M
    low: float = 30.0        # % — ниже этого работа возвращается на встроенный NPU
    up_s: float = 3.0        # сколько секунд загрузка должна держаться выше high
    down_s: float = 20.0     # … и ниже low (дольше — чтобы не «прыгать» туда-обратно)


class OffloadSelector:
    """Гистерезис: RK → DX при устойчивой загрузке ≥ high, DX → RK при устойчивой ≤ low."""

    def __init__(self, settings: Optional[OffloadSettings] = None, start: str = RK):
        self.s = settings or OffloadSettings()
        self.current = start
        self._since: Optional[float] = None
        self.history: Deque[Tuple[float, Optional[float]]] = deque(maxlen=120)

    def update(self, now: float, load: Optional[float]) -> Optional[str]:
        """Возвращает новый ускоритель, если пора переключиться, иначе None."""
        self.history.append((now, load))
        if load is None:
            self._since = None
            return None
        want = None
        if self.current == RK and load >= self.s.high:
            want, hold = DX, self.s.up_s
        elif self.current == DX and load <= self.s.low:
            want, hold = RK, self.s.down_s
        if want is None:
            self._since = None
            return None
        if self._since is None:
            self._since = now
        if now - self._since >= hold:
            self.current = want
            self._since = None
            return want
        return None
