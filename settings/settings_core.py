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

def _sel_log(msg):
    try:
        open("/tmp/spore_sel.log", "a", encoding="utf-8").write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")
    except Exception:
        pass

def _dbg(msg):
    try:
        with open("/tmp/spore_debug.log", "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")
    except Exception:
        pass

def set_wallpaper_now(img_path, silent=True):
    _dbg(f'set_wallpaper_now({img_path}, silent={silent})')
    if not img_path or not os.path.exists(img_path): return
    if silent:
        try: open("/tmp/spore_silent_wall", "w").write(str(time.monotonic()))
        except Exception: pass
    try:
        _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if _root not in sys.path:
            sys.path.insert(0, _root)
        from spore_wall import set_wallpaper_all
        set_wallpaper_all(img_path)
        if silent or get_app_cfg().get("profile_mode", "standard") != "standard":
            subprocess.run(["xfdesktop", "--reload"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
    except Exception:
        pass
    def _sync_wall_theme():
        if get_app_cfg().get("profile_mode", "standard") == "standard":
            c = get_app_cfg()
            apply_profile(c, notify_bar=True, silent=silent)
        else:
            _notify_bar()
    threading.Timer(0.65, _sync_wall_theme).start()

DESKTOP_ACCENT_MARK = os.path.expanduser("~/.cache/spore/desktop_accent")

def desktop_accent_stale(acc):
    """Проверяем, стартовал ли xfdesktop раньше обновления gtk.css или сменился акцент."""
    try:
        css_p = os.path.expanduser("~/.config/gtk-3.0/gtk.css")
        out = subprocess.check_output(["pgrep", "-x", "xfdesktop"], stderr=subprocess.DEVNULL).decode().split()
        if not out:
            return True
        pid = out[0]
        proc_t = os.path.getmtime(f"/proc/{pid}")
        if os.path.exists(css_p) and os.path.getmtime(css_p) > proc_t:
            return True
        return open(DESKTOP_ACCENT_MARK).read().strip() != str(acc).lower()
    except Exception:
        return True

def mark_desktop_accent(acc):
    try:
        os.makedirs(os.path.dirname(DESKTOP_ACCENT_MARK), exist_ok=True)
        open(DESKTOP_ACCENT_MARK, "w").write(str(acc).lower())
    except OSError:
        pass


def _paint_x11_root_wallpaper():
    try:
        import subprocess, os
        p = subprocess.run(
            ["xfconf-query", "-c", "xfce4-desktop", "-p", "/backdrop/screen0/monitoreDP/workspace0/last-image"],
            capture_output=True, text=True, timeout=1
        ).stdout.strip()
        if not p or not os.path.exists(p):
            p = subprocess.run(
                ["xfconf-query", "-c", "xfce4-desktop", "-p", "/backdrop/screen0/monitorVirtual-1/workspace0/last-image"],
                capture_output=True, text=True, timeout=1
            ).stdout.strip()
        if p and os.path.exists(p):
            subprocess.run(["feh", "--no-fehbg", "--bg-fill", p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1.5)
    except Exception:
        pass

def _ensure_cursors_async(eng, color_hex, theme_name="spore"):
    import os, threading
    if theme_name != "spore":
        apply_cursor_theme(theme_name)
        return
    cur_marker = os.path.expanduser("~/.local/share/icons/spore/.last_color")
    cur_dir = os.path.expanduser("~/.local/share/icons/spore/cursors")
    target = str(color_hex).strip().lower()
    try:
        if os.path.isdir(cur_dir) and os.listdir(cur_dir) and os.path.exists(cur_marker):
            if open(cur_marker, encoding="utf-8").read().strip().lower() == target:
                apply_cursor_theme("spore")
                return
    except Exception:
        pass
    def _worker():
        try:
            eng.render_cursors(color_hex)
            os.makedirs(os.path.dirname(cur_marker), exist_ok=True)
            open(cur_marker, "w", encoding="utf-8").write(target)
            apply_cursor_theme("spore")
        except Exception:
            pass
    threading.Thread(target=_worker, daemon=True).start()

def _fast_refresh_icons(icon_theme="spore"):
    import os, time, subprocess
    try:
        if "/opt/spore/icons" not in sys.path:
            sys.path.insert(0, "/opt/spore/icons")
        from ensure_icons import render_places_pngs, fix_icons
        tdir = os.path.expanduser(f"~/.local/share/icons/{icon_theme}")
        if not os.path.exists(os.path.join(tdir, "scalable/places/user-home.svg")):
            fix_icons(force=False)
        else:
            render_places_pngs()
        os.utime(tdir, None)
        pass
        xfconf_set("xsettings", "/Net/IconThemeName", "Adwaita")
        time.sleep(0.05)
        xfconf_set("xsettings", "/Net/IconThemeName", icon_theme)
        subprocess.run(["pkill", "-HUP", "-x", "xfsettingsd"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

def _has_open_thunar_windows():
    try:
        out = subprocess.check_output(["wmctrl", "-lx"], stderr=subprocess.DEVNULL).decode("utf-8", "ignore")
        return any("thunar.Thunar" in line for line in out.splitlines())
    except Exception:
        return False


def _apply_ab_gtk_theme():
    """Берёт свежий CSS из spore-a/gtk.css (после render_gtk_css), обновляет spore-a/spore-b (gtk.css + gtk-dark.css) и переключает A/B тему."""
    try:
        themes_dir = os.path.expanduser("~/.local/share/themes")
        css_a = os.path.join(themes_dir, "spore-a", "gtk-3.0", "gtk.css")
        css_b = os.path.join(themes_dir, "spore-b", "gtk-3.0", "gtk.css")
        dark_a = os.path.join(themes_dir, "spore-a", "gtk-3.0", "gtk-dark.css")
        dark_b = os.path.join(themes_dir, "spore-b", "gtk-3.0", "gtk-dark.css")
        if not os.path.exists(css_a):
            return
        raw_a = open(css_a, encoding="utf-8").read()
        fresh_block = "\n".join(l for l in raw_a.splitlines() if not l.strip().startswith("@import")).strip()
        if not fresh_block:
            return
        is_l = (resolve_effective_ui_theme() == "light")
        imp = '@import url("resource:///org/gtk/libgtk/theme/Adwaita/gtk-contained.css");\n' if is_l else '@import url("resource:///org/gtk/libgtk/theme/Adwaita/gtk-contained-dark.css");\n'
        full_css = imp + fresh_block + "\n"
        for target_css in (css_a, css_b, dark_a, dark_b):
            os.makedirs(os.path.dirname(target_css), exist_ok=True)
            with open(target_css + ".tmp", "w", encoding="utf-8") as f:
                f.write(full_css)
            os.replace(target_css + ".tmp", target_css)
        for _lnk in (os.path.expanduser("~/.themes/spore-a"), os.path.expanduser("~/.themes/spore-b")):
            os.makedirs(os.path.dirname(_lnk), exist_ok=True)
            _tgt = os.path.join(themes_dir, os.path.basename(_lnk))
            if not os.path.lexists(_lnk):
                os.symlink(_tgt, _lnk)
        cur = subprocess.run(["xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName"], capture_output=True, text=True).stdout.strip()
        nxt = "spore-b" if cur == "spore-a" else "spore-a"
        xfconf_set("xsettings", "/Net/ThemeName", nxt)
        subprocess.run(["pkill", "-HUP", "-x", "xfsettingsd"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

def _reload_gtk_selection(reload_desktop=True, silent=False):
    env = os.environ.copy()
    env["XCURSOR_PATH"] = os.path.expanduser("~/.local/share/icons") + ":" + os.path.expanduser("~/.icons") + ":/usr/share/icons"
    env.pop("XCURSOR_THEME", None)
    env["XCURSOR_SIZE"] = "24"
    env.setdefault("DISPLAY", ":0")
    _apply_ab_gtk_theme()

    if not (silent and _has_open_thunar_windows()):
        subprocess.run(["pkill", "-TERM", "-ix", "thunar"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(8):
            if subprocess.run(["pgrep", "-ix", "thunar"], stdout=subprocess.DEVNULL).returncode != 0:
                break
            time.sleep(0.02)
        else:
            subprocess.run(["pkill", "-9", "-ix", "thunar"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    if reload_desktop:
        _paint_x11_root_wallpaper()
        env.setdefault("DISPLAY", ":0")
        respawn_sh = (
            "DDIR=\"$HOME/.config/xfce4/desktop\"; "
            "ICF=\"$DDIR/icons.screen0.yaml\"; "
            "SAV=\"/tmp/spore_icons_saved.yaml\"; "
            "chmod 755 \"$DDIR\" 2>/dev/null || true; "
            "chmod 644 \"$ICF\" 2>/dev/null || true; "
            "xfdesktop --quit >/dev/null 2>&1 || true; "
            "for i in $(seq 1 20); do pgrep -x xfdesktop >/dev/null || break; sleep 0.04; done; "
            "pkill -9 -x xfdesktop 2>/dev/null || true; "
            "python3 /opt/spore/settings/desktop_icons_sync.py >/dev/null 2>&1 || true; "
            "[ -s \"$ICF\" ] && cp -f \"$ICF\" \"$SAV\"; "
            "sleep 0.1; "
            "pgrep -x xfdesktop >/dev/null || xfdesktop >/dev/null 2>&1 & "
            "sleep 1.2; "
            "[ -s \"$SAV\" ] && cp -f \"$SAV\" \"$ICF\"; "
            "xfdesktop --reload >/dev/null 2>&1 || true"
        )
        subprocess.Popen(
            ["sh", "-c", respawn_sh], env=env,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, close_fds=True
        )
    subprocess.run(["pkill", "-USR1", "-f", "[s]pore-alttab.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1)
    subprocess.run(["pkill", "-USR1", "-f", "[s]creenos.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["pkill", "-USR1", "-f", "[s]pore-settings.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not (silent and _has_open_thunar_windows()):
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
    _tmp_css = user_css + ".tmp"
    with open(_tmp_css, "w", encoding="utf-8") as _f:
        _f.write(surface_css + "\n" + "".join(accent_lines))
        _f.flush()
    os.replace(_tmp_css, user_css)
    _it = get_app_cfg().get("icon_theme", "spore")
    _ct = subprocess.run(["xfconf-query", "-c", "xsettings", "-p", "/Gtk/CursorThemeName"], capture_output=True, text=True).stdout.strip() or "spore"
    open(os.path.join(gtk_dir, "settings.ini"), "w", encoding="utf-8").write(
        f"[Settings]\ngtk-application-prefer-dark-theme={0 if is_light else 1}\ngtk-icon-theme-name={_it}\ngtk-cursor-theme-name={_ct}\n"
    )
    xfconf_set("xsettings", "/Gtk/ApplicationPreferDarkTheme", "false" if is_light else "true", typ="bool")
    cur_t = subprocess.run(["xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName"], capture_output=True, text=True).stdout.strip()
    xfconf_set("xsettings", "/Net/ThemeName", "Adwaita" if is_light else (cur_t if cur_t in ("spore-a", "spore-b") else "spore-a"))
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

def apply_profile(cfg, notify_bar=True, silent=False):
    if not silent and os.path.exists("/tmp/spore_silent_wall"):
        try:
            ts = float(open("/tmp/spore_silent_wall").read().strip())
            if time.monotonic() - ts < 4.0:
                silent = True
        except Exception:
            pass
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
        if not silent:
            try:
                from theme_apply_guard import ThemeApplyGuard
                guard = ThemeApplyGuard()
                guard.lock()
            except Exception:
                guard = None
        _apply_profile_locked(cfg, notify_bar=notify_bar, silent=silent)
        if guard:
            exp_acc = cfg.get("folder_color") if cfg.get("profile_mode") == "custom" else None
            guard.verify_applied(expected_accent=exp_acc, timeout=0.5)
            guard.touch_top_window()
        if os.path.exists("/tmp/spore_apply_pending"):
            try: os.remove("/tmp/spore_apply_pending")
            except Exception: pass
            latest = get_app_cfg()
            if latest != cfg:
                _apply_profile_locked(latest, notify_bar=True)
    finally:
        if guard:
            guard.unlock()
        fcntl.flock(lock_fp, fcntl.LOCK_UN)
        lock_fp.close()

def _apply_profile_locked(cfg, notify_bar=True, silent=False):
    _dbg(f'_apply_profile_locked mode={cfg.get("profile_mode")} notify={notify_bar}')
    save_app_cfg(cfg)
    mode = cfg.get("profile_mode", "standard")
    bcfg = get_bar_cfg()
    eng = _load_theme_engine()
    ui_var = resolve_effective_ui_theme(cfg)

    if mode == "standard":
        if "/opt/spore/viget" not in sys.path:
            sys.path.insert(0, "/opt/spore/viget")
        from bar_core import get_theme
        bcfg["color_mode"] = "auto"
        save_json(BAR_CFG, bcfg)
        if notify_bar:
            _notify_bar()
        auto_acc = get_theme().get("accent", "#7aa2f7")

        derived = eng.derive_theme(auto_acc, "custom", auto_acc)
        d_blk = derived[0] if isinstance(derived, tuple) else derived
        eng.render_icons(d_blk["derived"]["folder_front"], d_blk["derived"]["folder_back"])
        eng.render_gtk_css(auto_acc)
        render_terminal_icon(auto_acc)
        apply_ui_variant(ui_var, reload_apps=False)
        _fast_refresh_icons("spore")
        _ensure_cursors_async(eng, "#ffffff", "spore")
        _rd = desktop_accent_stale(auto_acc)
        _sel_log(f"standard auto_acc={auto_acc} _rd={_rd} silent={silent}")
        _reload_gtk_selection(reload_desktop=_rd, silent=silent)
        _notify_bar()
        if _rd:
            mark_desktop_accent(auto_acc)

    elif mode == "preset":
        pr = cfg.get("preset", "void-green")
        tfile = os.path.join("/opt/spore/themes", f"{pr}.json")
        acc = "#478061"
        if os.path.exists(tfile):
            acc = json.load(open(tfile)).get("accent", "#478061")
        derived = eng.derive_theme(acc, "standard", None)
        d_blk = derived[0] if isinstance(derived, tuple) else derived
        eng.render_icons(d_blk["derived"]["folder_front"], d_blk["derived"]["folder_back"])
        eng.render_gtk_css(acc)
        render_terminal_icon(acc)
        apply_ui_variant(ui_var, reload_apps=False)
        _fast_refresh_icons("spore")
        _ensure_cursors_async(eng, acc, "spore")
        _rd = (not cfg.get("_no_desktop_restart", False)) or desktop_accent_stale(acc)
        _reload_gtk_selection(reload_desktop=_rd)
        if _rd:
            mark_desktop_accent(acc)

    elif mode == "custom":
        fc = cfg.get("folder_color", "#478061")
        cc = cfg.get("cursor_color", fc)
        ct = cfg.get("cursor_theme", "spore")
        it = cfg.get("icon_theme", "spore")
        derived = eng.derive_theme(fc, "custom", fc)
        d_blk = derived[0] if isinstance(derived, tuple) else derived
        eng.render_icons(d_blk["derived"]["folder_front"], d_blk["derived"]["folder_back"])
        eng.render_gtk_css(fc)
        render_terminal_icon(fc)
        apply_ui_variant(ui_var, reload_apps=False)
        _fast_refresh_icons(it)
        _ensure_cursors_async(eng, cc, ct)
        _rd = (not cfg.get("_no_desktop_restart", False)) or desktop_accent_stale(fc)
        _reload_gtk_selection(reload_desktop=_rd)
        if _rd:
            mark_desktop_accent(fc)
        save_json(BAR_CFG, bcfg)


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
