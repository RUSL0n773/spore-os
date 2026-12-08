import time
import re
import threading
#!/usr/bin/env python3
import os, sys, json, subprocess, fcntl, time, importlib.machinery, importlib.util

CFG_DIR = os.path.expanduser("~/.config/spore")
BAR_CFG_SHIPPED = "/opt/spore/viget/bar-config.json"   # дефолты (в образе /opt/spore - только чтение)
BAR_CFG = os.path.join(CFG_DIR, "bar-config.json")              # пользовательский файл: пишем сюда
APP_CFG = os.path.join(CFG_DIR, "appearance.json")
WALL_CFG = os.path.join(CFG_DIR, "wallpaper_schedule.json")
SPORE_THEME_DIR = "/opt/spore/spore-theme"
SPORE_THEME_BIN = os.path.join(SPORE_THEME_DIR, "spore-theme")

DEFAULT_APP = {
    "profile_mode": "standard",
    "preset": "void-green",
    "cursor_theme": "spore",
    "icon_theme": "spore",
    "folder_color": "#478061"
}

DEFAULT_WALL = {
    "enabled": False,
    "day_time": "08:00",
    "day_path": "",
    "night_time": "20:00",
    "night_path": ""
}

def load_json(path, default):
    if os.path.exists(path):
        try:
            d = json.load(open(path, encoding="utf-8"))
            res = dict(default); res.update(d)
            return res
        except Exception:
            pass
    return dict(default)

