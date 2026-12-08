import re
#!/usr/bin/env python3
import os, json
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, GdkPixbuf, Gio

BASE = os.path.expanduser("~/spore/viget")
ICONS = os.path.join(BASE, "icons")
PIN_FILE = os.path.join(BASE, "pinned.json")
CFG_FILE = os.path.join(BASE, "bar-config.json")
WALLPAPER = os.path.expanduser("~/.cache/spore/wallpaper.png")

def get_current_wallpaper():
    import subprocess
    try:
        props = subprocess.check_output(["xfconf-query", "-c", "xfce4-desktop", "-l"], stderr=subprocess.DEVNULL).decode().splitlines()
        img_props = [p for p in props if p.endswith("/last-image")]
        # Приоритет основному монитору (monitor0 / workspace0)
        img_props.sort(key=lambda s: (0 if "monitor0" in s else 1, 0 if "workspace0" in s else 1, s))
        for p in img_props:
            val = subprocess.check_output(["xfconf-query", "-c", "xfce4-desktop", "-p", p], stderr=subprocess.DEVNULL).decode().strip()
            if val and os.path.exists(val):
                return val
    except Exception:
        pass
    return WALLPAPER if os.path.exists(WALLPAPER) else None

_THEME_WALL_CACHE = {}

def get_ui_mode():
    try:
        ap = os.path.expanduser("~/.config/spore/appearance.json")
        if os.path.exists(ap):
            cfg = json.load(open(ap, encoding="utf-8"))
            m = cfg.get("ui_theme", "dark")
            if m == "auto":
                import datetime
                now_hm = datetime.datetime.now().strftime("%H:%M")
                dt = cfg.get("ui_day_time", "08:00")
                nt = cfg.get("ui_night_time", "20:00")
                return "light" if (dt <= now_hm < nt) else "dark"
            return m if m in ("light", "dark") else "dark"
    except Exception:
        pass
    return "dark"

_THEME_CACHE = {"sig": None, "val": None}

