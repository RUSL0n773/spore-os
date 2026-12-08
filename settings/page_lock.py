#!/usr/bin/env python3
import os, json, math, getpass, subprocess, gi, cairo
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib
from page_bar import make_group, make_row
from bar_core import get_current_wallpaper, get_theme
from settings_core import get_wall_cfg
import sys as _sys; _sys.path.insert(0, "/opt/spore") if "/opt/spore" not in _sys.path else None; from spore_i18n import tr, apply_system_locale; apply_system_locale()

LOCK_CFG_PATH = os.path.expanduser("~/.config/spore/lock.json")
AVATAR_PATH = os.path.expanduser("~/.config/spore/avatar.png")
FACE_PATH = os.path.expanduser("~/.face")
OFFICIAL_WALLS = [
    ("/opt/spore/wallpapers/wallpaper.svg", "SPORE OS"),
    ("/opt/spore/wallpapers/official/02-emerald.svg", "Изумруд"),
    ("/opt/spore/wallpapers/official/03-obsidian.svg", "Обсидиан"),
    ("/opt/spore/wallpapers/official/04-nebula.svg", "Небула"),
    ("/opt/spore/wallpapers/official/05-amber.svg", "Янтарь"),
]
CLOCK_STYLES = [
    ("bold", tr("Жирный"), "IBM Plex Sans", cairo.FONT_WEIGHT_BOLD),
    ("light", tr("Тонкий"), "Inter", cairo.FONT_WEIGHT_NORMAL),
    ("round", tr("Округлый"), "Cantarell", cairo.FONT_WEIGHT_BOLD),
    ("serif", tr("Классика"), "Liberation Serif", cairo.FONT_WEIGHT_BOLD),
]
DEFAULT_LOCK_CFG = {"wallpaper_mode": "sync", "custom_wallpaper": "/opt/spore/wallpapers/wallpaper.svg", "clock_style": "bold"}

def get_lock_cfg():
    cfg = dict(DEFAULT_LOCK_CFG)
    if os.path.exists(LOCK_CFG_PATH):
        try: cfg.update(json.load(open(LOCK_CFG_PATH, encoding="utf-8")))
        except Exception: pass
    return cfg

