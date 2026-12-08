import os, json, subprocess, time
from pathlib import Path
import gi
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk
from settings_core import xfconf_set

CFG_PATH = Path.home() / ".config" / "spore" / "shortcuts.json"

DEFAULTS = [
    {"id": "shot_area", "cat": "shots", "icon": "camera-photo-symbolic", "name": "Снимок выбранной области", "desc": "Выделить область экрана в ScreenOS", "accel": "Print", "channel": "commands", "action": "/opt/spore/screenos/screenos.py --area", "enabled": True},
    {"id": "shot_win", "cat": "shots", "icon": "window-new-symbolic", "name": "Снимок активного окна", "desc": "Сделать скриншот текущего окна", "accel": "<Alt>Print", "channel": "commands", "action": "/opt/spore/screenos/screenos.py --window", "enabled": True},
    {"id": "shot_gui", "cat": "shots", "icon": "view-grid-symbolic", "name": "Меню снимков ScreenOS", "desc": "Открыть панель захвата экрана", "accel": "<Shift>Print", "channel": "commands", "action": "/opt/spore/screenos/screenos.py --gui", "enabled": True},
    {"id": "sys_start", "cat": "system", "icon": "start-here-symbolic", "name": "Меню приложений «Пуск»", "desc": "Открыть лаунчер и поиск SPORE", "accel": "<Alt>F1", "channel": "commands", "action": "python3 /opt/spore/viget/bar_start.py", "enabled": True},
    {"id": "sys_set", "cat": "system", "icon": "preferences-system-symbolic", "name": "Настройки системы", "desc": "Открыть центр настроек SPORE OS", "accel": "<Super>i", "channel": "commands", "action": "python3 /opt/spore/settings/spore-settings.py", "enabled": True},
    {"id": "sys_lock", "cat": "system", "icon": "system-lock-screen-symbolic", "name": "Заблокировать экран", "desc": "Запустить экран блокировки Spore Lock", "accel": "<Super>l", "channel": "commands", "action": "python3 /opt/spore/lock/spore-lock.py", "enabled": True},
    {"id": "wm_close", "cat": "windows", "icon": "window-close-symbolic", "name": "Закрыть окно", "desc": "Завершить активное окно", "accel": "<Alt>F4", "channel": "xfwm4", "action": "close_window_key", "enabled": True},
    {"id": "wm_max", "cat": "windows", "icon": "view-fullscreen-symbolic", "name": "Развернуть на весь экран", "desc": "Растянуть окно по размеру экрана", "accel": "<Super>Up", "channel": "xfwm4", "action": "maximize_window_key", "enabled": True},
    {"id": "wm_min", "cat": "windows", "icon": "window-minimize-symbolic", "name": "Свернуть окно", "desc": "Скрыть окно на верхнюю панель", "accel": "<Super>Down", "channel": "xfwm4", "action": "hide_window_key", "enabled": True},
    {"id": "wm_left", "cat": "windows", "icon": "go-previous-symbolic", "name": "Прикрепить окно влево", "desc": "Тайлинг на левую половину экрана", "accel": "<Super>Left", "channel": "xfwm4", "action": "tile_left_key", "enabled": True},
    {"id": "wm_right", "cat": "windows", "icon": "go-next-symbolic", "name": "Прикрепить окно вправо", "desc": "Тайлинг на правую половину экрана", "accel": "<Super>Right", "channel": "xfwm4", "action": "tile_right_key", "enabled": True},
    {"id": "app_term", "cat": "apps", "icon": "utilities-terminal-symbolic", "name": "Терминал", "desc": "Открыть командную строку", "accel": "<Primary><Alt>t", "channel": "commands", "action": "xfce4-terminal", "enabled": True},
    {"id": "app_files", "cat": "apps", "icon": "system-file-manager-symbolic", "name": "Файловый менеджер", "desc": "Открыть проводник Thunar", "accel": "<Super>e", "channel": "commands", "action": "thunar", "enabled": True},
    {"id": "fn_vol_up", "cat": "audio", "icon": "audio-volume-high-symbolic", "name": "Увеличить громкость", "desc": "Прибавить звук на 5%", "accel": "XF86AudioRaiseVolume", "channel": "commands", "action": "wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+", "enabled": True},
    {"id": "fn_vol_dn", "cat": "audio", "icon": "audio-volume-low-symbolic", "name": "Уменьшить громкость", "desc": "Убавить звук на 5%", "accel": "XF86AudioLowerVolume", "channel": "commands", "action": "wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-", "enabled": True},
    {"id": "fn_mute", "cat": "audio", "icon": "audio-volume-muted-symbolic", "name": "Выключить или включить звук", "desc": "Переключить беззвучный режим", "accel": "XF86AudioMute", "channel": "commands", "action": "wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle", "enabled": True},
    {"id": "fn_br_up", "cat": "display", "icon": "display-brightness-symbolic", "name": "Увеличить яркость экрана", "desc": "Повысить подсветку на 10%", "accel": "XF86MonBrightnessUp", "channel": "commands", "action": "brightnessctl set +10%", "enabled": True},
    {"id": "fn_br_dn", "cat": "display", "icon": "display-brightness-symbolic", "name": "Уменьшить яркость экрана", "desc": "Понизить подсветку на 10%", "accel": "XF86MonBrightnessDown", "channel": "commands", "action": "brightnessctl set 10%-", "enabled": True},
    {"id": "fn_play", "cat": "audio", "icon": "media-playback-start-symbolic", "name": "Пауза / Воспроизведение", "desc": "Управление медиа-плеером", "accel": "XF86AudioPlay", "channel": "commands", "action": "playerctl play-pause", "enabled": True},
]

