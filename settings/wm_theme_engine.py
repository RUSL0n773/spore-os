#!/usr/bin/env python3
import os, json, shutil, subprocess, cairo
from gi.repository import GdkPixbuf

_BASE_CANDIDATES = (
    os.path.expanduser("~/.themes/WhiteSur-Dark-green/xfwm4"),   # машина разработчика
    "/usr/share/spore/wm-base/xfwm4",                            # кладётся в образ build-iso.sh
    "/usr/share/themes/WhiteSur-Dark-green/xfwm4",
)
BASE_SRC = next((p for p in _BASE_CANDIDATES if os.path.isdir(p)), _BASE_CANDIDATES[1])
THEME_DIR = os.path.expanduser("~/.local/share/themes/spore-wm/xfwm4")
CFG_PATH = os.path.expanduser("~/.config/spore/wm_theme.json")
T_PATH = os.path.expanduser("~/.config/spore/theme.json")

DEFAULT_CFG = {
    "preset": "standard", "btn_pos": "right", "title_align": "left",
    "show_icons": False, "icon_mode": "auto", "icon_custom": "#111317",
    "close_color": "#ff5f57", "max_color": "#28c840", "hide_color": "#febc2e",
}

def load_wm_cfg():
    cfg = dict(DEFAULT_CFG)
    if os.path.exists(CFG_PATH):
        try: cfg.update(json.load(open(CFG_PATH, encoding="utf-8")))
        except Exception: pass
    return cfg

def save_wm_cfg(cfg):
    os.makedirs(os.path.dirname(CFG_PATH), exist_ok=True)
    json.dump(cfg, open(CFG_PATH, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

def _hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4)) if len(h) == 6 else (0.5, 0.5, 0.5)

def get_accent_hex():
    if os.path.exists(T_PATH):
        try: return json.load(open(T_PATH, encoding="utf-8")).get("accent", "#62af85")
        except Exception: pass
    return "#62af85"

def resolve_icon_rgb(cfg, btn_hex):
    m = cfg.get("icon_mode", "auto")
    if m == "accent": return _hex_to_rgb(get_accent_hex())
    if m == "custom": return _hex_to_rgb(cfg.get("icon_custom", "#111317"))
    r, g, b = _hex_to_rgb(btn_hex)
    return (0.08, 0.09, 0.11) if (0.299*r + 0.587*g + 0.114*b) > 0.45 else (0.95, 0.96, 0.98)

def _is_light_ui():
    from settings_core import resolve_effective_ui_theme
    return resolve_effective_ui_theme() == "light"

def _paint_header_bg(cr, state, w, h):
    if _is_light_ui():
        cr.set_source_rgb(0.92, 0.93, 0.95) if state == "active" else cr.set_source_rgb(0.86, 0.87, 0.90)
        cr.rectangle(0, 0, w, h); cr.fill()
        cr.set_source_rgba(0, 0, 0, 0.10); cr.rectangle(0, h - 1, w, 1); cr.fill()
    else:
        cr.set_source_rgb(0.11, 0.12, 0.15) if state == "active" else cr.set_source_rgb(0.08, 0.09, 0.11)
        cr.rectangle(0, 0, w, h); cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.06); cr.rectangle(0, h - 1, w, 1); cr.fill()

def _get_title_surface(state, w, h):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    cr = cairo.Context(s)
    _paint_header_bg(cr, state, w, h)
    return s

def _recolor_header_tile(src_path, dst_path, state):
    if not os.path.exists(src_path):
        return
    pb = GdkPixbuf.Pixbuf.new_from_file(src_path)
    w, h = pb.get_width(), pb.get_height()
    # Берём альфа-канал исходного тайла (чтобы сохранить скруглённые верхние углы)
    alpha_surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    acr = cairo.Context(alpha_surf)
    from gi.repository import Gdk
    Gdk.cairo_set_source_pixbuf(acr, pb, 0, 0)
    acr.paint()

    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    cr = cairo.Context(out)
    _paint_header_bg(cr, state, w, h)
    cr.set_operator(cairo.OPERATOR_DEST_IN)
    cr.set_source_surface(alpha_surf, 0, 0)
    cr.paint()
    out.write_to_png(dst_path)

