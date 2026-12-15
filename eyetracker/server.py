"""Отправка событий на сервер: HTTP POST с JSON.

    POST http://192.168.52.172:9996/bsai/core/analyzer/event
    {"analyzerId": "rock-5t", "eventType": "UNKNOWN_FACE", "cameraId": "camera0",
     "timestamp": 1684381346000,
     "payload": {"person_id": "unknown", "temp": "", "mask": false}}

* analyzerId — идентификатор устройства (из настроек; пусто — имя компьютера). Он же передаётся в
  заголовке запроса «Analyzer-Id». Настройки с сервера — eyetracker/remote_config.py.
* eventType — тип события (EVENT_TYPES), cameraId — идентификатор камеры из настроек.
* timestamp — время события в миллисекундах от 1970-01-01 UTC (как Date.now() в JavaScript).
* payload.person_id — имя распознанного лица, «unknown» — лицо не из базы, «» — в событии нет лица
  (или оно ещё не распознано);
  payload.temp — температура лица с тепловизора (°C); тепловизора пока нет — «»;
  payload.mask — true / false (маска на лице), «» — лица нет или маску определить не удалось.

События отправляются в отдельном потоке и не задерживают обработку кадров. Пока сервер недоступен,
они копятся в очереди на диске (до MAX_QUEUE) и уходят по порядку, когда связь появится.
"""
from __future__ import annotations

import json
import logging
import re
import socket
import threading
import time
import urllib.error
from pathlib import Path
from typing import Dict, List, Optional, Tuple

log = logging.getLogger(__name__)

MAX_QUEUE = 5000
RETRY_MIN_S = 5.0
RETRY_MAX_S = 120.0

# (категория, тип события в программе) → eventType на сервере
EVENT_TYPES: Dict[Tuple[str, str], str] = {
    ("presence", "person_appeared"): "PERSON_APPEARED",
    ("presence", "person_left"): "PERSON_LEFT",
    ("recognition", "authorized_recognized"): "AUTHORIZED_FACE",
    ("recognition", "unknown_face"): "UNKNOWN_FACE",
    ("lock_absence", "screen_locked"): "SCREEN_LOCKED_ABSENCE",
    ("lock_unauthorized", "screen_locked"): "SCREEN_LOCKED_UNAUTHORIZED",
    ("lock_stranger", "screen_locked"): "SCREEN_LOCKED_STRANGER",
    ("gaze", "gaze_stage_red"): "GAZE_AWAY_BORDER",
    ("gaze", "gaze_stage_blink"): "GAZE_AWAY_BLINK",
    ("gaze", "gaze_stage_sound"): "GAZE_AWAY_SOUND",
    ("gaze", "gaze_email"): "GAZE_AWAY_LONG",
    ("gaze", "gaze_returned"): "GAZE_RETURNED",
    ("gaze", "gaze_reset"): "GAZE_ALERT_RESET",
    ("system", "lock_failed"): "SCREEN_LOCK_FAILED",
    ("system", "app_started"): "APP_STARTED",
    ("system", "app_stopped"): "APP_STOPPED",
    ("system", "paused"): "MONITORING_PAUSED",
    ("system", "resumed"): "MONITORING_RESUMED",
    ("system", "login_ok"): "ADMIN_LOGIN",
    ("system", "login_failed"): "ADMIN_LOGIN_FAILED",
    ("system", "credentials_created"): "ADMIN_CREDENTIALS_SET",
    ("system", "password_changed"): "PASSWORD_CHANGED",
    ("system", "settings_changed"): "SETTINGS_CHANGED",
    ("system", "face_added"): "FACE_ADDED",
    ("system", "face_removed"): "FACE_REMOVED",
    ("system", "journal_cleared"): "LOG_CLEARED",
    ("system", "gaze_calibrated"): "GAZE_CALIBRATED",
    ("system", "monitors_changed"): "MONITORS_CHANGED",
    ("system", "accelerator_switch"): "ACCELERATOR_SWITCHED",
    ("system", "camera_error"): "CAMERA_ERROR",
    ("system", "camera_restored"): "CAMERA_RESTORED",
    ("system", "server_queue_cleared"): "SERVER_QUEUE_CLEARED",
    ("system", "config_applied"): "CONFIG_APPLIED",
    ("system", "config_rejected"): "CONFIG_REJECTED",
}
TEST_EVENT_TYPE = "TEST_EVENT"


def event_type(category: str, etype: str) -> str:
    """eventType для события программы; неизвестные — тип программы в верхнем регистре."""
    return EVENT_TYPES.get((category, etype)) or EVENT_TYPES.get(("system", etype)) or etype.upper()