def get_theme():
    try:
        m1 = os.path.getmtime(CFG_FILE) if os.path.exists(CFG_FILE) else 0
        ap = os.path.expanduser("~/.config/spore/appearance.json")
        m2 = os.path.getmtime(ap) if os.path.exists(ap) else 0
        wp_f = os.path.expanduser("~/.config/spore/wallpaper.json")
        m3 = os.path.getmtime(wp_f) if os.path.exists(wp_f) else 0
        sig = (m1, m2, m3)
        if _THEME_CACHE["sig"] == sig and _THEME_CACHE["val"] is not None:
            return _THEME_CACHE["val"]
    except Exception:
        sig = None
    cfg = json.load(open(CFG_FILE)) if os.path.exists(CFG_FILE) else {}
    accent = cfg.get("custom_color", "#52e098")
    opacity = float(cfg.get("bar_opacity", 0.65))
    tint_mode = cfg.get("bar_tint", "auto")
    bg_rgb = (14, 16, 18)

    wp = get_current_wallpaper()
    if wp and os.path.exists(wp):
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(wp, 64, 64, False)
            px = pb.get_pixels(); n_ch, stride = pb.get_n_channels(), pb.get_rowstride()
            w, h = pb.get_width(), pb.get_height()
            all_px = [(px[y*stride+x*n_ch], px[y*stride+x*n_ch+1], px[y*stride+x*n_ch+2])
                      for y in range(h) for x in range(w)]

            if cfg.get("color_mode", "auto") == "auto" and all_px:
                # Ищем сначала насыщенные, если мало — берём любые выраженные оттенки обоев
                cand = [p for p in all_px if 35 < max(p) < 245 and (max(p) - min(p)) > 25]
                if len(cand) < 15:
                    cand = [p for p in all_px if 25 < max(p) < 245 and (max(p) - min(p)) > 10]
                if cand:
                    import colorsys
                    bins = {}
                    for r0, g0, b0 in cand:
                        h_val, s_val, v_val = colorsys.rgb_to_hsv(r0/255.0, g0/255.0, b0/255.0)
                        bucket = int(h_val * 24) % 24
                        bins.setdefault(bucket, []).append((r0, g0, b0, s_val))
                    best = max(bins.values(), key=lambda lst: sum(x[3] for x in lst))
                    r = sum(p[0] for p in best) / len(best)
                    g = sum(p[1] for p in best) / len(best)
                    b = sum(p[2] for p in best) / len(best)
                    mx = max(r, g, b, 1.0)
                    if mx < 185:
                        k = 195.0 / mx
                        r, g, b = min(255, r * k), min(255, g * k), min(255, b * k)
                    accent = f"#{int(r):02x}{int(g):02x}{int(b):02x}"

            if tint_mode == "auto":
                top_h = max(1, h // 8)
                top_px = [(px[y*stride+x*n_ch], px[y*stride+x*n_ch+1], px[y*stride+x*n_ch+2])
                          for y in range(top_h) for x in range(w)]
                if top_px:
                    r_avg = int((sum(p[0] for p in top_px) / len(top_px)) * 0.22)
                    g_avg = int((sum(p[1] for p in top_px) / len(top_px)) * 0.22)
                    b_avg = int((sum(p[2] for p in top_px) / len(top_px)) * 0.22)
                    bg_rgb = (r_avg, g_avg, b_avg)
        except Exception:
            pass

    mode = get_ui_mode()
    if mode == "light":
        bg_rgb = (244, 244, 248)
    ah = accent.lstrip("#")
    acc_f = tuple(int(ah[i:i+2], 16) / 255.0 for i in (0, 2, 4))
    res = {"accent": accent, "accent_f": acc_f, "bg_rgb": bg_rgb, "opacity": opacity, "mode": mode}
    if sig is not None:
        _THEME_CACHE["sig"], _THEME_CACHE["val"] = sig, res
    return res

def get_accent():
    t = get_theme()
    return t["accent"], t["accent_f"]

_PB_CACHE = {}

def _tint_svg_for_light(path):
    try:
        if not path.endswith(".svg") or not os.path.exists(path):
            return path
        if not (path.startswith(ICONS) or path.startswith("/tmp/spore-")):
            return path
        txt = open(path, encoding="utf-8").read()
        if os.path.basename(path) == "spore-logo.svg":
            txt = re.sub(r'(stroke|fill)="(?!none|transparent|url)[^"]+"', r'\1="#1b1b1f"', txt, flags=re.I)
        else:
            for light_hex in ("#eef2f0", "#ffffff", "#fff", "#d6e0da", "#cbd5d0", "#e2e8f0", "#f3f4f6"):
                txt = txt.replace(light_hex, "#1b1b1f").replace(light_hex.upper(), "#1b1b1f")
            txt = txt.replace("currentColor", "#1b1b1f")
        dst = f"/tmp/spore-lt-{os.path.basename(path)}"
        open(dst, "w", encoding="utf-8").write(txt)
        return dst
    except Exception:
        return path

def load_pixbuf(path_or_name, size=18):
    if not path_or_name: return None
    try:
        from settings_core import resolve_effective_ui_theme
        mode = resolve_effective_ui_theme()
    except Exception:
        mode = get_ui_mode()
    key = (path_or_name, size, mode)
    res = _load_pixbuf_uncached(path_or_name, size, mode)
    if res is not None:
        _PB_CACHE[key] = res
        return res
    return _PB_CACHE.get(key)

def _load_pixbuf_uncached(path_or_name, size=18, mode="dark"):
    if os.path.exists(path_or_name):
        target = _tint_svg_for_light(path_or_name) if mode == "light" else path_or_name
        try: return GdkPixbuf.Pixbuf.new_from_file_at_scale(target, size, size, True)
        except Exception: pass
    for ext in ("svg", "png"):
        custom = os.path.join(ICONS, f"{path_or_name.lower()}.{ext}")
        if os.path.exists(custom):
            target = _tint_svg_for_light(custom) if mode == "light" else custom
            try: return GdkPixbuf.Pixbuf.new_from_file_at_scale(target, size, size, True)
            except Exception: pass
    try:
        info = Gtk.IconTheme.get_default().lookup_icon(path_or_name.lower(), size, 0)
        if info: return info.load_icon()
    except Exception: pass
    return None

def _gicon_to_str(gicon):
    if isinstance(gicon, Gio.ThemedIcon):
        names = gicon.get_names()
        return names[0] if names else "application-x-executable"
    if isinstance(gicon, Gio.FileIcon):
        return gicon.get_file().get_path() or "application-x-executable"
    return "application-x-executable"

def resolve_default_browser():
    import subprocess
    app = Gio.AppInfo.get_default_for_uri_scheme("https") or Gio.AppInfo.get_default_for_uri_scheme("http")
    if not app:
        try:
            df = subprocess.check_output(["xdg-settings", "get", "default-web-browser"], stderr=subprocess.DEVNULL).decode().strip()
            if df:
                app = Gio.DesktopAppInfo.new(df)
        except Exception:
            pass
    if app:
        name = app.get_display_name() or app.get_name() or "Браузер"
        ico = _gicon_to_str(app.get_icon())
        exe = (app.get_executable() or "firefox").split("/")[-1].lower()
        wm_cls = ""
        if hasattr(app, "get_startup_wm_class"):
            wm_cls = (app.get_startup_wm_class() or "").lower()
        classes = list(dict.fromkeys([c for c in (wm_cls, exe, exe.replace("-bin", ""), "firefox", "firefox-esr", "navigator", "chromium", "google-chrome", "brave-browser") if c]))
        cmd = f"{app.get_executable() or exe} &"
        return {"name": name, "icon": ico, "cmd": cmd, "classes": classes}
    return None

def parse_desktop_file(uri):
    lines = [l.strip() for l in uri.replace("\r", "\n").split("\n") if l.strip()]
    raw = next((l for l in lines if "://" in l or l.startswith("/")), "")
    if not raw: return None
    if raw.startswith("trash:"):
        return {"id": "trash", "name": "Корзина", "classes": ["trash"], "cmd": "gio open trash:/// &", "icon": "user-trash"}
    f = Gio.File.new_for_uri(raw) if "://" in raw else Gio.File.new_for_path(raw)
    path = f.get_path()
    if path and path.endswith(".desktop") and os.path.exists(path):
        base_id = os.path.basename(path)[:-8].lower().replace(" ", "_")
        app = Gio.DesktopAppInfo.new_from_filename(path)
        if app:
            wm_cls = (app.get_startup_wm_class() or base_id).lower()
            return {"id": base_id, "name": app.get_name(), "classes": [wm_cls, base_id], "cmd": f"gio launch '{path}' &", "icon": _gicon_to_str(app.get_icon())}
        import configparser
        cp = configparser.ConfigParser(interpolation=None, strict=False); cp.read(path, encoding="utf-8")
        de = cp["Desktop Entry"] if "Desktop Entry" in cp else {}
        cmd = de.get("Exec", base_id).replace("%U", "").replace("%u", "").strip()
        return {"id": base_id, "name": de.get("Name", base_id), "classes": [base_id], "cmd": f"{cmd} &", "icon": de.get("Icon", base_id)}
    try:
        info = f.query_info("standard::display-name,standard::icon", 0, None)
        bname = info.get_display_name()
        return {"id": f"uri_{bname}", "name": bname, "classes": [bname.lower()], "cmd": f"gio open '{f.get_uri()}' &", "icon": _gicon_to_str(info.get_icon())}
    except Exception:
        return None