def draw_glyph(cr, kind, cx, cy, rgb):
    cr.set_source_rgba(rgb[0], rgb[1], rgb[2], 0.9)
    cr.set_line_width(1.25); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_join(cairo.LINE_JOIN_ROUND)
    d = 2.25
    if kind == "close":
        cr.move_to(cx - d, cy - d); cr.line_to(cx + d, cy + d)
        cr.move_to(cx + d, cy - d); cr.line_to(cx - d, cy + d)
    elif kind == "hide":
        cr.move_to(cx - d - 0.3, cy); cr.line_to(cx + d + 0.3, cy)
    elif kind in ("maximize", "maximize-toggled"):
        cr.move_to(cx - d, cy + d); cr.line_to(cx + d, cy - d)
        cr.move_to(cx + 0.3, cy - d); cr.line_to(cx + d, cy - d); cr.line_to(cx + d, cy - 0.3)
        cr.move_to(cx - 0.3, cy + d); cr.line_to(cx - d, cy + d); cr.line_to(cx - d, cy + 0.3)
    cr.stroke()

def _draw_btn(path, kind, state, col, cfg, w, h):
    surf = _get_title_surface(state, w, h)
    cr = cairo.Context(surf); cr.set_antialias(cairo.ANTIALIAS_BEST)
    cx, cy, r = w / 2.0, h / 2.0, 6.0
    if state == "inactive":
        cr.set_source_rgb(0.72, 0.74, 0.78) if _is_light_ui() else cr.set_source_rgb(0.35, 0.36, 0.38)
    else:
        cr.set_source_rgb(*_hex_to_rgb(col))
    cr.arc(cx, cy, r, 0, 6.2831853); cr.fill()
    if state in ("prelight", "pressed"):
        cr.set_source_rgba(0, 0, 0, 0.18 if state == "prelight" else 0.32)
        cr.arc(cx, cy, r, 0, 6.2831853); cr.fill()
    if cfg.get("show_icons", False) or state in ("prelight", "pressed"):
        draw_glyph(cr, kind, cx, cy, resolve_icon_rgb(cfg, col))
    surf.write_to_png(path)

def apply_wm_theme(cfg=None):
    cfg = load_wm_cfg() if cfg is None else cfg
    save_wm_cfg(cfg); os.makedirs(THEME_DIR, exist_ok=True)
    if os.path.exists(BASE_SRC):
        for fn in os.listdir(BASE_SRC):
            s = os.path.join(BASE_SRC, fn)
            if os.path.isfile(s): shutil.copy2(s, os.path.join(THEME_DIR, fn))

    # Перекрашиваем всю шапку окна (title-1..5 и углы top-left/top-right)
    for st in ("active", "inactive"):
        for base_name in ("title-1", "title-2", "title-3", "title-4", "title-5", "top-left", "top-right"):
            fn = f"{base_name}-{st}.png"
            _recolor_header_tile(os.path.join(BASE_SRC, fn), os.path.join(THEME_DIR, fn), st)

    w, h = 24, 28
    sp = os.path.join(BASE_SRC, "close-active.png")
    if os.path.exists(sp):
        pb = GdkPixbuf.Pixbuf.new_from_file(sp); w, h = pb.get_width(), pb.get_height()
    for kind, col in [("close", cfg["close_color"]), ("hide", cfg["hide_color"]), ("maximize", cfg["max_color"]), ("maximize-toggled", cfg["max_color"])]:
        for st in ("active", "inactive", "prelight", "pressed"):
            _draw_btn(os.path.join(THEME_DIR, f"{kind}-{st}.png"), kind, st, col, cfg, w, h)

    # Обновляем themerc: выравнивание + контрастный цвет текста заголовка для светлой/тёмной темы
    trc = os.path.join(THEME_DIR, "themerc")
    drop_keys = ("title_alignment=", "active_text_color=", "inactive_text_color=")
    lines = [l for l in (open(trc, encoding="utf-8").readlines() if os.path.exists(trc) else []) if not l.startswith(drop_keys)]
    is_light = _is_light_ui()
    lines.append(f"title_alignment={cfg['title_align']}\n")
    lines.append(f"active_text_color={'#181a1e' if is_light else '#eef2f0'}\n")
    lines.append(f"inactive_text_color={'#6b7280' if is_light else '#8b949e'}\n")
    open(trc, "w", encoding="utf-8").writelines(lines)

    layout = "CMH|" if cfg["btn_pos"] == "left" else "|HMC"
    for p, v in [("/general/button_layout", layout), ("/general/title_alignment", cfg["title_align"])]:
        subprocess.run(["xfconf-query", "-c", "xfwm4", "-p", p, "-n", "-t", "string", "-s", v], check=False)
    for th in ("Adwaita", "spore-wm"):
        subprocess.run(["xfconf-query", "-c", "xfwm4", "-p", "/general/theme", "-s", th], check=False)

if __name__ == "__main__": apply_wm_theme()
