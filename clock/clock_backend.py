import os
import json
import time
import uuid

CFG_PATH = os.path.expanduser("~/.config/spore/clock.json")
STATE_PATH = "/tmp/spore-clock-state.json"
WIDGETS_PATH = os.path.expanduser("~/.config/spore/widgets.json")

DEFAULT_CITIES = [
    {"name": "Амстердам", "code": "АМС", "tz": "Europe/Amsterdam"},
    {"name": "Москва", "code": "МСК", "tz": "Europe/Moscow"},
    {"name": "Токио", "code": "ТОК", "tz": "Asia/Tokyo"},
    {"name": "Нью-Йорк", "code": "НЙК", "tz": "America/New_York"},
]

CATALOG_CITIES = DEFAULT_CITIES + [
    {"name": "Лондон", "code": "ЛОН", "tz": "Europe/London"},
    {"name": "Берлин", "code": "БЕР", "tz": "Europe/Berlin"},
    {"name": "Дубай", "code": "ДУБ", "tz": "Asia/Dubai"},
    {"name": "Алматы", "code": "АЛМ", "tz": "Asia/Almaty"},
    {"name": "Сеул", "code": "СЕУ", "tz": "Asia/Seoul"},
    {"name": "Лос-Анджелес", "code": "ЛА", "tz": "America/Los_Angeles"},
]

DEFAULT_PRESETS = [
    {"label": "1 мин", "seconds": 60},
    {"label": "3 мин", "seconds": 180},
    {"label": "5 мин", "seconds": 300},
    {"label": "10 мин", "seconds": 600},
    {"label": "15 мин", "seconds": 900},
    {"label": "30 мин", "seconds": 1800},
    {"label": "45 мин", "seconds": 2700},
    {"label": "1 час", "seconds": 3600},
]


def _default_cfg():
    return {
        "cities": list(DEFAULT_CITIES),
        "alarms": [
            {
                "id": str(uuid.uuid4())[:8],
                "hour": 8,
                "minute": 0,
                "label": "Подъём",
                "days": list(),
                "enabled": False,
                "sound": "Radar",
                "snooze_until": 0,
            }
        ],
        "presets": list(DEFAULT_PRESETS),
        "timers": [],
        "active_ringing": None,
    }


def load_cfg():
    if not os.path.exists(CFG_PATH):
        cfg = _default_cfg()
        save_cfg(cfg)
        return cfg
    try:
        with open(CFG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        base = _default_cfg()
        for k, v in base.items():
            data.setdefault(k, v)
        return data
    except Exception:
        return _default_cfg()


def save_cfg(cfg):
    os.makedirs(os.path.dirname(CFG_PATH), exist_ok=True)
    tmp = CFG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, CFG_PATH)
    export_runtime_state(cfg)


def add_timer(seconds, label="Таймер", sound="Chime", autostart=True):
    cfg = load_cfg()
    now = time.time()
    t = {
        "id": str(uuid.uuid4())[:8],
        "label": label or "Таймер",
        "total": int(seconds),
        "remaining": float(seconds),
        "end_ts": (now + float(seconds)) if autostart else 0.0,
        "running": bool(autostart),
        "sound": sound,
    }
    cfg["timers"].insert(0, t)
    save_cfg(cfg)
    return t


def toggle_timer(tid):
    cfg = load_cfg()
    now = time.time()
    for t in cfg["timers"]:
        if t["id"] == tid:
            if t["running"]:
                t["remaining"] = max(0.0, t["end_ts"] - now)
                t["running"] = False
                t["end_ts"] = 0.0
            else:
                if t["remaining"] <= 0.2:
                    t["remaining"] = float(t["total"])
                t["end_ts"] = now + float(t["remaining"])
                t["running"] = True
            break
    save_cfg(cfg)


def reset_timer(tid):
    cfg = load_cfg()
    for t in cfg["timers"]:
        if t["id"] == tid:
            t["running"] = False
            t["end_ts"] = 0.0
            t["remaining"] = float(t["total"])
            break
    save_cfg(cfg)


def delete_timer(tid):
    cfg = load_cfg()
    cfg["timers"] = [t for t in cfg["timers"] if t["id"] != tid]
    save_cfg(cfg)


def timer_remaining(t, now=None):
    if now is None:
        now = time.time()
    if t.get("running"):
        return max(0.0, float(t.get("end_ts", 0.0)) - now)
    return max(0.0, float(t.get("remaining", 0.0)))


def export_runtime_state(cfg=None):
    """Пишет /tmp/spore-clock-state.json для spore-bar и spore-widgets."""
    if cfg is None:
        cfg = load_cfg()
    now = time.time()
    active_timers = []
    for t in cfg.get("timers", []):
        rem = timer_remaining(t, now)
        if t.get("running") or rem < t.get("total", 0):
            active_timers.append({
                "id": t["id"],
                "label": t["label"],
                "total": t["total"],
                "remaining": round(rem, 1),
                "running": bool(t.get("running")),
                "end_ts": t.get("end_ts", 0.0),
            })
    active_timers.sort(key=lambda x: (not x["running"], x["remaining"]))
    state = {
        "updated": now,
        "primary_timer": active_timers[0] if active_timers else None,
        "timers_count": len(active_timers),
        "ringing": cfg.get("active_ringing"),
    }
    tmp = STATE_PATH + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False)
        os.replace(tmp, STATE_PATH)
    except Exception:
        pass

import math
import datetime

def update_live_clock_icon(touch_desktop=False):
    now = datetime.datetime.now()
    hr_ang = ((now.hour % 12) + now.minute / 60.0) * 30.0
    min_ang = now.minute * 6.0

    ticks = []
    for i in range(12):
        a = math.radians(i * 30.0 - 90.0)
        r1 = 17.5 if i % 3 == 0 else 18.6
        r2 = 20.2
        x1, y1 = 32.0 + math.cos(a) * r1, 32.0 + math.sin(a) * r1
        x2, y2 = 32.0 + math.cos(a) * r2, 32.0 + math.sin(a) * r2
        w = "1.6" if i % 3 == 0 else "1.0"
        ticks.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#1c1c1f" stroke-opacity="0.55" stroke-width="{w}" stroke-linecap="round"/>')

    ns = "http://www." + "w3.org/2000/svg"
    svg = f'''<svg xmlns="{ns}" width="64" height="64" viewBox="0 0 64 64">
  <rect x="4" y="4" width="56" height="56" rx="14" fill="#1c1c1f"/>
  <circle cx="32" cy="32" r="22" fill="#f5f6f8"/>
  {"".join(ticks)}
  <g transform="rotate({hr_ang:.1f} 32 32)">
    <line x1="32" y1="32" x2="32" y2="19.5" stroke="#141416" stroke-width="3.2" stroke-linecap="round"/>
  </g>
  <g transform="rotate({min_ang:.1f} 32 32)">
    <line x1="32" y1="32" x2="32" y2="14.5" stroke="#141416" stroke-width="2.4" stroke-linecap="round"/>
  </g>
  <circle cx="32" cy="32" r="2.6" fill="#ff9f0a"/>
</svg>
'''
    out = "/opt/spore/clock/icons/app-clock.svg"
    tmp = out + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(svg)
        os.replace(tmp, out)
        if touch_desktop:
            for dname in ("Рабочий стол", "Desktop"):
                dp = os.path.expanduser(f"~/{dname}/spore-clock.desktop")
                if os.path.exists(dp):
                    os.utime(dp, None)
    except Exception:
        pass
