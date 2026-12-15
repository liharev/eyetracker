"""Настройки с сервера (BSAI): регистрация анализатора и получение конфигурации.

Программа сама обращается к серверу — при запуске и по кнопке «Получить настройки сейчас»
(если получение настроек разрешено на странице «Сервер событий»):

    POST {адрес}/bsai/core/analyzer/connect          — регистрация
         заголовки Analyzer-Id, Analyzer-IP; тело {"Analyzer-Id": "<id>"}
    GET  {адрес}/bsai/core/analyzer/data?configVersion=N   — настройки
         заголовок Analyzer-Id; N — версия последних применённых настроек (0 — ещё не получали)

Регистрация выполняется и тогда, когда включена только отправка событий (на адрес сервера событий).

Ответ — JSON (можно в обёртке {"data": {...}}). Ключа нет — локальное значение не меняется. Ответ
проверяется целиком: если хоть одно значение неверное, не применяется ничего. «Изменений нет» —
ответ 204 / 304, пустое тело или тот же configVersion, что уже применён.

С сервера не меняются: имя и пароль администратора, база лиц, калибровка мониторов, а также
флажок «Получать настройки с сервера» и адрес сервера настроек (иначе можно потерять управление).
"""
from __future__ import annotations

import json
import logging
import re
import socket
from dataclasses import dataclass, field, fields
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

from . import modes as modes_mod
from .config import EVENT_CATEGORIES, Config
from .i18n import tr

log = logging.getLogger(__name__)

CONNECT_PATH = "/bsai/core/analyzer/connect"
DATA_PATH = "/bsai/core/analyzer/data"
EVENT_PATH = "/bsai/core/analyzer/event"
MAX_RESPONSE = 1 << 20

RETRY_S = 30.0            # повтор при запуске, если сервер недоступен (сеть ещё не поднялась)
RETRY_FOR_S = 300.0       # … но не дольше 5 минут


class RemoteConfigError(ValueError):
    """Ответ сервера с настройками отклонён (неверное значение, не JSON, чужой analyzerId…)."""


# ------------------------------------------------------------------ адреса
def base_of(url: str) -> str:
    """«http://host:port» из полного адреса (путь отбрасывается)."""
    u = urlsplit((url or "").strip())
    if u.scheme not in ("http", "https") or not u.netloc:
        return ""
    return f"{u.scheme}://{u.netloc}"


def config_base(server) -> str:
    """Адрес сервера настроек: из поля «Адрес сервера настроек», пусто — как у сервера событий.
    Если в поле вписан полный адрес (…/analyzer/data), известный путь отбрасывается."""
    raw = (server.config_url or "").strip().rstrip("/")
    if not raw:
        return base_of(server.url)
    u = urlsplit(raw)
    if u.scheme not in ("http", "https") or not u.netloc:
        return ""
    path = u.path.rstrip("/")
    for known in (server.data_path, server.connect_path, DATA_PATH, CONNECT_PATH, EVENT_PATH):
        if known and path.endswith(known.rstrip("/")):
            path = path[: len(path) - len(known.rstrip("/"))]
            break
    return f"{u.scheme}://{u.netloc}{path}"


def insecure(server) -> bool:
    """Настройки идут без шифрования (http://) — в сети их могут подменить."""
    return config_base(server).lower().startswith("http://")


def local_ip(url: str) -> str:
    """IP-адрес сетевого интерфейса, через который виден сервер (заголовок Analyzer-IP)."""
    u = urlsplit(url)
    host, port = u.hostname or "", u.port or (443 if u.scheme == "https" else 80)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect((socket.gethostbyname(host), port))     # UDP: пакеты не отправляются
            return s.getsockname()[0]
    except OSError:
        return ""


def _analyzer_id(server) -> str:
    from .server import analyzer_id
    return analyzer_id(server)


# ------------------------------------------------------------------ запросы
def register(server, base: str) -> None:
    """POST …/connect; исключение — если сервер не принял регистрацию."""
    from .server import JSON_TYPE, request

    url = base + (server.connect_path or CONNECT_PATH)
    aid = _analyzer_id(server)
    body = json.dumps({"Analyzer-Id": aid}).encode("utf-8")
    request("POST", url, {"Content-Type": JSON_TYPE, "Accept": "application/json, */*",
                          "Analyzer-Id": aid, "Analyzer-IP": local_ip(url)}, body, server.timeout_s)


