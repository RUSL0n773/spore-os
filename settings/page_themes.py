#!/usr/bin/env python3
import os, json, math, subprocess, gi, cairo
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf
from settings_core import (get_bar_cfg, save_bar_cfg, get_app_cfg, apply_profile,
                           get_wall_cfg, save_wall_cfg, set_wallpaper_now)
from wm_theme_engine import load_wm_cfg as get_wm_cfg, save_wm_cfg, apply_wm_theme
from bar_core import get_current_wallpaper
import sys as _sys; _sys.path.insert(0, "/opt/spore") if "/opt/spore" not in _sys.path else None; from spore_i18n import tr, apply_system_locale; apply_system_locale()

USER_THEMES_PATH = os.path.expanduser("~/.config/spore/user_themes.json")

OFFICIAL_THEMES = [
    {
        "id": "spore-std", "name": tr("SPORE Стандарт"), "accent": "#62af85",
        "wall": "/opt/spore/wallpapers/official/13-twilight.jpg",
        "bar": {"preset": "standard", "center_island": False, "bar_opacity": 0.65, "bar_tint": "auto", "color_mode": "auto"},
        "wm": {"preset": "standard", "btn_side": "right", "title_align": "center", "accent": "#62af85"},
        "app": {"profile_mode": "standard", "preset": "void-green", "icon_theme": "spore", "cursor_theme": "spore"},
    },
    {
        "id": "void-emerald", "name": tr("Void Изумруд"), "accent": "#478061",
        "wall": "/opt/spore/wallpapers/official/02-emerald.svg",
        "bar": {"preset": "custom", "center_island": True, "bar_opacity": 0.72, "bar_tint": "auto", "color_mode": "custom", "custom_color": "#478061"},
        "wm": {"preset": "custom", "btn_side": "left", "title_align": "center", "accent": "#478061"},
        "app": {"profile_mode": "preset", "preset": "void-green", "icon_theme": "spore", "cursor_theme": "spore"},
    },
    {
        "id": "cyber-nebula", "name": tr("Cyber Небула"), "accent": "#a855f7",
        "wall": "/opt/spore/wallpapers/official/04-nebula.svg",
        "bar": {"preset": "custom", "center_island": True, "bar_opacity": 0.75, "bar_tint": "dark", "color_mode": "custom", "custom_color": "#a855f7"},
        "wm": {"preset": "custom", "btn_side": "right", "title_align": "left", "accent": "#a855f7"},
        "app": {"profile_mode": "preset", "preset": "purple", "icon_theme": "spore", "cursor_theme": "spore"},
    },
]

def _load_user_themes():
    if os.path.exists(USER_THEMES_PATH):
        try:
            d = json.load(open(USER_THEMES_PATH, encoding="utf-8"))
            if isinstance(d, list): return d
        except Exception: pass
    return []