def save_lock_cfg(cfg):
    os.makedirs(os.path.dirname(LOCK_CFG_PATH), exist_ok=True)
    json.dump(cfg, open(LOCK_CFG_PATH, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

_COVER_CACHE = {}
def _get_cover(path, tw, th):
    key = (path, tw, th)
    if key not in _COVER_CACHE and path and os.path.exists(path):
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file(path)
            sw, sh = pb.get_width(), pb.get_height()
            sc = max(tw / float(sw), th / float(sh))
            nw, nh = max(tw, int(round(sw * sc))), max(th, int(round(sh * sc)))
            s = pb.scale_simple(nw, nh, GdkPixbuf.InterpType.BILINEAR)
            _COVER_CACHE[key] = s.new_subpixbuf(max(0, (nw - tw)//2), max(0, (nh - th)//2), tw, th)
        except Exception: _COVER_CACHE[key] = None
    return _COVER_CACHE.get(key)

def _rrect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x+w-r, y+r, r, -math.pi/2, 0); cr.arc(x+w-r, y+h-r, r, 0, math.pi/2)
    cr.arc(x+r, y+h-r, r, math.pi/2, math.pi); cr.arc(x+r, y+r, r, math.pi, 3*math.pi/2)
    cr.close_path()

def _save_square_avatar(src_path):
    os.makedirs(os.path.dirname(AVATAR_PATH), exist_ok=True)
    try:
        from PIL import Image
        im = Image.open(src_path).convert("RGBA")
        w, h = im.size; side = min(w, h)
        im = im.crop(((w - side)//2, (h - side)//2, (w + side)//2, (h + side)//2)).resize((256, 256), Image.Resampling.LANCZOS)
        im.save(AVATAR_PATH, "PNG")
    except Exception:
        pb = _get_cover(src_path, 256, 256)
        if pb: pb.savev(AVATAR_PATH, "png", [], [])
    try:
        if os.path.lexists(FACE_PATH) and os.path.islink(FACE_PATH): os.unlink(FACE_PATH)
        if not os.path.exists(FACE_PATH): os.symlink(AVATAR_PATH, FACE_PATH)
    except Exception: pass

def _clear_avatar():
    for p in (AVATAR_PATH, FACE_PATH):
        try:
            if os.path.lexists(p): os.unlink(p)
        except Exception: pass

def build_lockscreen_page():
    username = getpass.getuser(); saved = get_lock_cfg(); draft = dict(saved); ui_st = {"lock": False}
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    box.set_margin_top(24); box.set_margin_bottom(28); box.set_margin_start(32); box.set_margin_end(32)
    hdr = Gtk.Label(label=tr("Экран блокировки")); hdr.set_xalign(0.0); hdr.get_style_context().add_class("page-title")
    box.pack_start(hdr, False, False, 0)

    def _eff_wall():
        cp = draft.get("custom_wallpaper", "")
        return cp if (draft.get("wallpaper_mode") == "custom" and cp and os.path.exists(cp)) else (get_current_wallpaper() or OFFICIAL_WALLS[0][0])

    def _acc_rgb():
        ah = get_theme().get("accent", "#62af85").lstrip("#")
        return tuple(int(ah[i:i+2], 16)/255.0 for i in (0, 2, 4)) if len(ah) == 6 else (0.4, 0.7, 0.5)

    prev_outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); prev_outer.get_style_context().add_class("prev-outer")
    da = Gtk.DrawingArea(); da.set_size_request(-1, 132)
    def _draw_prev(w, cr):
        W, H = w.get_allocation().width, w.get_allocation().height
        if W <= 10: return
        cr.set_antialias(cairo.ANTIALIAS_BEST); _rrect(cr, 0, 0, W, H, 8); cr.clip()
        pb = _get_cover(_eff_wall(), W, H)
        if pb: Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0); cr.paint()
        else: cr.set_source_rgb(0.06, 0.07, 0.09); cr.paint()
        grad = cairo.LinearGradient(0, H, W * 0.55, H * 0.25)
        grad.add_color_stop_rgba(0, 0.02, 0.03, 0.04, 0.72); grad.add_color_stop_rgba(1, 0.02, 0.03, 0.04, 0.12)
        cr.set_source(grad); cr.paint()
        st_map = {k: (fam, w) for k, _, fam, w in CLOCK_STYLES}
        cfam, cw = st_map.get(draft.get("clock_style", "bold"), ("IBM Plex Sans", cairo.FONT_WEIGHT_BOLD))
        by = H - 22
        cr.select_font_face(cfam, cairo.FONT_SLANT_NORMAL, cw); cr.set_font_size(33)
        cr.set_source_rgba(1, 1, 1, 0.96); cr.move_to(22, by - 16); cr.show_text("14:20")
        cr.select_font_face(cfam, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); cr.set_font_size(11.5)
        cr.set_source_rgba(1, 1, 1, 0.85); cr.move_to(23, by + 2); cr.show_text("Суббота, 5 декабря")
        cx, cy, rad = W - 110, H / 2.0 - 14, 21.0
        cr.save(); cr.arc(cx, cy, rad, 0, 2 * math.pi); cr.clip()
        ava_f = next((p for p in (AVATAR_PATH, FACE_PATH) if os.path.isfile(p)), None)
        apb = _get_cover(ava_f, int(rad*2), int(rad*2)) if ava_f else None
        if apb: Gdk.cairo_set_source_pixbuf(cr, apb, cx - rad, cy - rad); cr.paint()
        else:
            cr.set_source_rgba(1, 1, 1, 0.18); cr.paint()
            ini = (username[:2] if len(username) >= 2 else username[:1]).upper()
            cr.select_font_face("IBM Plex Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(13)
            ext = cr.text_extents(ini); cr.set_source_rgba(1, 1, 1, 0.92)
            cr.move_to(cx - (ext.width/2 + ext.x_bearing), cy - (ext.height/2 + ext.y_bearing)); cr.show_text(ini)
        cr.restore(); cr.set_source_rgba(1, 1, 1, 0.35); cr.set_line_width(1.2); cr.arc(cx, cy, rad, 0, 2*math.pi); cr.stroke()
        cr.select_font_face("IBM Plex Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(11)
        uext = cr.text_extents(username); cr.set_source_rgba(1, 1, 1, 0.95); cr.move_to(cx - uext.width/2.0, cy + rad + 15); cr.show_text(username)
        _rrect(cr, cx - 54, cy + rad + 23, 108, 16, 5); cr.set_source_rgba(1, 1, 1, 0.18); cr.fill()
        cr.reset_clip(); _rrect(cr, 1, 1, W - 2, H - 2, 8); cr.set_source_rgba(1, 1, 1, 0.16); cr.set_line_width(1.2); cr.stroke()
    da.connect("draw", _draw_prev); prev_outer.pack_start(da, True, True, 0); box.pack_start(prev_outer, False, False, 0)

    ava_ctrl = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    ava_pick_b = Gtk.Button(label=tr("Выбрать фото...")); ava_pick_b.get_style_context().add_class("seg-btn")
    ava_rst_b = Gtk.Button(label=tr("Сбросить")); ava_rst_b.get_style_context().add_class("seg-btn")
    ava_ctrl.pack_start(ava_pick_b, False, False, 0); ava_ctrl.pack_start(ava_rst_b, False, False, 0)
    ava_da = Gtk.DrawingArea(); ava_da.set_size_request(40, 40)
    def _draw_ava(w, cr):
        cr.set_antialias(cairo.ANTIALIAS_BEST); cx, cy, r = 20.0, 20.0, 18.0
        cr.save(); cr.arc(cx, cy, r, 0, 2*math.pi); cr.clip()
        ava_f = next((p for p in (AVATAR_PATH, FACE_PATH) if os.path.isfile(p)), None)
        apb = _get_cover(ava_f, 36, 36) if ava_f else None
        if apb: Gdk.cairo_set_source_pixbuf(cr, apb, 2, 2); cr.paint()
        else:
            cr.set_source_rgba(1, 1, 1, 0.12); cr.paint()
            ini = (username[:2] if len(username) >= 2 else username[:1]).upper()
            cr.select_font_face("IBM Plex Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(12)
            ext = cr.text_extents(ini); cr.set_source_rgba(1, 1, 1, 0.9)
            cr.move_to(cx - (ext.width/2 + ext.x_bearing), cy - (ext.height/2 + ext.y_bearing)); cr.show_text(ini)
        cr.restore(); cr.set_source_rgba(1, 1, 1, 0.25); cr.set_line_width(1.0); cr.arc(cx, cy, r, 0, 2*math.pi); cr.stroke()
    ava_da.connect("draw", _draw_ava)

    def _pick_file(title, on_ok):
        dlg = Gtk.FileChooserDialog(title=title, transient_for=box.get_toplevel(), action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons(tr("Отмена"), Gtk.ResponseType.CANCEL, "Выбрать", Gtk.ResponseType.OK)
        flt = Gtk.FileFilter(); flt.set_name("Изображения"); flt.add_mime_type("image/*"); dlg.add_filter(flt)
        dlg.set_current_folder(os.path.expanduser("~/"))
        if dlg.run() == Gtk.ResponseType.OK and dlg.get_filename() and os.path.isfile(dlg.get_filename()):
            on_ok(dlg.get_filename())
        dlg.destroy()

    ava_pick_b.connect("clicked", lambda *a: _pick_file("Фото профиля", lambda fn: (_save_square_avatar(fn), _COVER_CACHE.clear(), sync_ui())))
    ava_rst_b.connect("clicked", lambda *a: (_clear_avatar(), _COVER_CACHE.clear(), sync_ui()))
    box.pack_start(make_group([make_row(tr("Аватар профиля"), tr("Отображается в центре экрана при вводе пароля"), ava_ctrl, lead=ava_da)]), False, False, 0)

    mode_seg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6); mode_seg.get_style_context().add_class("seg-wrap")
    mode_btns = {}
    for mk, ml in [("sync", tr("Как на рабочем столе")), ("custom", tr("Свои обои"))]:
        b = Gtk.Button(label=ml); b.get_style_context().add_class("seg-btn")
        b.connect("clicked", lambda w, k=mk: (draft.update({"wallpaper_mode": k}), sync_ui()) if not ui_st["lock"] else None)
        mode_btns[mk] = b; mode_seg.pack_start(b, False, False, 0)

    wall_pick_b = Gtk.Button(label=tr("Выбрать файл...")); wall_pick_b.get_style_context().add_class("seg-btn")
    wall_pick_b.connect("clicked", lambda *a: _pick_file("Обои блокировки", lambda fn: (draft.update({"wallpaper_mode": "custom", "custom_wallpaper": fn}), sync_ui())))
    wall_card = make_group([
        make_row(tr("Фон экрана блокировки"), tr("Использовать обои рабочего стола или задать отдельные"), mode_seg),
        make_row(tr("Изображение для блокировки"), tr("Выберите любое фото или картинку с диска"), wall_pick_b),
    ])
    thumbs_flow = Gtk.FlowBox(); thumbs_flow.set_selection_mode(Gtk.SelectionMode.NONE); thumbs_flow.set_homogeneous(False)
    thumbs_flow.set_column_spacing(8); thumbs_flow.set_row_spacing(8); thumbs_flow.set_margin_top(10); thumbs_flow.set_margin_bottom(12); thumbs_flow.set_margin_start(16); thumbs_flow.set_margin_end(16)
    sep_w = Gtk.Box(); sep_w.get_style_context().add_class("grp-sep"); wall_card.pack_start(sep_w, False, False, 0); wall_card.pack_start(thumbs_flow, False, False, 0)
    box.pack_start(wall_card, False, False, 0)

    def _render_thumbs():
        for c in thumbs_flow.get_children(): thumbs_flow.remove(c)
        pool = list(OFFICIAL_WALLS) + [(u, os.path.basename(u)) for u in get_wall_cfg().get("user_walls", []) if isinstance(u, str) and os.path.exists(u)]
        cp = draft.get("custom_wallpaper", "")
        if cp and os.path.exists(cp) and all(x[0] != cp for x in pool): pool.append((cp, os.path.basename(cp)))
        for p, title in pool:
            if not os.path.exists(p): continue
            eb = Gtk.EventBox(); eb.set_visible_window(True); eb.set_size_request(92, 54); eb.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            eb.connect("button-press-event", lambda w, ev, path=p: (draft.update({"wallpaper_mode": "custom", "custom_wallpaper": path}), sync_ui(), True)[2] if ev.button == 1 else False)
            tda = Gtk.DrawingArea(); tda.set_size_request(92, 54)
            def _dth(w, cr, path=p):
                cr.set_antialias(cairo.ANTIALIAS_BEST); _rrect(cr, 0, 0, 92, 54, 5); cr.clip()
                pb = _get_cover(path, 92, 54)
                if pb: Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0); cr.paint()
                cr.reset_clip(); sel = (draft.get("wallpaper_mode") == "custom" and draft.get("custom_wallpaper") == path)
                _rrect(cr, 1, 1, 90, 52, 5); cr.set_source_rgb(*_acc_rgb()) if sel else cr.set_source_rgba(1, 1, 1, 0.15)
                cr.set_line_width(2.2 if sel else 1.0); cr.stroke()
            tda.connect("draw", _dth); eb.add(tda); eb.set_tooltip_text(title); thumbs_flow.add(eb)
        thumbs_flow.show_all()

    clk_seg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6); clk_seg.get_style_context().add_class("seg-wrap")
    clk_btns = {}
    for ck, cl, _, _ in CLOCK_STYLES:
        b = Gtk.Button(label=cl); b.get_style_context().add_class("seg-btn")
        b.connect("clicked", lambda w, k=ck: (draft.update({"clock_style": k}), sync_ui()) if not ui_st["lock"] else None)
        clk_btns[ck] = b; clk_seg.pack_start(b, False, False, 0)
    box.pack_start(make_group([make_row(tr("Стиль шрифта времени и даты"), tr("Начертание часов и даты на экране ожидания (как в macOS)"), clk_seg)]), False, False, 0)

    def sync_ui():
        ui_st["lock"] = True
        try:
            da.queue_draw(); ava_da.queue_draw()
            has_ava = any(os.path.isfile(p) for p in (AVATAR_PATH, FACE_PATH))
            ava_rst_b.set_sensitive(has_ava)
            avsc = ava_rst_b.get_style_context(); avsc.remove_class("wm-locked") if has_ava else avsc.add_class("wm-locked")
            cs = draft.get("clock_style", "bold")
            for k, b in clk_btns.items():
                sc = b.get_style_context(); sc.add_class("seg-active") if k == cs else sc.remove_class("seg-active")
            wm = draft.get("wallpaper_mode", "sync")
            for k, b in mode_btns.items():
                sc = b.get_style_context(); sc.add_class("seg-active") if k == wm else sc.remove_class("seg-active")
            is_c = (wm == "custom")
            wall_pick_b.set_sensitive(is_c); sep_w.set_visible(is_c); thumbs_flow.set_visible(is_c)
            if is_c: _render_thumbs()
            dirty = (draft != saved); rst.set_sensitive(dirty); app.set_sensitive(dirty)
            for b in (rst, app):
                sc = b.get_style_context(); sc.remove_class("wm-locked") if dirty else sc.add_class("wm-locked")
        finally: ui_st["lock"] = False

    act = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10); act.set_halign(Gtk.Align.END)
    st_lbl = Gtk.Label(label=""); st_lbl.get_style_context().add_class("row-desc")
    test_b = Gtk.Button(label=tr("Проверить экран (8с)")); test_b.get_style_context().add_class("seg-btn")
    test_b.connect("clicked", lambda *a: (save_lock_cfg(draft), saved.clear(), saved.update(draft), sync_ui(), subprocess.Popen(["python3", "/opt/spore/lock/spore-lock.py", "--test", "8"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)))
    rst = Gtk.Button(label=tr("Сбросить")); rst.get_style_context().add_class("seg-btn")
    rst.connect("clicked", lambda *a: (draft.clear(), draft.update(saved), sync_ui()))
    app = Gtk.Button(label=tr("Применить")); app.get_style_context().add_class("seg-btn"); app.get_style_context().add_class("seg-active")
    app.connect("clicked", lambda *a: (saved.clear(), saved.update(draft), save_lock_cfg(saved), sync_ui(), st_lbl.set_text("✓ Сохранено"), GLib.timeout_add(2500, lambda: (st_lbl.set_text(""), False)[1])))
    act.pack_start(st_lbl, False, False, 0); act.pack_start(test_b, False, False, 0); act.pack_start(rst, False, False, 0); act.pack_start(app, False, False, 0)
    box.pack_start(act, False, False, 0); sync_ui(); return box