def xfconf_get(ch, prop, default=""):
    try:
        r = subprocess.run(["xfconf-query", "-c", ch, "-p", prop], capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else default
    except Exception:
        return default

def load_shortcuts():
    def_map = {x["id"]: dict(x) for x in DEFAULTS}
    try:
        if CFG_PATH.exists():
            data = json.loads(CFG_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list) and data:
                res = []
                for it in data:
                    d = def_map.get(it.get("id"))
                    if d:
                        merged = dict(d)
                        merged["name"] = it.get("name", d["name"]); merged["desc"] = it.get("desc", d["desc"]); merged["action"] = it.get("action", d["action"]); merged["unsupported"] = bool(it.get("unsupported", False)); merged["accel"] = it.get("accel", d["accel"])
                        merged["enabled"] = bool(it.get("enabled", True))
                        res.append(merged)
                    else:
                        it.setdefault("icon", "application-x-executable-symbolic")
                        it.setdefault("desc", it.get("action", ""))
                        res.append(it)
                return res
    except Exception:
        pass
    items = [dict(x) for x in DEFAULTS]
    save_shortcuts(items)
    return sorted(items, key=lambda x: (0 if ("a" <= x["name"].lstrip()[:1].lower() <= "z") else 1, x["name"].lower()))

def save_shortcuts(items):
    CFG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CFG_PATH.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
    sync_xfconf_shortcuts(items)

def sync_xfconf_shortcuts(items):
    subprocess.run(["xfconf-query", "-c", "xfce4-keyboard-shortcuts", "-p", "/providers", "-n", "-a", "-t", "string", "-s", "xfwm4", "-t", "string", "-s", "commands"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for ch in ("/commands/custom", "/xfwm4/custom"):
        subprocess.run(["xfconf-query", "-c", "xfce4-keyboard-shortcuts", "-p", ch, "-r", "-R"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    xfconf_set("xfce4-keyboard-shortcuts", "/commands/custom/override", "true", typ="bool")
    xfconf_set("xfce4-keyboard-shortcuts", "/xfwm4/custom/override", "true", typ="bool")
    for it in items:
        if it.get("enabled") and it.get("accel"):
            prefix = "/xfwm4/custom/" if it.get("channel") == "xfwm4" else "/commands/custom/"
            xfconf_set("xfce4-keyboard-shortcuts", prefix + it["accel"], it["action"])
    subprocess.run(["pkill", "-HUP", "-x", "xfsettingsd"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.Popen(["xfsettingsd", "--replace"], env=os.environ.copy(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)

def get_repeat_cfg():
    try:
        return int(xfconf_get("keyboards", "/Default/KeyRepeat/Delay", "350")), int(xfconf_get("keyboards", "/Default/KeyRepeat/Rate", "30"))
    except Exception:
        return 350, 30

def set_repeat_cfg(delay, rate):
    xfconf_set("keyboards", "/Default/KeyRepeat", "true", typ="bool")
    xfconf_set("keyboards", "/Default/KeyRepeat/Delay", str(int(delay)), typ="int")
    xfconf_set("keyboards", "/Default/KeyRepeat/Rate", str(int(rate)), typ="int")

def get_layout_cfg():
    raw = xfconf_get("keyboard-layout", "/Default/XkbLayout", "us,ru")
    lays = [x.strip() for x in raw.split(",") if x.strip()] or ["us", "ru"]
    opt = xfconf_get("keyboard-layout", "/Default/XkbOptions/Group", "grp:alt_shift_toggle")
    return lays, opt

def set_layout_cfg(lays, opt):
    lays = [x for x in lays if x] or ["us"]
    val = ",".join(lays)
    xfconf_set("keyboard-layout", "/Default/XkbDisable", "false", typ="bool")
    xfconf_set("keyboard-layout", "/Default/XkbLayout", val)
    xfconf_set("keyboard-layout", "/Default/XkbOptions/Group", opt)
    cmd = ["setxkbmap", "-layout", val, "-option", ""]
    if opt:
        cmd += ["-option", opt]
    subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)

FN_KEYS = {
    "XF86AudioMute": "svg:cap-vol-mute",
    "XF86AudioLowerVolume": "svg:cap-vol-dn",
    "XF86AudioRaiseVolume": "svg:cap-vol-up",
    "XF86MonBrightnessDown": "svg:cap-br-dn",
    "XF86MonBrightnessUp": "svg:cap-br-up",
    "XF86AudioPlay": "svg:cap-play",
}
KEY_LABELS = {"space": "Пробел", "Return": "Enter", "BackSpace": "Backspace", "Tab": "Tab", "Escape": "Esc", "Delete": "Del", "Up": "↑", "Down": "↓", "Left": "←", "Right": "→"}

def accel_to_caps(accel):
    if not accel:
        return []
    s, caps = accel, []
    for tag, lbl in [("<Super>", "Super"), ("<Primary>", "Ctrl"), ("<Control>", "Ctrl"), ("<Alt>", "Alt"), ("<Shift>", "Shift")]:
        if tag in s:
            caps.append(lbl)
            s = s.replace(tag, "")
    if s in FN_KEYS:
        caps.extend(["Fn", FN_KEYS[s]])
    elif s:
        caps.append(KEY_LABELS.get(s, s.upper() if len(s) == 1 else s))
    return caps

RU_TO_EN = str.maketrans("йцукенгшщзхъфывапролджэячсмитьбюЙЦУКЕНГШЩЗХЪФЫВАПРОЛДЖЭЯЧСМИТЬБЮ", "qwertyuiop[]asdfghjkl;'zxcvbnm,.QWERTYUIOP{}ASDFGHJKL:\"ZXCVBNM<>")

def normalize_keyval(ev):
    ok, kv, _, _, _ = Gdk.Keymap.get_for_display(Gdk.Display.get_default()).translate_keyboard_state(ev.hardware_keycode, 0, 0)
    if ok and kv:
        return kv
    u = Gdk.keyval_to_unicode(ev.keyval)
    ch = chr(u) if u else ""
    return Gdk.unicode_to_keyval(ord(ch.translate(RU_TO_EN))) if ch and ch in RU_TO_EN else ev.keyval

def list_installed_apps():
    apps, seen = [], set()
    for d in [Path("/usr/share/applications"), Path.home() / ".local/share/applications"]:
        if not d.exists():
            continue
        for f in sorted(d.glob("*.desktop")):
            name = exe = ""
            nodisp = False
            try:
                for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
                    if line.startswith("NoDisplay=true") or line.startswith("Hidden=true"):
                        nodisp = True
                    elif line.startswith("Name[ru]=") and not name:
                        name = line.split("=", 1)[1].strip()
                    elif line.startswith("Name=") and not name:
                        name = line.split("=", 1)[1].strip()
                    elif line.startswith("Exec=") and not exe:
                        exe = " ".join(p for p in line.split("=", 1)[1].split() if not p.startswith("%"))
            except Exception:
                continue
            if not nodisp and name and exe and name not in seen:
                seen.add(name)
                apps.append((name, exe))
    return sorted(apps, key=lambda x: x[0].lower())

if __name__ == "__main__":
    import sys
    if "--apply" in sys.argv:
        sync_xfconf_shortcuts(load_shortcuts())

DEF_APPS_PATH = Path.home() / ".config" / "spore" / "default_apps.json"

APP_CANDIDATES = {
    "screenshot": [
        ("screenos", "ScreenOS (SPORE OS)", "/opt/spore/screenos/screenos.py", {
            "shot_area": "/opt/spore/screenos/screenos.py --area",
            "shot_win": "/opt/spore/screenos/screenos.py --window",
            "shot_gui": "/opt/spore/screenos/screenos.py --gui",
        }),
        ("flameshot", "Flameshot", "flameshot", {
            "shot_area": "flameshot gui",
            "shot_win": "flameshot screen",
            "shot_gui": "flameshot launcher",
        }),
        ("xfce4-screenshooter", "XFCE Screenshooter", "xfce4-screenshooter", {
            "shot_area": "xfce4-screenshooter -r",
            "shot_win": "xfce4-screenshooter -w",
            "shot_gui": "xfce4-screenshooter",
        }),
    ],
    "browser": [
        ("firefox", "Firefox", "firefox", {}),
        ("chromium", "Chromium", "chromium", {}),
        ("google-chrome-stable", "Google Chrome", "google-chrome-stable", {}),
        ("brave", "Brave", "brave", {}),
    ],
    "files": [
        ("thunar", "Thunar (SPORE)", "thunar", {}),
        ("nemo", "Nemo", "nemo", {}),
        ("pcmanfm", "PCManFM", "pcmanfm", {}),
    ],
    "terminal": [
        ("xfce4-terminal", "XFCE Terminal", "xfce4-terminal", {}),
        ("alacritty", "Alacritty", "alacritty", {}),
        ("kitty", "Kitty", "kitty", {}),
    ],
}

import shutil

def get_installed_role_apps(role):
    res = []
    for aid, title, bin_path, cmds in APP_CANDIDATES.get(role, []):
        if os.path.exists(bin_path) or shutil.which(bin_path):
            res.append((aid, title, bin_path, cmds))
    return res

def load_default_apps():
    cfg = {"screenshot": "screenos", "browser": "firefox", "files": "thunar", "terminal": "xfce4-terminal"}
    try:
        if DEF_APPS_PATH.exists():
            cfg.update(json.loads(DEF_APPS_PATH.read_text(encoding="utf-8")))
    except Exception:
        pass
    for role in list(cfg.keys()):
        avail = [x[0] for x in get_installed_role_apps(role)]
        if avail and cfg[role] not in avail:
            cfg[role] = avail[0]
    return cfg

def apply_default_apps(cfg):
    DEF_APPS_PATH.parent.mkdir(parents=True, exist_ok=True)
    DEF_APPS_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    items = load_shortcuts()
    for role, aid in cfg.items():
        found = next((x for x in get_installed_role_apps(role) if x[0] == aid), None)
        if not found:
            continue
        _, _, bin_path, cmds = found
        if role == "screenshot" and cmds:
            for it in items:
                if it["id"] in cmds:
                    it["action"] = cmds[it["id"]]
        elif role == "files":
            for it in items:
                if it["id"] == "app_files":
                    it["action"] = bin_path
        elif role == "terminal":
            for it in items:
                if it["id"] == "app_term":
                    it["action"] = bin_path
        elif role == "browser":
            subprocess.Popen(["xdg-settings", "set", "default-web-browser", f"{aid}.desktop"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)
    save_shortcuts(items)

SHOT_META = {
    "screenos": {
        "shot_area": ("Снимок выбранной области", "Выделить область экрана в ScreenOS", "/opt/spore/screenos/screenos.py --area"),
        "shot_win": ("Снимок активного окна", "Сделать скриншот текущего окна в ScreenOS", "/opt/spore/screenos/screenos.py --window"),
        "shot_gui": ("Меню и параметры снимков", "Открыть панель захвата ScreenOS", "/opt/spore/screenos/screenos.py --gui"),
    },
    "flameshot": {
        "shot_area": ("Снимок выбранной области", "Выделить область экрана в Flameshot", "flameshot gui"),
        "shot_win": ("Снимок всего экрана", "Сделать мгновенный снимок экрана в Flameshot", "flameshot screen"),
        "shot_gui": ("Меню и параметры снимков", "Открыть окно запуска Flameshot", "flameshot launcher"),
    },
    "xfce4-screenshooter": {
        "shot_area": ("Снимок выбранной области", "Выделить область в XFCE Screenshooter", "xfce4-screenshooter -r"),
        "shot_win": ("Снимок активного окна", "Снять активное окно в XFCE Screenshooter", "xfce4-screenshooter -w"),
        "shot_gui": ("Меню и параметры снимков", "Открыть диалог выбора режима съёмки", "xfce4-screenshooter"),
    },
}

from datetime import datetime

def apply_default_apps(cfg):
    DEF_APPS_PATH.parent.mkdir(parents=True, exist_ok=True)
    DEF_APPS_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    items = load_shortcuts()
    for role, aid in cfg.items():
        found = next((x for x in get_installed_role_apps(role) if x[0] == aid), None)
        if not found: continue
        _, _, bin_path, cmds = found
        if role == "screenshot":
            meta = SHOT_META.get(aid, {})
            for it in items:
                if it["id"] in meta:
                    it["name"], it["desc"], it["action"] = meta[it["id"]]
                    it["unsupported"] = not bool(it["action"])
                elif it["id"] in cmds:
                    it["action"] = cmds[it["id"]]
        elif role == "files":
            for it in items:
                if it["id"] == "app_files": it["action"] = bin_path
        elif role == "terminal":
            for it in items:
                if it["id"] == "app_term": it["action"] = bin_path
        elif role == "browser":
            subprocess.Popen(["xdg-settings", "set", "default-web-browser", f"{aid}.desktop"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)
    save_shortcuts(items)

def get_apps_inventory():
    rows = [
        {"name": "ScreenOS", "source": "Компонент SPORE OS", "path": "/opt/spore/screenos/screenos.py", "icon": "camera-photo-symbolic"},
        {"name": "Spore Lock", "source": "Компонент SPORE OS", "path": "/opt/spore/lock/spore-lock.py", "icon": "system-lock-screen-symbolic"},
        {"name": "SPORE Canopy (Панель)", "source": "Компонент SPORE OS", "path": "/opt/spore/viget/spore-bar.py", "icon": "preferences-desktop-display-symbolic"},
    ]
    for res in rows:
        p = Path(res["path"])
        res["updated"] = datetime.fromtimestamp(p.stat().st_mtime).strftime("%d.%m.%Y") if p.exists() else "—"
    for pkg, title, ico in [("flameshot", "Flameshot", "camera-photo-symbolic"), ("firefox", "Firefox", "web-browser-symbolic"), ("thunar", "Thunar", "system-file-manager-symbolic"), ("xfce4-terminal", "XFCE Terminal", "utilities-terminal-symbolic")]:
        r = subprocess.run(["xbps-query", "-p", "install-date", pkg], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            dt = r.stdout.strip().split()[0]
            rows.append({"name": title, "source": f"Пакет XBPS ({pkg})", "path": pkg, "icon": ico, "updated": dt})
    return rows

def get_xbps_pkg_details(pkg):
    try:
        q = subprocess.run(["xbps-query", "-S", pkg], capture_output=True, text=True, timeout=2)
        meta = {}
        for ln in q.stdout.splitlines():
            if ":" in ln:
                k, v = ln.split(":", 1)
                meta[k.strip()] = v.strip()
        inst = meta.get("install-date", "").split()[0] or "—"
        upd = meta.get("build-date", "").split()[0] or inst
        return {"ver": meta.get("pkgver", "—").rsplit("-", 1)[-1], "installed": inst, "updated": upd, "desc": meta.get("short_desc", ""), "size": meta.get("installed_size", "")}
    except Exception:
        return {}

def _build_xbps_map():
    mp = {}
    try:
        r = subprocess.run(["xbps-query", "-l"], capture_output=True, text=True, timeout=2)
        for ln in r.stdout.splitlines():
            parts = ln.split()
            if len(parts) >= 2:
                pkgver = parts[1]
                pkg = pkgver.rsplit("-", 1)[0]
                mp[pkg.lower()] = (pkg, pkgver.rsplit("-", 1)[-1])
    except Exception:
        pass
    return mp

def _load_spore_store_ids():
    st_file = Path.home() / ".local" / "share" / "spore-store" / "installed.json"
    try:
        if st_file.exists():
            data = json.loads(st_file.read_text(encoding="utf-8"))
            if isinstance(data, dict): return set(data.keys())
            if isinstance(data, list): return set(str(x) for x in data)
    except Exception:
        pass
    return set()

def get_full_apps_catalog():
    items = []
    store_ids = _load_spore_store_ids()
    spore_mods = [
        ("ScreenOS", "Скриншоты и запись области экрана", "/opt/spore/screenos/screenos.py", "camera-photo-symbolic"),
        ("Spore Lock", "Экран блокировки SPORE OS", "/opt/spore/lock/spore-lock.py", "system-lock-screen-symbolic"),
        ("SPORE Canopy", "Верхняя панель, таскбар и центр уведомлений", "/opt/spore/viget/spore-bar.py", "preferences-desktop-display-symbolic"),
        ("Центр настроек SPORE", "Управление системой и оформлением", "/opt/spore/settings/spore-settings.py", "preferences-system-symbolic"),
        ("Календарь SPORE", "Нативный планировщик и виджеты", "/opt/spore/calendar/spore-calendar.py", "x-office-calendar-symbolic"),
    ]
    for name, desc, path, ico in spore_mods:
        p = Path(path)
        if not p.exists(): continue
        st = p.stat()
        dt_upd = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d")
        dt_ins = datetime.fromtimestamp(st.st_ctime).strftime("%Y-%m-%d")
        items.append({"id": f"spore_{p.stem}", "name": name, "desc": desc, "icon": ico, "kind": "spore", "source": "Компонент SPORE OS", "pkg": "", "ver": "0.0.2-alpha", "installed": dt_ins, "updated": dt_upd, "path": path, "removable": False})

    xbps_map = _build_xbps_map()
    seen = set()
    for d in [Path("/usr/share/applications"), Path.home() / ".local/share/applications"]:
        if not d.exists(): continue
        for f in sorted(d.glob("*.desktop")):
            name = desc = exe = raw_exec = ico = ""
            nodisp = False
            try:
                for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
                    if line.startswith(("NoDisplay=true", "Hidden=true")): nodisp = True
                    elif line.startswith("Name[ru]="): name = line.split("=", 1)[1].strip()
                    elif line.startswith("Name=") and not name: name = line.split("=", 1)[1].strip()
                    elif line.startswith("Comment[ru]="): desc = line.split("=", 1)[1].strip()
                    elif line.startswith("Comment=") and not desc: desc = line.split("=", 1)[1].strip()
                    elif line.startswith("Icon=") and not ico: ico = line.split("=", 1)[1].strip()
                    elif line.startswith("Exec=") and not raw_exec:
                        raw_exec = line.split("=", 1)[1].strip()
                        exe = Path(raw_exec.split()[0]).name
            except Exception:
                continue
            if nodisp or not name or name in seen: continue
            seen.add(name)

            m_st = re.search(r"steam://rungameid/(\d+)", raw_exec.lower()) or re.search(r"steam_icon_(\d+)", ico.lower())
            steam_id = m_st.group(1) if m_st else ""
            is_steam = bool(steam_id) or ("steam://rungameid/" in raw_exec.lower()) or ico.startswith("steam_icon_")
            is_store = (f.stem in store_ids) or (name.lower() in store_ids)
            hit = None if is_steam else (xbps_map.get(f.stem.lower()) or xbps_map.get(exe.lower()))
            st_meta = get_steam_app_info(steam_id) if steam_id else {}

            if is_store:
                src, pkg, ver, rem = "SPORE Store", "", "—", False
            elif is_steam:
                src, pkg, ver, rem = "Steam", "", st_meta.get("ver", "—"), bool(steam_id)
            elif hit:
                src, pkg, ver, rem = f"Пакет XBPS ({hit[0]})", hit[0], hit[1], True
            else:
                src, pkg, ver, rem = "Загружено вручную (Интернет)", "", "—", False

            st = f.stat()
            dt = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d")
            items.append({
                "id": f.stem, "name": name, "desc": desc or ("Игра из библиотеки Steam" if is_steam else "Приложение"),
                "icon": ico or "application-x-executable-symbolic", "kind": "xbps",
                "source": src, "pkg": pkg, "ver": ver,
                "installed": dt, "updated": st_meta.get("updated", dt), "last_played": st_meta.get("last_played", "—"), "size": st_meta.get("size", "—"), "steam_id": steam_id, "path": st_meta.get("install_dir", str(f)), "removable": rem
            })
    def _sort_key(x):
        ch = x["name"].lstrip()[:1].lower()
        grp = 0 if ("a" <= ch <= "z") else (1 if ("а" <= ch <= "я" or ch == "ё") else 2)
        return (grp, x["name"].lower())
    return sorted(items, key=_sort_key)

import difflib
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, GdkPixbuf

EN_TO_RU = str.maketrans("qwertyuiop[]asdfghjkl;'zxcvbnm,.QWERTYUIOP{}ASDFGHJKL:\"ZXCVBNM<>", "йцукенгшщзхъфывапролджэячсмитьбюЙЦУКЕНГШЩЗХЪФЫВАПРОЛДЖЭЯЧСМИТЬБЮ")

def load_fixed_icon(icon_name, size=18):
    pb = None
    try:
        if icon_name and os.path.isabs(icon_name) and os.path.exists(icon_name):
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(icon_name, size, size, True)
        elif icon_name:
            pb = Gtk.IconTheme.get_default().load_icon(icon_name, size, Gtk.IconLookupFlags.FORCE_SIZE)
    except Exception:
        pb = None
    if pb is None:
        try:
            pb = Gtk.IconTheme.get_default().load_icon("application-x-executable", size, Gtk.IconLookupFlags.FORCE_SIZE)
        except Exception:
            return Gtk.Image.new_from_icon_name("application-x-executable-symbolic", Gtk.IconSize.MENU)
    if pb.get_width() != size or pb.get_height() != size:
        pb = pb.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)
    return Gtk.Image.new_from_pixbuf(pb)

def _cons_skel(t):
    return "".join(c for c in t.lower().replace("ph", "f").replace("oo", "u").replace("ee", "i") if c not in "aeiouyаеёиоуыэюя-_ ")

def smart_match_app(query, name, pkg="", desc=""):
    q = query.strip().lower()
    if not q: return True
    variants = {q, q.translate(RU_TO_EN).lower(), q.translate(EN_TO_RU).lower()}
    fields = [name.lower(), pkg.lower(), desc.lower()]
    for v in variants:
        if not v: continue
        if any(v in f for f in fields): return True
        words = name.lower().split()
        if len(v) >= 3 and "".join(w[0] for w in words if w).startswith(v): return True
        vs = _cons_skel(v)
        for w in words + [pkg.lower()]:
            if len(v) >= 3 and len(w) >= 3:
                if difflib.SequenceMatcher(None, v, w[:len(v) + 1]).ratio() >= 0.66:
                    return True
                ws = _cons_skel(w)
                if len(vs) >= 2 and len(ws) >= 2 and (ws.startswith(vs) or difflib.SequenceMatcher(None, vs, ws[:len(vs) + 1]).ratio() >= 0.75):
                    return True
    return False

import re

def get_steam_app_info(appid):
    roots = [
        Path.home() / ".local" / "share" / "Steam" / "steamapps",
        Path.home() / ".steam" / "steam" / "steamapps",
        Path.home() / ".steam" / "root" / "steamapps",
    ]
    for r in roots:
        mf = r / f"appmanifest_{appid}.acf"
        if not mf.exists():
            continue
        try:
            txt = mf.read_text(encoding="utf-8", errors="ignore")
            kv = dict(re.findall(r'"([^"]+)"\s+"([^"]*)"', txt))
            bid = kv.get("buildid", "—")
            sz_b = int(kv.get("SizeOnDisk", "0") or 0)
            sz_s = f"{sz_b / (1024**3):.1f} ГБ" if sz_b >= 1024**3 else (f"{sz_b / (1024**2):.0f} МБ" if sz_b > 0 else "—")
            lu = int(kv.get("LastUpdated", "0") or 0)
            lp = int(kv.get("LastPlayed", "0") or 0)
            dt_upd = datetime.fromtimestamp(lu).strftime("%Y-%m-%d") if lu > 0 else "—"
            dt_play = datetime.fromtimestamp(lp).strftime("%Y-%m-%d") if lp > 0 else "Не запускалось"
            inst_dir = str(r / "common" / kv["installdir"]) if kv.get("installdir") and (r / "common" / kv["installdir"]).exists() else str(r)
            return {"ver": f"Build {bid}" if bid != "—" else "—", "updated": dt_upd, "last_played": dt_play, "size": sz_s, "install_dir": inst_dir}
        except Exception:
            pass
    return {}
