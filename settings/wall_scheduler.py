#!/usr/bin/env python3
import time, datetime, os, sys
sys.path.insert(0, "/opt/spore/settings")
from settings_core import get_wall_cfg, set_wallpaper_now, get_app_cfg, resolve_effective_ui_theme, apply_ui_variant

def pick_slot(now_str, d_t, n_t):
    if d_t <= n_t:
        return "day" if d_t <= now_str < n_t else "night"
    return "day" if (now_str >= d_t or now_str < n_t) else "night"

last_wall_applied = None
last_ui_applied = None

while True:
    now = datetime.datetime.now().strftime("%H:%M")
    wcfg = get_wall_cfg()
    if wcfg.get("enabled"):
        slot = pick_slot(now, wcfg.get("day_time", "08:00"), wcfg.get("night_time", "20:00"))
        target = wcfg.get(f"{slot}_path", "")
        if target and os.path.exists(target) and last_wall_applied != (slot, target):
            set_wallpaper_now(target)
            last_wall_applied = (slot, target)

    acfg = get_app_cfg()
    if acfg.get("ui_theme") == "auto":
        eff_ui = resolve_effective_ui_theme(acfg)
        if last_ui_applied != eff_ui:
            apply_ui_variant(eff_ui)
            last_ui_applied = eff_ui
    else:
        last_ui_applied = None

    time.sleep(15)