# заголовки HTTP — только ASCII: латиница, цифры и несколько знаков, как в «domophone-b22-kpp-2»
ANALYZER_ID_RE = re.compile(r"^[A-Za-z0-9._:@-]+$")


def analyzer_id(cfg) -> str:
    return cfg.analyzer_id or socket.gethostname()


def valid_analyzer_id(value: str) -> bool:
    """Пусто (имя компьютера) или латиница, цифры и знаки . _ : @ - (значение уходит в заголовок HTTP)."""
    return not value or bool(ANALYZER_ID_RE.match(value))


def build_message(cfg, ev) -> dict:
    """Сообщение для сервера по событию программы (eyetracker.events.Event)."""
    d = ev.details or {}
    person = d.get("person", "")
    mask = d.get("mask")
    temp = d.get("temp")
    return {
        "analyzerId": analyzer_id(cfg),
        "eventType": event_type(ev.category, ev.type),
        "cameraId": cfg.camera_id or "camera0",
        "timestamp": int(round(ev.ts * 1000)),
        "payload": {
            "person_id": person if isinstance(person, str) else str(person),
            "temp": round(float(temp), 1) if isinstance(temp, (int, float)) else "",
            "mask": mask if isinstance(mask, bool) else "",
        },
    }


def example_request(cfg) -> str:
    """Пример запроса с текущими настройками: строка запроса, заголовки и тело JSON (для копирования)."""
    from urllib.parse import urlsplit

    ev = type("Ev", (), {"details": {"person": "unknown", "mask": False}, "category": "lock_stranger",
                         "type": "screen_locked", "ts": time.time()})()
    msg = build_message(cfg, ev)
    u = urlsplit(cfg.url or "http://192.168.52.172:9996/bsai/core/analyzer/event")
    return (f"POST {u.path or '/'}{'?' + u.query if u.query else ''} HTTP/1.1\n"
            f"Host: {u.netloc}\n"
            "Content-Type: application/json\n"
            f"Analyzer-Id: {msg['analyzerId']}\n\n"
            + json.dumps(msg, ensure_ascii=False, indent=4))


# Только «application/json», без «; charset=utf-8»: сервер BSAI с параметром charset не разбирает тело
# («Failed to parse analyzer event», HTTP 400). Тело JSON и так в UTF-8 (RFC 8259).
JSON_TYPE = "application/json"


class HttpStatusError(OSError):
    """Сервер ответил кодом не 2xx; detail — пояснение из тела ответа (поле error / message), если есть."""

    def __init__(self, code: int, reason: str, detail: str = ""):
        text = f"HTTP {code} {reason}".strip()
        super().__init__(f"{text}: {detail}" if detail else text)
        self.code, self.reason, self.detail = code, reason, detail


def _error_detail(body: bytes) -> str:
    """Пояснение сервера из тела ответа с ошибкой: поле error/message (+ errorCode) или начало текста."""
    text = body.decode("utf-8", errors="replace").strip()
    try:
        d = json.loads(text)
    except ValueError:
        return " ".join(text.split())[:200]
    if not isinstance(d, dict):
        return text[:200]
    msg = str(d.get("message") or d.get("error") or "").strip()
    code = d.get("errorCode")
    return (f"{msg} (errorCode {code})" if code is not None and msg else msg)[:200]


def request(method: str, url: str, headers: Dict[str, str], body: Optional[bytes] = None,
            timeout: float = 5.0, limit: int = 65536) -> Tuple[int, bytes]:
    """HTTP-запрос с заголовками в точности как заданы (urllib переписывает «Analyzer-Id» в
    «Analyzer-id»; по стандарту регистр не важен, но не все серверы так считают).
    Системный прокси не используется — сервер обычно в локальной сети. → (код, тело);
    HttpStatusError — если код не 2xx (кроме 304)."""
    import http.client
    from urllib.parse import urlsplit

    u = urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError(f"bad url: {url}")
    cls = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
    conn = cls(u.hostname, u.port, timeout=timeout)
    try:
        conn.putrequest(method, (u.path or "/") + ("?" + u.query if u.query else ""), skip_accept_encoding=True)
        for k, v in headers.items():
            conn.putheader(k, v)
        if body is not None:
            conn.putheader("Content-Length", str(len(body)))
        conn.endheaders(body)
        resp = conn.getresponse()
        data = resp.read(limit + 1)
        if not (200 <= resp.status < 300 or resp.status == 304):
            raise HttpStatusError(resp.status, resp.reason, _error_detail(data[:4096]))
        return resp.status, data
    finally:
        conn.close()


