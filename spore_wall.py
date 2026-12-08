#!/usr/bin/env python3
"""Обои SPORE OS без привязки к имени монитора (eDP-1, Virtual-1, HDMI-A-1 ...)."""
import json, os, re, subprocess

FALLBACK = "/opt/spore/wallpapers/official/13-twilight.jpg"


def _run(cmd, timeout=3):
    try:
        return subprocess.check_output(cmd, stderr=subprocess.DEVNULL, timeout=timeout).decode("utf-8", "ignore")
    except Exception:
        return ""


def monitor_names():
    """Подключённые выходы из xrandr: ['Virtual-1'] / ['eDP-1', 'HDMI-1'] ..."""
    names = []
    for line in _run(["xrandr", "--query"]).splitlines():
        m = re.match(r"^(\S+) connected", line)
        if m:
            names.append(m.group(1))
    return names


def _xf_set(prop, val, typ="string"):
    subprocess.run(["xfconf-query", "-c", "xfce4-desktop", "-p", prop, "-n", "-t", typ, "-s", str(val)],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)


def set_wallpaper_all(path, workspaces=4):
    """Ставит обои на ВСЕ мониторы и рабочие столы + на уже существующие свойства xfconf."""
    if not path or not os.path.exists(path):
        return False
    targets = set()
    for name in monitor_names() or ["0"]:
        for ws in range(workspaces):
            targets.add(f"/backdrop/screen0/monitor{name}/workspace{ws}")
    # старые/нестандартные записи (monitor0, monitoreDP-1 ...) тоже обновляем
    for p in _run(["xfconf-query", "-c", "xfce4-desktop", "-l"]).splitlines():
        if p.endswith("/last-image"):
            targets.add(p[: -len("/last-image")])
    for base in sorted(targets):
        _xf_set(base + "/last-image", path)
        _xf_set(base + "/image-style", 5, "int")   # 5 = zoomed
    return True


def current_wallpaper():
    """Текущие обои: xfconf (любой монитор) -> wallpaper*.json -> дефолт из образа."""
    for p in _run(["xfconf-query", "-c", "xfce4-desktop", "-l"]).splitlines():
        if p.endswith("/last-image"):
            v = _run(["xfconf-query", "-c", "xfce4-desktop", "-p", p]).strip()
            if v and os.path.exists(v):
                return v
    cfg = os.path.expanduser("~/.config/spore")
    for fn, keys in (("wallpaper.json", ("current",)), ("wallpaper_schedule.json", ("static_path", "day_path"))):
        try:
            d = json.load(open(os.path.join(cfg, fn), encoding="utf-8"))
            for k in keys:
                if d.get(k) and os.path.exists(d[k]):
                    return d[k]
        except Exception:
            pass
    return FALLBACK if os.path.exists(FALLBACK) else ""