def _save_user_themes(lst):
    os.makedirs(os.path.dirname(USER_THEMES_PATH), exist_ok=True)
    json.dump(lst, open(USER_THEMES_PATH, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

def _capture_snapshot(name, tid=None):
    b = dict(get_bar_cfg())
    w = dict(get_wm_cfg())
    a = dict(get_app_cfg())
    wl = dict(get_wall_cfg())
    wp = get_current_wallpaper() or "/opt/spore/wallpapers/official/13-twilight.jpg"
    acc = b.get("custom_color", "#62af85") if b.get("color_mode") == "custom" else a.get("folder_color", "#62af85")
    return {
        "id": tid or f"usr-{os.urandom(3).hex()}",
        "name": name, "accent": acc, "wall": wp,
        "bar": b, "wm": w, "app": a,
        "wall_cfg": {"enabled": bool(wl.get("enabled", False)), "day_time": wl.get("day_time", "08:00"),
                     "day_path": wl.get("day_path", wp), "night_time": wl.get("night_time", "20:00"), "night_path": wl.get("night_path", wp)},
    }

def _apply_full_theme(t, on_theme_change):
    import time
    from settings_core import xfconf_set, _notify_bar
    b = dict(get_bar_cfg()); b.update(t.get("bar", {})); save_bar_cfg(b)
    w = dict(get_wm_cfg()); w.update(t.get("wm", {})); save_wm_cfg(w); apply_wm_theme(w)
    a = dict(get_app_cfg()); a.update(t.get("app", {}))
    wc = t.get("wall_cfg")
    target_wall = t.get("wall", "")
    if wc and wc.get("enabled"):
        cur_wc = get_wall_cfg(); cur_wc.update(wc); save_wall_cfg(cur_wc)
        subprocess.Popen("pkill -f '[w]all_scheduler.py'; nohup python3 /opt/spore/settings/wall_scheduler.py >/dev/null 2>&1 &", shell=True)
    else:
        if wc:
            cur_wc = get_wall_cfg(); cur_wc.update(wc); save_wall_cfg(cur_wc)
        subprocess.Popen("pkill -f '[w]all_scheduler.py'", shell=True)
        if target_wall and os.path.exists(target_wall):
            try:
                props = subprocess.check_output(["xfconf-query", "-c", "xfce4-desktop", "-l"], stderr=subprocess.DEVNULL).decode().splitlines()
                for pr in props:
                    if pr.endswith("/last-image"):
                        xfconf_set("xfce4-desktop", pr, target_wall)
            except Exception:
                pass
            subprocess.run(["python3", "/opt/spore/spore-theme.py", target_wall], stderr=subprocess.DEVNULL)
            time.sleep(0.1)
    apply_profile(a, notify_bar=True)
    save_bar_cfg(b)
    _notify_bar()
    on_theme_change()

_PB_CACHE = {}
def _get_bg(path, w, h):
    k = (path, w, h)
    if k not in _PB_CACHE and path and os.path.exists(path):
        try: _PB_CACHE[k] = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, w, h, False)
        except Exception: _PB_CACHE[k] = None
    return _PB_CACHE.get(k)

def _hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16)/255.0 for i in (0, 2, 4)) if len(h) == 6 else (0.4, 0.7, 0.5)

def _rrect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x+w-r, y+r, r, -math.pi/2, 0); cr.arc(x+w-r, y+h-r, r, 0, math.pi/2)
    cr.arc(x+r, y+h-r, r, math.pi/2, math.pi); cr.arc(x+r, y+r, r, math.pi, 3*math.pi/2)
    cr.close_path()