def post(url: str, message: dict, timeout: float) -> None:
    """Отправить одно сообщение; исключение — если сервер не принял его."""
    body = json.dumps(message, ensure_ascii=False).encode("utf-8")
    request("POST", url, {"Content-Type": JSON_TYPE, "Accept": "application/json, */*",
                          "Analyzer-Id": message["analyzerId"]}, body, timeout)


def describe_error(exc: BaseException) -> str:
    if isinstance(exc, HttpStatusError):
        return str(exc)
    if isinstance(exc, socket.timeout):
        return "timeout"
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code} {exc.reason}"
    if isinstance(exc, urllib.error.URLError):
        return str(exc.reason)
    return str(exc) or exc.__class__.__name__


class ServerSender:
    """Очередь отправки на сервер с повторами; очередь хранится на диске (переживает перезапуск)."""

    def __init__(self, cfg, spool: Optional[Path] = None):
        self.cfg = cfg
        self.spool = Path(spool) if spool else None
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._queue: List[dict] = self._load()
        self.sent = 0
        self.dropped = 0
        self.last_error = ""
        self.last_ok: Optional[float] = None
        self._thread: Optional[threading.Thread] = None

    # ---------------------------------------------------------------- очередь
    def _load(self) -> List[dict]:
        if not self.spool or not self.spool.is_file():
            return []
        out = []
        for line in self.spool.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
        return out[-MAX_QUEUE:]

    def _save(self) -> None:
        if not self.spool:
            return
        try:
            self.spool.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.spool.with_suffix(".tmp")
            tmp.write_text("".join(json.dumps(m, ensure_ascii=False) + "\n" for m in self._queue), encoding="utf-8")
            tmp.replace(self.spool)
        except OSError as exc:
            log.warning("Очередь событий для сервера не сохранена: %s", exc)

    def clear(self) -> int:
        """Удалить все неотправленные события из очереди (и с диска). → сколько удалено."""
        with self._lock:
            n = len(self._queue)
            self._queue = []
            self._save()
        return n

    @property
    def queued(self) -> int:
        with self._lock:
            return len(self._queue)

    def set_config(self, cfg) -> None:
        self.cfg = cfg
        self._wake.set()

    def submit(self, ev) -> None:
        """Поставить событие программы в очередь (если отправка включена и событие для сервера)."""
        if not (self.cfg.enabled and self.cfg.url):
            return
        msg = build_message(self.cfg, ev)
        with self._lock:
            self._queue.append(msg)
            if len(self._queue) > MAX_QUEUE:
                self.dropped += len(self._queue) - MAX_QUEUE
                del self._queue[:-MAX_QUEUE]
            self._save()
        self._wake.set()

    def send_test(self) -> Tuple[bool, str]:
        """Тестовое сообщение сразу (в обход очереди): (успех, текст ответа или ошибки)."""
        msg = build_message(self.cfg, type("Ev", (), {"details": {}, "category": "system", "type": "test",
                                                      "ts": time.time()})())
        msg["eventType"] = TEST_EVENT_TYPE
        try:
            post(self.cfg.url, msg, self.cfg.timeout_s)
        except Exception as exc:  # noqa: BLE001
            return False, describe_error(exc)
        return True, json.dumps(msg, ensure_ascii=False)

    # ---------------------------------------------------------------- поток
    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="server-events", daemon=True)
            self._thread.start()

    def stop(self, flush_s: float = 2.0) -> None:
        """Остановка; если сервер доступен — сначала даём уйти последним событиям (остальные
        сохранены в очереди на диске и уйдут при следующем запуске)."""
        deadline = time.monotonic() + flush_s
        while self._thread is not None and self.queued and not self.last_error and time.monotonic() < deadline:
            self._wake.set()
            time.sleep(0.05)
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout=3)

    def _run(self) -> None:
        delay = RETRY_MIN_S
        while not self._stop.is_set():
            with self._lock:
                msg = self._queue[0] if self._queue else None
            cfg = self.cfg
            if msg is None or not (cfg.enabled and cfg.url):
                self._wake.wait(30)
                self._wake.clear()
                continue
            try:
                post(cfg.url, msg, cfg.timeout_s)
            except Exception as exc:  # noqa: BLE001
                err = describe_error(exc)
                if err != self.last_error:
                    log.warning("Сервер событий недоступен (%s): %s; событий в очереди: %d", cfg.url, err,
                                self.queued)
                self.last_error = err
                self._wake.wait(delay)
                self._wake.clear()
                delay = min(RETRY_MAX_S, delay * 2)
                continue
            delay = RETRY_MIN_S
            if self.last_error:
                log.info("Связь с сервером событий восстановлена")
            self.last_error = ""
            self.last_ok = time.time()
            self.sent += 1
            with self._lock:
                if self._queue and self._queue[0] is msg:
                    self._queue.pop(0)
                self._save()