def fetch(server, base: str, version: int) -> Optional[dict]:
    """GET …/data?configVersion=N → настройки (dict) или None, если изменений нет."""
    from .server import request

    url = f"{base}{server.data_path or DATA_PATH}?configVersion={int(version)}"
    status, raw = request("GET", url, {"Accept": "application/json, */*", "Analyzer-Id": _analyzer_id(server)},
                          timeout=server.timeout_s, limit=MAX_RESPONSE)
    if status in (204, 304):
        return None
    if len(raw) > MAX_RESPONSE:
        raise RemoteConfigError(tr("ответ сервера слишком большой"))
    text = raw.decode("utf-8", errors="replace").strip()
    if not text:
        return None
    try:
        data = json.loads(text)
    except ValueError:
        raise RemoteConfigError(tr("ответ сервера — не JSON")) from None
    if not isinstance(data, dict):
        raise RemoteConfigError(tr("ответ сервера — не объект JSON"))
    if isinstance(data.get("config"), dict):
        # ответ сервера BSAI: {"hashesVersion": 0, "configVersion": N, "config": {...}}
        inner = dict(data["config"])
        if not inner:
            return None              # настроек для этого устройства на сервере нет
        if "configVersion" in data:
            inner.setdefault("configVersion", data["configVersion"])
        data = inner
    elif "configVersion" not in data and isinstance(data.get("data"), dict):
        data = data["data"]          # обёртка {"data": {...}}
    if not set(data) - {"configVersion", "hashesVersion", "config"}:
        return None                  # {"hashesVersion": 0, "configVersion": 0} / "config": null — настроек нет
    return data


# ------------------------------------------------------------------ разбор
# раздел ответа → (раздел Config, допустимые поля; None — все поля раздела)
SECTIONS: Dict[str, Tuple[str, Optional[Tuple[str, ...]]]] = {
    "app": ("general", ("language", "autostart", "log_retention_days", "tray_icon", "tray_icon_color",
                        "control_mode")),
    "processing": ("processing", None),
    "presence": ("presence", None),
    "authorized": ("authorized", None),
    "stranger": ("stranger", None),
    "lock": ("lock", None),
    "gaze": ("gaze", ("enabled", "t1_s", "t2_s", "t3_s", "t4_s", "return_debounce_s", "face_lost_is_away",
                      "eyes_closed_is_away", "zone_margin")),
    "alerts": ("gaze", ("border_width", "border_color", "blink_interval_ms", "sound", "sound_repeat_s",
                        "volume")),
    "email": ("email", None),
    "schedule": ("schedule", None),
}
# допустимые значения строковых параметров
CHOICES: Dict[str, Tuple[str, ...]] = {
    "general.language": ("system", "ru", "en"),
    "general.tray_icon": ("attention", "always"),
    "general.tray_icon_color": ("auto", "light", "dark"),
    "processing.accelerator": ("auto", "npu", "dxm1m", "cpu"),
    "processing.npu_core": ("auto", "0", "1", "2"),
    "processing.gaze_backend": ("auto", "litert", "opencv"),
    "lock.method": ("auto", "custom"),
    "email.security": ("starttls", "ssl", "none"),
    "schedule.mode": ("interval", "daily"),
    "camera.backend": ("auto", "v4l2", "gstreamer", "ffmpeg"),
}
# поля, принимаемые с сервера только как строки специального вида
_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_PATH_RE = re.compile(r"^/[!-~]*$")
_HOST_RE = re.compile(r"^[A-Za-z0-9.\-:\[\]]+$")


@dataclass
class Applied:
    cfg: Config
    version: Optional[int]
    changed: List[str] = field(default_factory=list)
    ignored: List[str] = field(default_factory=list)


