#!/usr/bin/env python3
import time, datetime, os, sys, subprocess
sys.path.insert(0, "/opt/spore/settings")
from settings_core import get_wall_cfg, set_wallpaper_now, get_app_cfg, resolve_effective_ui_theme, apply_ui_variant

def _log(msg):
    try:
        open("/tmp/spore_sched.log", "a", encoding="utf-8").write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")
    except Exception:
        pass

def _sync_session_env():
    os.environ.setdefault("DISPLAY", ":0")
    try:
        for proc in ("xfce4-session", "xfdesktop", "xfsettingsd"):
            out = subprocess.check_output(["pgrep", "-x", proc], stderr=subprocess.DEVNULL).decode().split()
            if out:
                raw = open(f"/proc/{out[0]}/environ", "rb").read().split(b"\0")
                for item in raw:
                    if item.startswith((b"DISPLAY=", b"DBUS_SESSION_BUS_ADDRESS=", b"XAUTHORITY=", b"XDG_RUNTIME_DIR=")):
                        k, v = item.decode("utf-8", "ignore").split("=", 1)
                        os.environ[k] = v
                return
    except Exception:
        pass

def pick_slot(now_str, d_t, n_t):
    if d_t <= n_t:
        return "day" if d_t <= now_str < n_t else "night"
    return "day" if (now_str >= d_t or now_str < n_t) else "night"

last_wall_applied = None
last_ui_applied = None
_log("SCHEDULER STARTED")


def _guard_desktop_icons():
    try:
        icf = os.path.expanduser("~/.config/xfce4/desktop/icons.screen0.yaml")
        good = icf + ".good"
        if os.path.exists(icf) and os.path.getsize(icf) > 500:
            if not os.path.exists(good) or os.path.getmtime(icf) > os.path.getmtime(good):
                import shutil
                shutil.copy2(icf, good)
        elif os.path.exists(good) and os.path.getsize(good) > 500:
            import shutil
            shutil.copy2(good, icf)
    except Exception:
        pass

from desktop_icons_sync import sync_and_clean_yaml

def _snapshot_user_icons():
    try:
        icf = os.path.expanduser("~/.config/xfce4/desktop/icons.screen0.yaml")
        usr = os.path.expanduser("~/.config/xfce4/desktop/icons.user.yaml")
        if os.path.exists(icf) and os.path.getsize(icf) > 400:
            # Снимаем снимок только если xfdesktop работает больше 5 секунд (не сразу после рестарта)
            out = subprocess.check_output(["pgrep", "-x", "xfdesktop"], stderr=subprocess.DEVNULL).decode().split()
            if out:
                import time as _t, shutil as _sh
                if _t.time() - os.path.getmtime(f"/proc/{out[0]}") > 5.0:
                    if not os.path.exists(usr) or os.path.getmtime(icf) > os.path.getmtime(usr):
                        _sh.copy2(icf, usr)
    except Exception:
        pass

while True:
    _snapshot_user_icons()
    sync_and_clean_yaml()
    _sync_session_env()
    now = datetime.datetime.now().strftime("%H:%M")
    wcfg = get_wall_cfg()
    if wcfg.get("enabled"):
        slot = pick_slot(now, wcfg.get("day_time", "08:00"), wcfg.get("night_time", "20:00"))
        target = wcfg.get(f"{slot}_path", "")
        if target and os.path.exists(target) and last_wall_applied != (slot, target):
            t0 = time.monotonic()
            set_wallpaper_now(target, silent=True)
            last_wall_applied = (slot, target)
            _log(f"WALL SWITCH ({slot}) -> {os.path.basename(target)} in {time.monotonic()-t0:.2f}s")

    acfg = get_app_cfg()
    if acfg.get("ui_theme") == "auto":
        eff_ui = resolve_effective_ui_theme(acfg)
        if last_ui_applied != eff_ui:
            t0 = time.monotonic()
            apply_ui_variant(eff_ui, reload_apps=False)
            last_ui_applied = eff_ui
            _log(f"UI THEME SWITCH -> {eff_ui} in {time.monotonic()-t0:.2f}s")
    else:
        last_ui_applied = None

    time.sleep(5)