def build_themes_page(on_theme_change):
    user_themes = _load_user_themes()
    st = {"sel_id": OFFICIAL_THEMES[0]["id"], "sel_user": False, "applied_id": None}

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    box.set_margin_top(24); box.set_margin_bottom(28); box.set_margin_start(32); box.set_margin_end(32)
    hdr = Gtk.Label(label=tr("Темы")); hdr.set_xalign(0.0); hdr.get_style_context().add_class("page-title")
    box.pack_start(hdr, False, False, 0)

    CW, CH = 168, 102
    def _make_theme_card(t, is_user):
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); wrap.set_halign(Gtk.Align.START)
        eb = Gtk.EventBox(); eb.set_visible_window(True); eb.set_size_request(CW, CH); eb.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        eb.connect("button-press-event", lambda w, ev, tid=t["id"], u=is_user: (st.update({"sel_id": tid, "sel_user": u}), sync_ui(), True)[2] if ev.button == 1 else False)
        da = Gtk.DrawingArea(); da.set_size_request(CW, CH)
        def _draw(w, cr, item=t):
            cr.set_antialias(cairo.ANTIALIAS_BEST); _rrect(cr, 0, 0, CW, CH, 8); cr.clip()
            pb = _get_bg(item.get("wall", ""), CW, CH)
            if pb: Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0); cr.paint()
            else: cr.set_source_rgb(0.08, 0.09, 0.11); cr.rectangle(0, 0, CW, CH); cr.fill()
            ar, ag, ab = _hex_rgb(item.get("accent", "#62af85"))
            # Мини-панель сверху
            cr.set_source_rgba(0.05, 0.06, 0.08, 0.78); cr.rectangle(0, 0, CW, 14); cr.fill()
            cr.set_source_rgb(ar, ag, ab); cr.arc(8, 7, 2.5, 0, 6.283); cr.fill()
            # Мини-окно внутри карточки
            _rrect(cr, 22, 26, CW - 44, CH - 38, 6); cr.set_source_rgba(0.11, 0.12, 0.15, 0.92); cr.fill()
            _rrect(cr, 30, 38, 48, 8, 4); cr.set_source_rgb(ar, ag, ab); cr.fill()
            _rrect(cr, 30, 52, 76, 6, 3); cr.set_source_rgba(1, 1, 1, 0.25); cr.fill()
            cr.reset_clip(); _rrect(cr, 1, 1, CW-2, CH-2, 8)
            sel = (st["sel_id"] == item["id"])
            cr.set_source_rgb(ar, ag, ab) if sel else cr.set_source_rgba(1, 1, 1, 0.14)
            cr.set_line_width(2.5 if sel else 1.0); cr.stroke()
        da.connect("draw", _draw); eb.add(da)
        lbl = Gtk.Label(label=t["name"]); lbl.set_size_request(CW, -1); lbl.set_ellipsize(3); lbl.set_max_width_chars(18); lbl.set_xalign(0.5); lbl.get_style_context().add_class("row-desc")
        wrap.pack_start(eb, False, False, 0); wrap.pack_start(lbl, False, False, 0); return wrap

    sub1 = Gtk.Label(label=tr("ОФИЦИАЛЬНЫЕ ТЕМЫ SPORE OS")); sub1.set_xalign(0.0); sub1.get_style_context().add_class("row-desc")
    box.pack_start(sub1, False, False, 0)
    off_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); off_card.get_style_context().add_class("grp-card")
    off_flow = Gtk.FlowBox(); off_flow.set_selection_mode(Gtk.SelectionMode.NONE); off_flow.set_homogeneous(False); off_flow.set_column_spacing(12); off_flow.set_row_spacing(12)
    off_flow.set_margin_top(14); off_flow.set_margin_bottom(14); off_flow.set_margin_start(14); off_flow.set_margin_end(14)
    off_card.pack_start(off_flow, False, False, 0); box.pack_start(off_card, False, False, 0)

    sub2 = Gtk.Label(label=tr("МОИ СОХРАНЁННЫЕ ТЕМЫ (ПАНЕЛЬ + ОКНА + ОФОРМЛЕНИЕ + ОБОИ)")); sub2.set_xalign(0.0); sub2.get_style_context().add_class("row-desc")
    box.pack_start(sub2, False, False, 0)
    usr_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); usr_card.get_style_context().add_class("grp-card")
    usr_flow = Gtk.FlowBox(); usr_flow.set_selection_mode(Gtk.SelectionMode.NONE); usr_flow.set_homogeneous(False); usr_flow.set_column_spacing(12); usr_flow.set_row_spacing(12)
    usr_flow.set_margin_top(14); usr_flow.set_margin_bottom(14); usr_flow.set_margin_start(14); usr_flow.set_margin_end(14)
    usr_card.pack_start(usr_flow, False, False, 0); box.pack_start(usr_card, False, False, 0)

    def _on_add_theme(*a):
        dlg = Gtk.Dialog(title="Сохранить текущую тему", transient_for=box.get_toplevel(), flags=0)
        dlg.add_buttons(tr("Отмена"), Gtk.ResponseType.CANCEL, tr("Сохранить"), Gtk.ResponseType.OK)
        ca = dlg.get_content_area(); ca.set_spacing(8); ca.set_margin_top(12); ca.set_margin_bottom(12); ca.set_margin_start(14); ca.set_margin_end(14)
        ent = Gtk.Entry(); ent.set_placeholder_text("Название темы (например: Моя тёмная)")
        ca.pack_start(Gtk.Label(label="Сохранит текущую Панель, Окна, Оформление и Обои:"), False, False, 0)
        ca.pack_start(ent, False, False, 0); dlg.show_all()
        if dlg.run() == Gtk.ResponseType.OK:
            nm = ent.get_text().strip() or f"Моя тема #{len(user_themes)+1}"
            snap = _capture_snapshot(nm); user_themes.append(snap); _save_user_themes(user_themes)
            st.update({"sel_id": snap["id"], "sel_user": True})
        dlg.destroy(); sync_ui()

    def _on_overwrite(*a):
        if not st["sel_user"]: return
        dlg = Gtk.MessageDialog(transient_for=box.get_toplevel(), flags=0, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE, text="Перезаписать выбранную тему?")
        dlg.format_secondary_text("Текущие настройки Панели, Окон, Оформления и Обоев заменят эту тему.")
        dlg.add_buttons(tr("Отмена"), Gtk.ResponseType.CANCEL, "Да, перезаписать", Gtk.ResponseType.OK)
        res = dlg.run(); dlg.destroy()
        if res == Gtk.ResponseType.OK:
            for i, ut in enumerate(user_themes):
                if ut["id"] == st["sel_id"]:
                    user_themes[i] = _capture_snapshot(ut["name"], tid=ut["id"])
                    _save_user_themes(user_themes); break
            sync_ui()

    def _on_delete(*a):
        if not st["sel_user"]: return
        dlg = Gtk.MessageDialog(transient_for=box.get_toplevel(), flags=0, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE, text="Удалить выбранную тему?")
        dlg.add_buttons(tr("Отмена"), Gtk.ResponseType.CANCEL, "Удалить", Gtk.ResponseType.OK)
        res = dlg.run(); dlg.destroy()
        if res == Gtk.ResponseType.OK:
            user_themes[:] = [ut for ut in user_themes if ut["id"] != st["sel_id"]]
            _save_user_themes(user_themes)
            st.update({"sel_id": OFFICIAL_THEMES[0]["id"], "sel_user": False}); sync_ui()

    def sync_ui():
        for c in off_flow.get_children(): off_flow.remove(c)
        for ot in OFFICIAL_THEMES: off_flow.add(_make_theme_card(ot, False))
        off_flow.show_all()

        for c in usr_flow.get_children(): usr_flow.remove(c)
        for ut in user_themes: usr_flow.add(_make_theme_card(ut, True))
        pw = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); pw.set_halign(Gtk.Align.START)
        pb = Gtk.Button(label="+"); pb.set_size_request(CW, CH); pb.get_style_context().add_class("seg-btn"); pb.connect("clicked", _on_add_theme)
        pl = Gtk.Label(label=tr("Сохранить текущую")); pl.get_style_context().add_class("row-desc")
        pw.pack_start(pb, False, False, 0); pw.pack_start(pl, False, False, 0); usr_flow.add(pw); usr_flow.show_all()

        ov_btn.set_visible(st["sel_user"]); del_btn.set_visible(st["sel_user"])
        can_app = (st["sel_id"] != st["applied_id"])
        app_btn.set_sensitive(can_app)
        asc = app_btn.get_style_context()
        asc.remove_class("wm-locked") if can_app else asc.add_class("wm-locked")

    act = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10); act.set_halign(Gtk.Align.END)
    st_lbl = Gtk.Label(label=""); st_lbl.get_style_context().add_class("row-desc")
    ov_btn = Gtk.Button(label=tr("↻ Перезаписать")); ov_btn.get_style_context().add_class("seg-btn"); ov_btn.connect("clicked", _on_overwrite)
    del_btn = Gtk.Button(label="✕ Удалить"); del_btn.get_style_context().add_class("seg-btn"); del_btn.connect("clicked", _on_delete)
    app_btn = Gtk.Button(label=tr("Применить тему")); app_btn.get_style_context().add_class("seg-btn"); app_btn.get_style_context().add_class("seg-active")

    def on_apply(*a):
        target = next((x for x in OFFICIAL_THEMES + user_themes if x["id"] == st["sel_id"]), None)
        if not target: return
        app_btn.set_sensitive(False); st_lbl.set_text("Применяем тему...")
        def _do(): _apply_full_theme(target, on_theme_change); app_btn.set_sensitive(True); st_lbl.set_text("✓ Тема применена"); GLib.timeout_add(2500, lambda: (st_lbl.set_text(""), False)[1]); return False
        GLib.idle_add(_do)

    app_btn.connect("clicked", on_apply)
    act.pack_start(st_lbl, False, False, 0); act.pack_start(ov_btn, False, False, 0); act.pack_start(del_btn, False, False, 0); act.pack_start(app_btn, False, False, 0)
    box.pack_start(act, False, False, 0); sync_ui(); return box