def _coerce(name: str, cur: Any, value: Any) -> Any:
    """Значение с сервера в тип локального параметра; RemoteConfigError — если не подходит."""
    bad = RemoteConfigError(tr("неверное значение {name}: {value}", name=name,
                               value=json.dumps(value, ensure_ascii=False)[:80]))
    if isinstance(cur, bool):
        if not isinstance(value, bool):
            raise bad
        return value
    if isinstance(cur, int):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or float(value) != int(value):
            raise bad
        value = int(value)
        if value < 0:
            raise bad
        return value
    if isinstance(cur, float):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or value < 0:
            raise bad
        return float(value)
    if isinstance(cur, str):
        if isinstance(value, (int, float)) and not isinstance(value, bool) and name in ("camera.source",
                                                                                        "processing.npu_core"):
            value = str(int(value))
        if not isinstance(value, str):
            raise bad
        if name in CHOICES and value not in CHOICES[name]:
            raise bad
        if name == "gaze.border_color" and not _COLOR_RE.match(value):
            raise bad
        return value
    raise bad


def _set(cfg: Config, section: str, name: str, value: Any) -> None:
    obj = getattr(cfg, section)
    setattr(obj, name, _coerce(f"{section}.{name}", getattr(obj, name), value))


def apply_remote(local: Config, data: dict) -> Applied:
    """Настройки с сервера поверх локальных → Applied. Всё или ничего: RemoteConfigError при любой ошибке."""
    if not isinstance(data, dict):
        raise RemoteConfigError(tr("ответ сервера — не объект JSON"))
    cfg = local.copy()
    srv = cfg.server
    ignored: List[str] = []

    version = data.get("configVersion")
    if version is not None and (isinstance(version, bool) or not isinstance(version, int) or version < 0):
        raise RemoteConfigError(tr("неверное значение {name}: {value}", name="configVersion", value=version))

    aid = data.get("analyzerId")
    if aid not in (None, "") and aid != _analyzer_id(local.server):
        raise RemoteConfigError(tr("настройки для другого устройства: analyzerId={aid}", aid=aid))

    # --- сервер событий
    if "cameraIds" in data:
        ids = data["cameraIds"]
        if not (isinstance(ids, list) and ids and all(isinstance(x, str) and x.strip() for x in ids)):
            raise RemoteConfigError(tr("неверное значение {name}: {value}", name="cameraIds", value=ids))
        srv.camera_id = ids[0].strip()
    u = urlsplit(srv.url or "")
    scheme = u.scheme if u.scheme in ("http", "https") else "http"
    host, port, path = u.hostname or "", u.port, u.path or EVENT_PATH
    if "bsaiHost" in data:
        host = data["bsaiHost"]
        if not (isinstance(host, str) and _HOST_RE.match(host)):
            raise RemoteConfigError(tr("неверное значение {name}: {value}", name="bsaiHost", value=host))
    if "bsaiPort" in data:
        port = data["bsaiPort"]
        if isinstance(port, str) and port.isdigit():
            port = int(port)
        if isinstance(port, bool) or not isinstance(port, int) or not 0 < port < 65536:
            raise RemoteConfigError(tr("неверное значение {name}: {value}", name="bsaiPort", value=port))
    for key, attr in (("bsaiHttpEvent", None), ("bsaiHttpConnect", "connect_path"),
                      ("bsaiAnalyzerData", "data_path")):
        if key in data:
            val = data[key]
            if not (isinstance(val, str) and _PATH_RE.match(val)):
                raise RemoteConfigError(tr("неверное значение {name}: {value}", name=key, value=val))
            if attr is None:
                path = val
            else:
                setattr(srv, attr, val)
    if any(k in data for k in ("bsaiHost", "bsaiPort", "bsaiHttpEvent")):
        if not host:
            raise RemoteConfigError(tr("не указан bsaiHost"))
        hostpart = f"[{host}]" if ":" in host and not host.startswith("[") else host
        srv.url = f"{scheme}://{hostpart}{':' + str(port) if port else ''}{path}"
    if "serverEnabled" in data:
        srv.enabled = _coerce("serverEnabled", True, data["serverEnabled"])
    if "serverTimeout" in data:
        srv.timeout_s = _coerce("serverTimeout", 1.0, data["serverTimeout"])

    # --- камера
    if "sources" in data:
        src = data["sources"]
        if not (isinstance(src, list) and src and isinstance(src[0], dict)):
            raise RemoteConfigError(tr("неверное значение {name}: {value}", name="sources", value=src))
        s0 = src[0]
        params = s0.get("params", {})
        if not isinstance(params, dict):
            raise RemoteConfigError(tr("неверное значение {name}: {value}", name="sources.params", value=params))
        merged = dict(params)
        if "source" in s0:
            merged.setdefault("source", s0["source"])
        names = {"source": "source", "cam_width": "width", "cam_height": "height", "fps": "fps",
                 "rotate": "rotate", "flip": "mirror", "backend": "backend"}
        for key, val in merged.items():
            if key not in names:
                ignored.append(f"sources.params.{key}")
                continue
            _set(cfg, "camera", names[key], val)
        if cfg.camera.rotate not in (0, 90, 180, 270):
            raise RemoteConfigError(tr("неверное значение {name}: {value}", name="rotate", value=cfg.camera.rotate))
        if cfg.camera.width <= 0 or cfg.camera.height <= 0 or cfg.camera.fps <= 0:
            raise RemoteConfigError(tr("неверный размер или частота кадров камеры"))
        if len(src) > 1:
            ignored.append("sources[1:]")

    # --- пользовательские режимы (заменяют список целиком) — до режима контроля
    if "modes" in data:
        m = data["modes"]
        if not isinstance(m, dict):
            raise RemoteConfigError(tr("неверное значение {name}: {value}", name="modes", value=m))
        new_modes: Dict[str, Dict[str, Any]] = {}
        for name, values in m.items():
            if not (isinstance(name, str) and name.strip() and isinstance(values, dict)):
                raise RemoteConfigError(tr("неверное значение {name}: {value}", name="modes", value=name))
            clean = {}
            for f, v in values.items():
                if f not in modes_mod.FIELDS:
                    ignored.append(f"modes.{name}.{f}")
                    continue
                section, fname = f.split(".")
                clean[f] = _coerce(f, getattr(getattr(local, section), fname), v)
            new_modes[name.strip()] = clean
        cfg.modes = new_modes

    # --- режим контроля: сначала значения режима, затем явно переданные параметры
    app_sec = data.get("app")
    if isinstance(app_sec, dict) and "control_mode" in app_sec:
        cm = app_sec["control_mode"]
        if not isinstance(cm, str) or not (cm in modes_mod.BUILTIN or (cm.startswith("user:") and cm[5:] in cfg.modes)):
            raise RemoteConfigError(tr("неверное значение {name}: {value}", name="app.control_mode", value=cm))
        cfg.general.control_mode = cm
        modes_mod.apply(cfg, modes_mod.mode_values(cfg, cm))

    # --- обычные разделы
    for key, (section, allowed) in SECTIONS.items():
        if key not in data:
            continue
        sec = data[key]
        if not isinstance(sec, dict):
            raise RemoteConfigError(tr("неверное значение {name}: {value}", name=key, value=sec))
        names = {f.name for f in fields(getattr(cfg, section))}
        for name, val in sec.items():
            if key == "app" and name == "control_mode":
                continue
            if name not in names or (allowed is not None and name not in allowed):
                ignored.append(f"{key}.{name}")
                continue
            _set(cfg, section, name, val)

    # --- уведомления
    if "notify" in data:
        n = data["notify"]
        if not isinstance(n, dict):
            raise RemoteConfigError(tr("неверное значение {name}: {value}", name="notify", value=n))
        for name, val in n.items():
            if name == "save_snapshots":
                cfg.notify.save_snapshots = _coerce("notify.save_snapshots", True, val)
            elif name == "routes":
                if not isinstance(val, dict):
                    raise RemoteConfigError(tr("неверное значение {name}: {value}", name="notify.routes", value=val))
                for cat, route in val.items():
                    if cat not in EVENT_CATEGORIES:
                        ignored.append(f"notify.routes.{cat}")
                        continue
                    if not isinstance(route, dict):
                        raise RemoteConfigError(tr("неверное значение {name}: {value}", name=f"notify.routes.{cat}",
                                                   value=route))
                    r = cfg.notify.routes[cat]
                    for k, v in route.items():
                        if k in ("email", "log", "digest", "server"):
                            setattr(r, k, _coerce(f"notify.routes.{cat}.{k}", True, v))
                        else:
                            ignored.append(f"notify.routes.{cat}.{k}")
            else:
                ignored.append(f"notify.{name}")

    # --- проверки, которые нельзя сделать по одному значению
    if cfg.schedule.mode == "daily":
        from .mailer import parse_times
        try:
            if not parse_times(cfg.schedule.daily_times):
                raise ValueError(cfg.schedule.daily_times)
        except ValueError:
            raise RemoteConfigError(tr("неверное значение {name}: {value}", name="schedule.daily_times",
                                       value=cfg.schedule.daily_times)) from None
    if cfg.lock.method == "custom" and not cfg.lock.custom_command.strip():
        raise RemoteConfigError(tr("lock.method=custom без lock.custom_command"))
    from .server import valid_analyzer_id
    if not valid_analyzer_id(cfg.server.analyzer_id):
        raise RemoteConfigError(tr("неверное значение {name}: {value}", name="analyzerId", value=cfg.server.analyzer_id))

    known = {"configVersion", "analyzerId", "cameraIds", "bsaiHost", "bsaiPort", "bsaiHttpEvent", "bsaiHttpConnect",
             "bsaiAnalyzerData", "serverEnabled", "serverTimeout", "sources", "modes", "notify", *SECTIONS}
    ignored += [k for k in data if k not in known]

    # флажок и адрес сервера настроек, имя и пароль, калибровка — только локальные
    cfg.server.config_enabled = local.server.config_enabled
    cfg.server.config_url = local.server.config_url
    cfg.auth = local.auth
    cfg.gaze.monitors = local.gaze.monitors
    cfg.validate()
    if version is not None:
        cfg.server.config_version = version
    return Applied(cfg, version, changed_keys(local, cfg), ignored)