def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(data, open(path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

def get_bar_cfg():
    return load_json(BAR_CFG, load_json(BAR_CFG_SHIPPED, {
        "color_mode": "auto", "custom_color": "#7aa2f7",
        "bar_opacity": 0.65, "bar_tint": "auto",
        "right_order": ["bt", "vol", "wifi", "bat", "ram"],
        "show_text": {"vol": True, "bt": True, "wifi": False, "ram": False, "bat": False}
    }))

def save_bar_cfg(cfg):
    save_json(BAR_CFG, cfg)
    _notify_bar()

def get_app_cfg(): return load_json(APP_CFG, DEFAULT_APP)
def save_app_cfg(cfg): save_json(APP_CFG, cfg)
def get_wall_cfg(): return load_json(WALL_CFG, DEFAULT_WALL)
def save_wall_cfg(cfg): save_json(WALL_CFG, cfg)

def xfconf_set(channel, prop, val, typ="string"):
    subprocess.run(["xfconf-query", "-c", channel, "-p", prop, "-n", "-t", typ, "-s", str(val)],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def _load_theme_engine():
    if SPORE_THEME_DIR not in sys.path:
        sys.path.insert(0, SPORE_THEME_DIR)
    loader = importlib.machinery.SourceFileLoader("spore_theme_cli", SPORE_THEME_BIN)
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod

def apply_cursor_theme(theme_name):
    open('/tmp/spore_cursor.log', 'a').write(f'{time.strftime("%H:%M:%S")} apply_cursor_theme({theme_name})\n')
    local_dir = os.path.expanduser(f"~/.local/share/icons/{theme_name}")
    icons_dir = os.path.expanduser("~/.icons")
    os.makedirs(os.path.join(icons_dir, "default"), exist_ok=True)
    os.makedirs(os.path.expanduser("~/.local/share/icons"), exist_ok=True)

    active_name = theme_name
    if theme_name == "spore" and os.path.isdir(local_dir):
        # A/B ротация имени темы курсора, чтобы libXcursor во всех окнах сбросил кэш RAM
        cur_active = subprocess.run(
            ["xfconf-query", "-c", "xsettings", "-p", "/Gtk/CursorThemeName"],
            capture_output=True, text=True
        ).stdout.strip()
        active_name = "spore-cur-b" if cur_active == "spore-cur-a" else "spore-cur-a"
        for slot in ("spore-cur-a", "spore-cur-b"):
            for base in (os.path.expanduser("~/.local/share/icons"), icons_dir):
                sdir = os.path.join(base, slot)
                if os.path.islink(sdir) or os.path.isfile(sdir):
                    os.unlink(sdir)
                elif os.path.isdir(sdir):
                    import shutil
                    shutil.rmtree(sdir, ignore_errors=True)
                os.makedirs(sdir, exist_ok=True)
                with open(os.path.join(sdir, "index.theme"), "w", encoding="utf-8") as f:
                    f.write(f"[Icon Theme]\nName={slot}\nInherits=Adwaita\n")
                os.symlink(os.path.join(local_dir, "cursors"), os.path.join(sdir, "cursors"))

    icons_link = os.path.join(icons_dir, theme_name)
    if os.path.isdir(local_dir) and not os.path.lexists(icons_link):
        os.symlink(local_dir, icons_link)
    with open(os.path.join(icons_dir, "default/index.theme"), "w", encoding="utf-8") as f:
        f.write(f"[Icon Theme]\nInherits={active_name}\n")

    xres_path = os.path.expanduser("~/.Xresources")
    lines = []
    if os.path.exists(xres_path):
        with open(xres_path, "r", encoding="utf-8") as f:
            lines = [l for l in f.readlines() if not l.startswith(("Xcursor.theme:", "Xcursor.size:"))]
    lines.append(f"Xcursor.theme: {active_name}\nXcursor.size: 24\n")
    with open(xres_path, "w", encoding="utf-8") as f:
        f.writelines(lines)

    try:
        ini = os.path.expanduser("~/.config/gtk-3.0/settings.ini")
        if os.path.exists(ini):
            ilines = open(ini, encoding="utf-8").read().splitlines()
            if any(l.strip().startswith("gtk-cursor-theme-name") for l in ilines):
                ilines = [f"gtk-cursor-theme-name={active_name}" if l.strip().startswith("gtk-cursor-theme-name") else l for l in ilines]
            else:
                ilines.append(f"gtk-cursor-theme-name={active_name}")
            open(ini, "w", encoding="utf-8").write("\n".join(ilines) + "\n")
    except Exception:
        pass

    xfconf_set("xsettings", "/Gtk/CursorThemeName", active_name)
    xfconf_set("xsettings", "/Gtk/CursorThemeSize", 24, typ="int")
    subprocess.run(["pkill", "-HUP", "xfsettingsd"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    cmd = (
        f'xrdb -merge "{xres_path}" >/dev/null 2>&1 || true; '
        f'XCURSOR_THEME="{active_name}" XCURSOR_SIZE=24 xsetroot -cursor_name left_ptr >/dev/null 2>&1 || true;'
    )
    subprocess.Popen(cmd, shell=True)

def _dbg(msg):
    try:
        with open("/tmp/spore_debug.log", "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")
    except Exception:
        pass

def set_wallpaper_now(img_path):
    _dbg(f'set_wallpaper_now({img_path})')
    if not img_path or not os.path.exists(img_path): return
    try:
        # раньше обои ставились только в уже существующие last-image; на новом мониторе
        # (Virtual-1 в QEMU) свойства нет - и ничего не менялось. Теперь пишем для всех выходов xrandr.
        _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if _root not in sys.path:
            sys.path.insert(0, _root)
        from spore_wall import set_wallpaper_all
        set_wallpaper_all(img_path)
        subprocess.run(["xfdesktop", "--reload"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
    except Exception:
        pass
    def _sync_wall_theme():
        if get_app_cfg().get("profile_mode", "standard") == "standard":
            c = get_app_cfg()
            c["_no_desktop_restart"] = True
            apply_profile(c, notify_bar=True)
        else:
            _notify_bar()
    threading.Timer(0.3, _sync_wall_theme).start()

DESKTOP_ACCENT_MARK = os.path.expanduser("~/.cache/spore/desktop_accent")

def desktop_accent_stale(acc):
    """xfdesktop читает GTK3 CSS (цвет рамки выделения) только при старте.
    Помним, с каким акцентом он запущен; если акцент сменился - его надо перезапустить."""
    try:
        return open(DESKTOP_ACCENT_MARK).read().strip() != str(acc).lower()
    except OSError:
        return True

def mark_desktop_accent(acc):
    try:
        os.makedirs(os.path.dirname(DESKTOP_ACCENT_MARK), exist_ok=True)
        open(DESKTOP_ACCENT_MARK, "w").write(str(acc).lower())
    except OSError:
        pass

def _reload_gtk_selection(reload_desktop=True):
    env = os.environ.copy()
    env["XCURSOR_PATH"] = os.path.expanduser("~/.local/share/icons") + ":" + os.path.expanduser("~/.icons") + ":/usr/share/icons"
    env.pop("XCURSOR_THEME", None)
    env["XCURSOR_SIZE"] = "24"
    # Закрываем Thunar (он перечитает ~/.config/gtk-3.0/gtk.css при новом открытии) и обновляем xfdesktop
    subprocess.run(["thunar", "-q"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
    subprocess.run(["pkill", "-9", "-ix", "thunar"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
    for _ in range(25):
        if subprocess.run(["pgrep", "-ix", "thunar"], stdout=subprocess.DEVNULL).returncode != 0:
            break
        time.sleep(0.02)
    try:
        import sys as _sys
        if '/opt/spore/icons' not in _sys.path:
            _sys.path.insert(0, '/opt/spore/icons')
        from ensure_icons import fix_icons
        fix_icons()
    except Exception:
        pass
    if not reload_desktop:
        subprocess.run(["pkill", "-USR1", "-f", "[s]pore-alttab.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1)
        subprocess.run(["pkill", "-USR1", "-f", "[s]creenos.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["pkill", "-USR1", "-f", "[s]pore-settings.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.Popen(["thunar", "--daemon"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)
        return
    subprocess.run(["xfdesktop", "--quit"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
    for _ in range(40):
        if subprocess.run(["pgrep", "-x", "xfdesktop"], stdout=subprocess.DEVNULL).returncode != 0:
            break
        time.sleep(0.025)
    else:
        subprocess.run(["pkill", "-9", "-x", "xfdesktop"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.05)

    subprocess.Popen(
        ["xfdesktop"], env=env,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True, close_fds=True
    )
    subprocess.run(["pkill", "-USR1", "-f", "[s]pore-alttab.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1)
    subprocess.run(["pkill", "-USR1", "-f", "[s]creenos.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["pkill", "-USR1", "-f", "[s]pore-settings.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.Popen(
        ["thunar", "--daemon"], env=env,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True, close_fds=True
    )

def _pick_time_slot(now_str, d_t, n_t):
    if d_t <= n_t:
        return "day" if d_t <= now_str < n_t else "night"
    return "day" if (now_str >= d_t or now_str < n_t) else "night"

def resolve_effective_ui_theme(cfg=None):
    import datetime
    c = get_app_cfg() if cfg is None else cfg
    mode = c.get("ui_theme", "dark")
    if mode in ("light", "dark"):
        return mode
    if c.get("ui_sync_wall", True):
        wcfg = get_wall_cfg()
        d_t, n_t = wcfg.get("day_time", "08:00"), wcfg.get("night_time", "20:00")
    else:
        d_t, n_t = c.get("ui_day_time", "08:00"), c.get("ui_night_time", "20:00")
    now_str = datetime.datetime.now().strftime("%H:%M")
    return "light" if _pick_time_slot(now_str, d_t, n_t) == "day" else "dark"

def _sync_terminal_theme(is_light):
    trc = os.path.expanduser("~/.config/xfce4/terminal/terminalrc")
    if not os.path.exists(trc):
        return
    try:
        lines = open(trc, encoding="utf-8").readlines()
        out = []
        has_dark_key = False
        for l in lines:
            if l.startswith("MiscAlwaysUseDarkTheme="):
                out.append(f"MiscAlwaysUseDarkTheme={'FALSE' if is_light else 'TRUE'}\n")
                has_dark_key = True
            else:
                out.append(l)
        if not has_dark_key:
            out.append(f"MiscAlwaysUseDarkTheme={'FALSE' if is_light else 'TRUE'}\n")
        open(trc, "w", encoding="utf-8").writelines(out)
    except Exception:
        pass

def apply_ui_variant(variant, reload_apps=True):
    eff = resolve_effective_ui_theme({"ui_theme": variant}) if variant == "auto" else variant
    is_light = (eff == "light")
    gtk_dir = os.path.expanduser("~/.config/gtk-3.0")
    os.makedirs(gtk_dir, exist_ok=True)
    css_a = os.path.expanduser("~/.local/share/themes/spore-a/gtk-3.0/gtk.css")
    user_css = os.path.join(gtk_dir, "gtk.css")
    accent_lines = []
    if os.path.exists(css_a):
        accent_lines = [l for l in open(css_a, encoding="utf-8").readlines() if not l.strip().startswith("@import")]
    surface_css = '/* SPORE-LIGHT-SURFACE */\nwindow, .background, window:backdrop, .background:backdrop { background-color: #f4f5f7; color: #181a1e; }\nheaderbar, .titlebar, menubar, .menubar, toolbar, .primary-toolbar,\nheaderbar:backdrop, .titlebar:backdrop, menubar:backdrop, .menubar:backdrop, toolbar:backdrop { background-image: none; background-color: #e8eaef; color: #181a1e; border-color: #d1d5db; box-shadow: none; }\n.sidebar, .sidebar .view, placessidebar, placessidebar list, .thunar .sidebar .view, .sidebar:backdrop, placessidebar:backdrop { background-color: #eceef2; color: #1f2937; }\n.view, iconview, treeview.view, textview text, .view:backdrop, iconview:backdrop, treeview.view:backdrop { background-color: #ffffff; color: #181a1e; }\nentry, entry:backdrop { background-image: none; background-color: #ffffff; color: #181a1e; border-color: #cbd5e1; }\nmenu, .menu, popover, .popup { background-color: #ffffff; color: #181a1e; border: 1px solid #d1d5db; }\nmenuitem:hover, modelbutton:hover { background-color: #e5e8ef; color: #111317; }\n' if is_light else '/* SPORE-DARK-SURFACE */\nwindow, .background, window:backdrop, .background:backdrop { background-color: #181a1e; color: #eef2f0; }\nheaderbar, .titlebar, menubar, .menubar, toolbar, .primary-toolbar,\nheaderbar:backdrop, .titlebar:backdrop, menubar:backdrop, .menubar:backdrop, toolbar:backdrop { background-image: none; background-color: #181a1e; color: #eef2f0; border-color: #262930; box-shadow: none; }\n.sidebar, .sidebar .view, placessidebar, placessidebar list, .thunar .sidebar .view { background-color: #131518; color: #d6e0da; }\n.view, iconview, treeview.view, textview text { background-color: #181a1e; color: #eef2f0; }\nentry, entry:backdrop { background-image: none; background-color: #22252b; color: #eef2f0; border-color: #2e323b; }\nmenu, .menu, popover, .popup { background-color: #1e2127; color: #eef2f0; border: 1px solid #2e323b; }\nmenuitem:hover, modelbutton:hover { background-color: #2a2e37; color: #ffffff; }\n'
    open(user_css, "w", encoding="utf-8").write(surface_css + "\n" + "".join(accent_lines))
    open(os.path.join(gtk_dir, "settings.ini"), "w", encoding="utf-8").write(
        f"[Settings]\ngtk-application-prefer-dark-theme={0 if is_light else 1}\ngtk-theme-name={'Adwaita' if is_light else 'spore-a'}\n"
    )
    xfconf_set("xsettings", "/Gtk/ApplicationPreferDarkTheme", "false" if is_light else "true", typ="bool")
    xfconf_set("xsettings", "/Net/ThemeName", "Adwaita" if is_light else "spore-a")
    _sync_terminal_theme(is_light)
    subprocess.run(["pkill", "-HUP", "-x", "xfsettingsd"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        import wm_theme_engine as wme
        wme.apply_wm_theme(wme.load_wm_cfg())
    except Exception:
        pass
    xfconf_set("xfwm4", "/general/theme", "spore-wm")
    subprocess.Popen(["sh", "-c", "sleep 0.15; xfconf-query -c xfwm4 -p /general/theme -s spore-wm"],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)
    if reload_apps:
        _reload_gtk_selection(reload_desktop=True)
    _notify_bar()

def render_terminal_icon(accent_hex="#7ec30b"):
    try:
        ns = 'xmlns="http:' + '//www.' + 'w3.org/2000/svg"'
        acc = accent_hex if (isinstance(accent_hex, str) and accent_hex.startswith("#") and len(accent_hex) in (4, 7)) else "#7ec30b"
        svg = (
            f'<svg {ns} width="48" height="48" viewBox="0 0 48 48">'
            f'<defs>'
            f'<linearGradient id="tBg" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="#2a2f3a"/>'
            f'<stop offset="100%" stop-color="#14171d"/>'
            f'</linearGradient>'
            f'<linearGradient id="tRim" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="#5a6577" stop-opacity="0.75"/>'
            f'<stop offset="100%" stop-color="#1d222b" stop-opacity="0.9"/>'
            f'</linearGradient>'
            f'</defs>'
            f'<rect x="3" y="5" width="42" height="38" rx="9" fill="url(#tBg)" stroke="url(#tRim)" stroke-width="1.6"/>'
            f'<path d="M13 18.5L21.5 24.5L13 30.5" fill="none" stroke="{acc}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<rect x="24.5" y="29" width="11" height="3.6" rx="1.8" fill="#e2e8f0"/>'
            f'</svg>'
        )
        out_p = "/opt/spore/viget/icons/spore-terminal.svg"
        os.makedirs(os.path.dirname(out_p), exist_ok=True)
        with open(out_p, "w", encoding="utf-8") as f:
            f.write(svg)
        try:
            import bar_core
            if hasattr(bar_core, "_PB_CACHE"):
                for k in list(bar_core._PB_CACHE.keys()):
                    if "spore-terminal.svg" in str(k):
                        bar_core._PB_CACHE.pop(k, None)
        except Exception:
            pass
    except Exception:
        pass

def apply_profile(cfg, notify_bar=True):
    lock_fp = open("/tmp/spore_apply_profile.lock", "w")
    try:
        fcntl.flock(lock_fp, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        save_app_cfg(cfg)
        open("/tmp/spore_apply_pending", "w").write("1")
        lock_fp.close()
        return
    guard = None
    try:
        try:
            from theme_apply_guard import ThemeApplyGuard
            guard = ThemeApplyGuard()
            guard.lock()
        except Exception:
            guard = None
        _apply_profile_locked(cfg, notify_bar=notify_bar)
        if guard:
            exp_acc = cfg.get("folder_color") if cfg.get("profile_mode") == "custom" else None
            guard.verify_applied(expected_accent=exp_acc, timeout=2.5)
            guard.touch_top_window()
        if os.path.exists("/tmp/spore_apply_pending"):
            try: os.remove("/tmp/spore_apply_pending")
            except Exception: pass
            _apply_profile_locked(get_app_cfg(), notify_bar=True)
    finally:
        if guard:
            guard.unlock()
        fcntl.flock(lock_fp, fcntl.LOCK_UN)
        lock_fp.close()

def _apply_profile_locked(cfg, notify_bar=True):
    _dbg(f'_apply_profile_locked mode={cfg.get("profile_mode")} notify={notify_bar} DISPLAY={os.environ.get("DISPLAY")} DBUS={bool(os.environ.get("DBUS_SESSION_BUS_ADDRESS"))}')
    save_app_cfg(cfg)
    mode = cfg.get("profile_mode", "standard")
    bcfg = get_bar_cfg()
    eng = _load_theme_engine()

    if mode == "standard":
        if "/opt/spore/viget" not in sys.path:
            sys.path.insert(0, "/opt/spore/viget")
        from bar_core import get_theme
        bcfg["color_mode"] = "auto"
        save_json(BAR_CFG, bcfg)
        if notify_bar: _notify_bar()
        auto_acc = get_theme().get("accent", "#7aa2f7")

        derived = eng.derive_theme(auto_acc, "custom", auto_acc)
        d_blk = derived[0] if isinstance(derived, tuple) else derived
        eng.render_icons(d_blk["derived"]["folder_front"], d_blk["derived"]["folder_back"])
        _dbg(f'standard auto_acc={auto_acc}'); eng.render_gtk_css(auto_acc); render_terminal_icon(auto_acc); apply_ui_variant(cfg.get("ui_theme", "dark"))
        cur_marker = os.path.expanduser("~/.local/share/icons/spore/.last_color")
        eng.render_cursors("#ffffff")
        open(cur_marker, "w").write("#ffffff")
        if "/opt/spore/icons" not in sys.path:
            sys.path.insert(0, "/opt/spore/icons")
        from ensure_icons import fix_icons
        fix_icons(force=True)
        subprocess.run(["gtk-update-icon-cache", "-f", "-t", os.path.expanduser("~/.local/share/icons/spore")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        xfconf_set("xsettings", "/Net/IconThemeName", "Adwaita")
        subprocess.run(["pkill", "-HUP", "xfsettingsd"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.15)
        xfconf_set("xsettings", "/Net/IconThemeName", "spore")
        subprocess.run(["pkill", "-HUP", "xfsettingsd"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        apply_cursor_theme("spore")
        _rd = desktop_accent_stale(auto_acc)   # было: всегда False -> рамка выделения не обновлялась
        _reload_gtk_selection(reload_desktop=_rd)
        if _rd: mark_desktop_accent(auto_acc)

    elif mode == "preset":
        pr = cfg.get("preset", "void-green")
        tfile = os.path.join("/opt/spore/themes", f"{pr}.json")
        acc = "#478061"
        if os.path.exists(tfile):
            acc = json.load(open(tfile)).get("accent", "#478061")
        derived = eng.derive_theme(acc, "standard", None)
        d_blk = derived[0] if isinstance(derived, tuple) else derived
        eng.render_icons(d_blk["derived"]["folder_front"], d_blk["derived"]["folder_back"])
        eng.render_gtk_css(acc); apply_ui_variant(resolve_effective_ui_theme(), reload_apps=False); render_terminal_icon(acc); apply_ui_variant(cfg.get("ui_theme", "dark"))
        eng.render_cursors(acc)
        _rd = (not cfg.get('_no_desktop_restart', False)) or desktop_accent_stale(acc)
        _reload_gtk_selection(_rd)
        if _rd: mark_desktop_accent(acc)
        if "/opt/spore/icons" not in sys.path:
            sys.path.insert(0, "/opt/spore/icons")
        from ensure_icons import fix_icons
        fix_icons(force=True)
        subprocess.run(["gtk-update-icon-cache", "-f", "-t", os.path.expanduser("~/.local/share/icons/spore")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        xfconf_set("xsettings", "/Net/IconThemeName", "Adwaita")
        subprocess.run(["pkill", "-HUP", "xfsettingsd"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.15)
        xfconf_set("xsettings", "/Net/IconThemeName", "spore")
        subprocess.run(["pkill", "-HUP", "xfsettingsd"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        apply_cursor_theme("spore")
        pass

    elif mode == "custom":
        fc = cfg.get("folder_color", "#478061")
        cc = cfg.get("cursor_color", fc)
        ct = cfg.get("cursor_theme", "spore")
        derived = eng.derive_theme(fc, "custom", fc)
        d_blk = derived[0] if isinstance(derived, tuple) else derived
        eng.render_icons(d_blk["derived"]["folder_front"], d_blk["derived"]["folder_back"])
        eng.render_gtk_css(fc); render_terminal_icon(fc); apply_ui_variant(cfg.get("ui_theme", "dark"))
        if ct == "spore":
            eng.render_cursors(cc)
        if "/opt/spore/icons" not in sys.path:
            sys.path.insert(0, "/opt/spore/icons")
        from ensure_icons import fix_icons
        fix_icons(force=True)
        subprocess.run(["gtk-update-icon-cache", "-f", "-t", os.path.expanduser("~/.local/share/icons/spore")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        xfconf_set("xsettings", "/Net/IconThemeName", "Adwaita")
        time.sleep(0.05)
        xfconf_set("xsettings", "/Net/IconThemeName", cfg.get("icon_theme", "spore"))
        apply_cursor_theme(ct)
        _rd = (not cfg.get('_no_desktop_restart', False)) or desktop_accent_stale(fc)
        _reload_gtk_selection(_rd)
        if _rd: mark_desktop_accent(fc)
        save_json(BAR_CFG, bcfg)
        if notify_bar: _notify_bar()


BAR_PID_FILE = os.path.expanduser("~/.cache/spore/bar.pid")

def _notify_bar():
    """Шлёт USR1 только живой панели из pid-файла (без pkill -f)."""
    try:
        pid = int(open(BAR_PID_FILE).read().strip())
        if "spore-bar" not in open(f"/proc/{pid}/cmdline").read():
            return
        os.kill(pid, 10)  # SIGUSR1
    except (OSError, ValueError):
        pass