def changed_keys(a: Config, b: Config) -> List[str]:
    """Какие параметры отличаются («раздел.поле»; служебная версия настроек не считается)."""
    out: List[str] = []

    def walk(x, y, prefix):
        if isinstance(x, dict) and isinstance(y, dict):
            for k in sorted(set(x) | set(y), key=str):
                walk(x.get(k), y.get(k), f"{prefix}.{k}" if prefix else str(k))
        elif x != y:
            out.append(prefix)
    da, db = a.to_dict(), b.to_dict()
    for d in (da, db):
        d.pop("auth", None)
        d["server"].pop("config_version", None)
    walk(da, db, "")
    return out


# ------------------------------------------------------------------ сеанс
@dataclass
class SyncResult:
    ok: bool                         # все шаги выполнены (повтор не нужен)
    data: Optional[dict] = None      # полученные настройки (применяются в потоке программы)
    unchanged: bool = False          # сервер ответил «изменений нет»
    error: str = ""                  # сервер недоступен / не принял запрос
    rejected: str = ""               # ответ получен, но не годится (не JSON…)
    registered: List[str] = field(default_factory=list)
    fetched: bool = False            # запрашивались ли настройки


def sync(cfg: Config, fetch_config: bool) -> SyncResult:
    """Регистрация на сервере событий и сервере настроек (если включены), затем — получение настроек.
    Вызывается в отдельном потоке; настройки не применяет: это делает программа (apply_remote к текущим
    настройкам — чтобы не потерять изменения, сделанные администратором, пока шли повторы)."""
    from .server import describe_error

    srv = cfg.server
    bases: List[str] = []
    if srv.enabled and base_of(srv.url):
        bases.append(base_of(srv.url))
    cbase = config_base(srv) if fetch_config else ""
    if fetch_config and not cbase:
        return SyncResult(True, error=tr("не указан адрес сервера настроек"), fetched=True)
    if cbase and cbase not in bases:
        bases.append(cbase)
    res = SyncResult(True, fetched=fetch_config)
    for base in bases:
        try:
            register(srv, base)
            res.registered.append(base)
            log.info("Регистрация на сервере %s выполнена", base)
        except Exception as exc:  # noqa: BLE001
            res.ok = False
            res.error = tr("регистрация на {base} не выполнена: {err}", base=base, err=describe_error(exc))
            log.warning("Регистрация на сервере %s не выполнена: %s", base, describe_error(exc))
    if not fetch_config:
        return res
    try:
        data = fetch(srv, cbase, srv.config_version)
    except RemoteConfigError as exc:
        res.rejected = str(exc)
        return res
    except Exception as exc:  # noqa: BLE001
        res.ok = False
        res.error = tr("настройки не получены: {err}", err=describe_error(exc))
        return res
    if data is None or (srv.config_version != 0 and data.get("configVersion") == srv.config_version):
        res.unchanged = True
    else:
        res.data = data
    return res
