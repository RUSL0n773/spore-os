#!/usr/bin/env python3
import os, json, math, gi, cairo
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf, Gio
from bar_core import get_theme, get_current_wallpaper
from settings_core import get_app_cfg, apply_profile
from page_bar import make_row, make_group
import sys as _sys; _sys.path.insert(0, "/opt/spore") if "/opt/spore" not in _sys.path else None; from spore_i18n import tr, apply_system_locale; apply_system_locale()

THEMES_DIR = "/opt/spore/themes"
USER_PAL_PATH = os.path.expanduser("~/.config/spore/user_palettes.json")
CURSOR_DIR = "/opt/spore/full cursor"
CURSOR_SVGS = [
    os.path.join(CURSOR_DIR, "cursor", "cursor.svg"),
    os.path.join(CURSOR_DIR, "pointer", "pointer.svg"),
    os.path.join(CURSOR_DIR, "text", "text.svg"),
    os.path.join(CURSOR_DIR, "grab", "grab.svg"),
]
FALLBACK_PRESETS = [
    ("void-green", "Void Green", "#478061"),
    ("spore-lime", "Spore Lime", "#84cc16"),
    ("blue", "Ocean Blue", "#7aa2f7"),
    ("orange", "Sunset Orange", "#f97316"),
    ("purple", "Deep Purple", "#a855f7"),
]

def _load_user_palettes():
    if os.path.exists(USER_PAL_PATH):
        try:
            d = json.load(open(USER_PAL_PATH, encoding="utf-8"))
            if isinstance(d, list): return d
        except Exception: pass
    return []

def _save_user_palettes(lst):
    os.makedirs(os.path.dirname(USER_PAL_PATH), exist_ok=True)
    json.dump(lst, open(USER_PAL_PATH, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

_CUR_PB_CACHE = {}
def _get_cursor_pb(path, color_hex, size=34):
    key = (path, color_hex.lower(), size)
    if key not in _CUR_PB_CACHE and os.path.exists(path):
        try:
            raw = open(path, encoding="utf-8").read().replace("#ffffff", color_hex).replace("#FFFFFF", color_hex)
            st = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(raw.encode("utf-8")))
            _CUR_PB_CACHE[key] = GdkPixbuf.Pixbuf.new_from_stream_at_scale(st, size, size, True, None)
        except Exception: _CUR_PB_CACHE[key] = None
    return _CUR_PB_CACHE.get(key)

def _load_presets():
    res, order = [], ["void-green", "spore-lime", "blue", "orange", "purple"]
    if os.path.isdir(THEMES_DIR):
        files = sorted([f[:-5] for f in os.listdir(THEMES_DIR) if f.endswith(".json")], key=lambda x: (order.index(x) if x in order else 99, x))
        for pid in files:
            try:
                data = json.load(open(os.path.join(THEMES_DIR, f"{pid}.json"), encoding="utf-8"))
                res.append((pid, data.get("name", pid.replace("-", " ").title()), data.get("accent", "#62af85")))
            except Exception: pass
    return res or FALLBACK_PRESETS

def _hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4)) if len(h) == 6 else (0.4, 0.7, 0.5)

def _rrect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x+w-r, y+r, r, -math.pi/2, 0); cr.arc(x+w-r, y+h-r, r, 0, math.pi/2)
    cr.arc(x+r, y+h-r, r, math.pi/2, math.pi); cr.arc(x+r, y+r, r, math.pi, 3*math.pi/2)
    cr.close_path()

def _make_shimmer_chip(title, c1_hex, c2_hex, selected, on_click, on_del=None):
    wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
    btn = Gtk.Button(); btn.get_style_context().add_class("seg-btn")
    if selected: btn.get_style_context().add_class("seg-active")
    hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    orb = Gtk.DrawingArea(); orb.set_size_request(24, 16)
    def _draw_orb(w, cr, h1=c1_hex, h2=c2_hex):
        cr.set_antialias(cairo.ANTIALIAS_BEST); _rrect(cr, 0, 1, 24, 14, 7); cr.clip()
        r1, g1, b1 = _hex_rgb(h1); r2, g2, b2 = _hex_rgb(h2)
        pat = cairo.LinearGradient(0, 0, 24, 16)
        pat.add_color_stop_rgb(0.0, min(1.0, r1*1.25), min(1.0, g1*1.25), min(1.0, b1*1.25))
        pat.add_color_stop_rgb(0.55, r1, g1, b1); pat.add_color_stop_rgb(1.0, r2*0.85, g2*0.85, b2*0.85)
        cr.set_source(pat); cr.paint()
    orb.connect("draw", _draw_orb)
    hb.pack_start(orb, False, False, 0); hb.pack_start(Gtk.Label(label=title), False, False, 0)
    btn.add(hb); btn.connect("clicked", lambda *a: on_click()); wrap.pack_start(btn, False, False, 0)
    if on_del:
        db = Gtk.Button(label="✕"); db.get_style_context().add_class("seg-btn"); db.get_style_context().add_class("tray-mini")
        db.connect("clicked", lambda *a: on_del()); wrap.pack_start(db, False, False, 0)
    return wrap

def build_look_page(on_theme_change):
    presets = _load_presets(); pmap = {p[0]: p[2] for p in presets}; user_pals = _load_user_palettes()
    def _clone(c):
        return {
            "profile_mode": c.get("profile_mode", "standard"), "preset": c.get("preset", presets[0][0]),
            "folder_color": c.get("folder_color", "#478061"), "icon_theme": c.get("icon_theme", "spore"),
            "cursor_theme": c.get("cursor_theme", "spore") if c.get("cursor_theme") != "VoidCustom" else "spore",
            "cursor_color": c.get("cursor_color", "#ef4444"),
        }
    saved = _clone(get_app_cfg()); draft = _clone(saved); st = {"lock": False}
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    box.set_margin_top(24); box.set_margin_bottom(28); box.set_margin_start(32); box.set_margin_end(32)
    hdr = Gtk.Label(label=tr("Оформление")); hdr.set_xalign(0.0); hdr.get_style_context().add_class("page-title")
    box.pack_start(hdr, False, False, 0)

    def _active_colors():
        m = draft["profile_mode"]; auto_acc = get_theme().get("accent", "#62af85")
        if m == "standard": return auto_acc, "#ffffff"
        if m == "preset": c = pmap.get(draft["preset"], "#478061"); return c, c
        return draft["folder_color"], (draft["cursor_color"] if draft["cursor_theme"] == "spore" else "#ffffff")

    seg_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); seg_card.get_style_context().add_class("grp-card")
    seg_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6); seg_box.get_style_context().add_class("seg-wrap")
    seg_box.set_margin_top(8); seg_box.set_margin_bottom(8); seg_box.set_margin_start(8); seg_box.set_margin_end(8)
    seg_btns = {}
    for mid, mtitle in [("standard", tr("Единый стандарт")), ("preset", tr("Готовые палитры")), ("custom", tr("Своя сборка"))]:
        b = Gtk.Button(label=mtitle); b.get_style_context().add_class("seg-btn")
        b.connect("clicked", lambda w, m=mid: (draft.update({"profile_mode": m}), sync_ui()) if not st["lock"] else None)
        seg_btns[mid] = b; seg_box.pack_start(b, True, True, 0)
    seg_card.pack_start(seg_box, True, True, 0); box.pack_start(seg_card, False, False, 0)

    std_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14); std_card.get_style_context().add_class("grp-card")
    std_inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
    std_inner.set_margin_top(12); std_inner.set_margin_bottom(12); std_inner.set_margin_start(14); std_inner.set_margin_end(14)
    w_thumb = Gtk.DrawingArea(); w_thumb.set_size_request(96, 56)
    def _draw_wthumb(w, cr):
        cr.set_antialias(cairo.ANTIALIAS_BEST); _rrect(cr, 0, 0, 96, 56, 6); cr.clip()
        wp = get_current_wallpaper()
        if wp and os.path.exists(wp):
            try: Gdk.cairo_set_source_pixbuf(cr, GdkPixbuf.Pixbuf.new_from_file_at_scale(wp, 96, 56, False), 0, 0); cr.paint()
            except Exception: cr.set_source_rgb(0.10, 0.11, 0.14); cr.paint()
        else: cr.set_source_rgb(0.10, 0.11, 0.14); cr.paint()
        cr.reset_clip(); _rrect(cr, 1, 1, 94, 54, 6); cr.set_source_rgb(*_hex_rgb(get_theme().get("accent", "#62af85"))); cr.set_line_width(2.0); cr.stroke()
    w_thumb.connect("draw", _draw_wthumb)
    std_txt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); std_txt.set_valign(Gtk.Align.CENTER)
    st_t1 = Gtk.Label(label=tr("Палитра синхронизирована с рабочим столом")); st_t1.set_xalign(0.0); st_t1.get_style_context().add_class("row-title")
    st_t2 = Gtk.Label(label=tr("Акцент берётся от текущих обоев, а курсор возвращается в классический белый")); st_t2.set_xalign(0.0); st_t2.get_style_context().add_class("row-desc")
    std_txt.pack_start(st_t1, False, False, 0); std_txt.pack_start(st_t2, False, False, 0)
    std_inner.pack_start(w_thumb, False, False, 0); std_inner.pack_start(std_txt, True, True, 0)
    mode_stack = Gtk.Stack()
    mode_stack.set_homogeneous(False)
    mode_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
    mode_stack.set_transition_duration(120)
    box.pack_start(mode_stack, False, False, 0)
    std_card.pack_start(std_inner, True, True, 0); mode_stack.add_named(std_card, "standard")

    preset_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); preset_card.get_style_context().add_class("grp-card")
    p_inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    p_inner.set_margin_top(12); p_inner.set_margin_bottom(14); p_inner.set_margin_start(14); p_inner.set_margin_end(14)
    p_lbl = Gtk.Label(label=tr("ОФИЦИАЛЬНЫЕ ПАЛИТРЫ SPORE OS")); p_lbl.set_xalign(0.0); p_lbl.get_style_context().add_class("row-desc")
    preset_flow = Gtk.FlowBox(); preset_flow.set_selection_mode(Gtk.SelectionMode.NONE); preset_flow.set_homogeneous(False); preset_flow.set_column_spacing(10); preset_flow.set_row_spacing(10)
    p_inner.pack_start(p_lbl, False, False, 0); p_inner.pack_start(preset_flow, False, False, 0)
    preset_card.pack_start(p_inner, False, False, 0); mode_stack.add_named(preset_card, "preset")

    custom_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    f_btn = Gtk.ColorButton(); ico_cb = Gtk.ComboBoxText()
    for i_name in ["spore", "Papirus-Dark", "Papirus-Light", "Papirus", "Adwaita"]: ico_cb.append(i_name, i_name)
    cur_cb = Gtk.ComboBoxText()
    for c_name in ["spore", "Adwaita", "breeze"]: cur_cb.append(c_name, c_name)
    c_btn = Gtk.ColorButton()
    custom_box.pack_start(make_group([make_row(tr("Цвет папок и выделения"), tr("Основной акцент папок и элементов интерфейса"), f_btn), make_row(tr("Набор иконок"), tr("Системная тема значков приложений и файлов"), ico_cb)]), False, False, 0)
    custom_box.pack_start(make_group([make_row(tr("Тема курсора"), tr("Указатель мыши в системе"), cur_cb), make_row(tr("Цвет обводки курсора"), tr("Работает при выбранной теме курсора «spore»"), c_btn)]), False, False, 0)

    saved_flow = Gtk.FlowBox(); saved_flow.set_selection_mode(Gtk.SelectionMode.NONE); saved_flow.set_homogeneous(False); saved_flow.set_column_spacing(10); saved_flow.set_row_spacing(10)
    save_pal_btn = Gtk.Button(label=tr("+ Сохранить сборку")); save_pal_btn.get_style_context().add_class("seg-btn"); save_pal_btn.get_style_context().add_class("tray-mini")
    def _on_save_pal(*a):
        dlg = Gtk.Dialog(title="Сохранить сборку", transient_for=box.get_toplevel(), flags=0); dlg.add_buttons(tr("Отмена"), Gtk.ResponseType.CANCEL, tr("Сохранить"), Gtk.ResponseType.OK)
        ca = dlg.get_content_area(); ca.set_spacing(8); ca.set_margin_top(12); ca.set_margin_bottom(12); ca.set_margin_start(14); ca.set_margin_end(14)
        ent = Gtk.Entry(); ent.set_placeholder_text("Название сборки"); ca.pack_start(Gtk.Label(label="Введите название вашей сборки:"), False, False, 0); ca.pack_start(ent, False, False, 0); dlg.show_all()
        if dlg.run() == Gtk.ResponseType.OK:
            user_pals.append({"name": ent.get_text().strip() or f"Сборка #{len(user_pals)+1}", "folder_color": draft["folder_color"], "icon_theme": draft["icon_theme"], "cursor_theme": draft["cursor_theme"], "cursor_color": draft["cursor_color"]})
            _save_user_palettes(user_pals)
        dlg.destroy(); sync_ui()
    save_pal_btn.connect("clicked", _on_save_pal)
    saved_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8); sh_lbl = Gtk.Label(label=tr("МОИ СОХРАНЁННЫЕ СБОРКИ")); sh_lbl.set_xalign(0.0); sh_lbl.get_style_context().add_class("row-desc")
    saved_hdr.pack_start(sh_lbl, True, True, 0); saved_hdr.pack_end(save_pal_btn, False, False, 0); custom_box.pack_start(saved_hdr, False, False, 0)
    saved_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); saved_card.get_style_context().add_class("grp-card")
    saved_flow.set_margin_top(12); saved_flow.set_margin_bottom(12); saved_flow.set_margin_start(14); saved_flow.set_margin_end(14)
    saved_card.pack_start(saved_flow, False, False, 0); custom_box.pack_start(saved_card, False, False, 0); mode_stack.add_named(custom_box, "custom")

    sub_p = Gtk.Label(label=tr("ПРЕДПРОСМОТР СТИЛЯ И КУРСОРОВ")); sub_p.set_xalign(0.0); sub_p.get_style_context().add_class("row-desc")
    box.pack_start(sub_p, False, False, 0)
    prev_outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); prev_outer.get_style_context().add_class("prev-outer")
    da = Gtk.DrawingArea(); da.set_size_request(-1, 96)
    def draw_prev(w, cr):
        W, H = w.get_allocation().width, w.get_allocation().height
        if W <= 10: return
        cr.set_antialias(cairo.ANTIALIAS_BEST); acc_h, cur_h = _active_colors(); ar, ag, ab = _hex_rgb(acc_h)
        gap = 12.0; usable = W - gap * 2.0; w1 = usable * 0.34; w2 = usable * 0.30; w3 = usable - w1 - w2
        _rrect(cr, 0, 2, w1, H - 4, 8); cr.set_source_rgb(0.09, 0.10, 0.12); cr.fill()
        _rrect(cr, 12, 12, w1 - 24, 30, 6); cr.set_source_rgba(ar, ag, ab, 0.22); cr.fill()
        _rrect(cr, 12, 12, w1 - 24, 30, 6); cr.set_source_rgba(ar, ag, ab, 0.72); cr.set_line_width(1.2); cr.stroke()
        _rrect(cr, 20, 20, 18, 14, 3); cr.set_source_rgb(ar, ag, ab); cr.fill()
        cr.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(11.5)
        cr.set_source_rgb(0.92, 0.94, 0.96); cr.move_to(46, 31); cr.show_text(tr("Документы"))
        cr.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); cr.set_font_size(10.0)
        cr.set_source_rgb(0.62, 0.66, 0.73)
        cr.move_to(16, 58); cr.show_text(tr("Цвет папок и выделения"))
        cr.move_to(16, 73); cr.show_text(tr("в файлах и приложениях"))
        x2 = w1 + gap; _rrect(cr, x2, 2, w2, H - 4, 8); cr.set_source_rgb(0.09, 0.10, 0.12); cr.fill()
        _rrect(cr, x2 + 16, 16, min(110, w2 - 32), 26, 6); cr.set_source_rgb(ar, ag, ab); cr.fill()
        _rrect(cr, x2 + 16, 54, 42, 20, 10); cr.set_source_rgb(ar, ag, ab); cr.fill()
        cr.set_source_rgb(1, 1, 1); cr.arc(x2 + 48, 64, 7.0, 0, 6.283); cr.fill()
        x3 = x2 + w2 + gap; _rrect(cr, x3, 2, w3, H - 4, 8); cr.set_source_rgb(0.09, 0.10, 0.12); cr.fill()
        step = w3 / float(len(CURSOR_SVGS))
        for idx, cpath in enumerate(CURSOR_SVGS):
            pb = _get_cursor_pb(cpath, cur_h, 34)
            if pb: Gdk.cairo_set_source_pixbuf(cr, pb, x3 + idx * step + (step - pb.get_width()) / 2.0, (H - pb.get_height()) / 2.0); cr.paint()
    da.connect("draw", draw_prev); prev_outer.pack_start(da, True, True, 0); box.pack_start(prev_outer, False, False, 0)

    def _set_rgba(btn, h): r = Gdk.RGBA(); r.parse(h); btn.set_rgba(r)
    def sync_ui():
        st["lock"] = True
        try:
            da.queue_draw(); w_thumb.queue_draw(); m = draft["profile_mode"]
            for k, b in seg_btns.items():
                sc = b.get_style_context(); sc.add_class("seg-active") if k == m else sc.remove_class("seg-active")
            mode_stack.set_visible_child_name(m)
            if m == "preset":
                for c in preset_flow.get_children(): preset_flow.remove(c)
                for pid, pname, phex in presets: preset_flow.add(_make_shimmer_chip(pname, phex, phex, pid == draft["preset"], lambda p=pid: (draft.update({"preset": p}), sync_ui())))
                preset_flow.show_all()
            elif m == "custom":
                _set_rgba(f_btn, draft["folder_color"]); ico_cb.set_active_id(draft["icon_theme"]); cur_cb.set_active_id(draft["cursor_theme"]); _set_rgba(c_btn, draft["cursor_color"]); c_btn.set_sensitive(draft["cursor_theme"] == "spore")
                for c in saved_flow.get_children(): saved_flow.remove(c)
                if not user_pals: hl = Gtk.Label(label="Нет сохранённых сборок"); hl.get_style_context().add_class("row-desc"); saved_flow.add(hl)
                else:
                    for idx, up in enumerate(user_pals):
                        saved_flow.add(_make_shimmer_chip(up["name"], up["folder_color"], up["cursor_color"], draft["folder_color"] == up["folder_color"] and draft["cursor_color"] == up["cursor_color"], lambda item=up: (draft.update({"folder_color": item["folder_color"], "icon_theme": item["icon_theme"], "cursor_theme": item["cursor_theme"], "cursor_color": item["cursor_color"]}), sync_ui()), on_del=lambda i=idx: (user_pals.pop(i), _save_user_palettes(user_pals), sync_ui())))
                saved_flow.show_all()
            dirty = (draft != saved); rst.set_sensitive(dirty); rsc = rst.get_style_context(); rsc.remove_class("wm-locked") if dirty else rsc.add_class("wm-locked"); app.set_sensitive(dirty); asc = app.get_style_context(); asc.remove_class("wm-locked") if dirty else asc.add_class("wm-locked")
        finally: st["lock"] = False

    f_btn.connect("color-set", lambda cb: (draft.update({"folder_color": f"#{int(cb.get_rgba().red*255):02x}{int(cb.get_rgba().green*255):02x}{int(cb.get_rgba().blue*255):02x}"}), sync_ui()) if not st["lock"] else None)
    ico_cb.connect("changed", lambda c: (draft.update({"icon_theme": c.get_active_id()}), sync_ui()) if not st["lock"] else None)
    cur_cb.connect("changed", lambda c: (draft.update({"cursor_theme": c.get_active_id()}), sync_ui()) if not st["lock"] else None)
    c_btn.connect("color-set", lambda cb: (draft.update({"cursor_color": f"#{int(cb.get_rgba().red*255):02x}{int(cb.get_rgba().green*255):02x}{int(cb.get_rgba().blue*255):02x}"}), sync_ui()) if not st["lock"] else None)

    act = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10); act.set_halign(Gtk.Align.END); st_lbl = Gtk.Label(label=""); st_lbl.get_style_context().add_class("row-desc")
    rst = Gtk.Button(label=tr("Сбросить")); rst.get_style_context().add_class("seg-btn"); rst.connect("clicked", lambda *a: (draft.clear(), draft.update(_clone(saved)), sync_ui()))
    app = Gtk.Button(label=tr("Применить")); app.get_style_context().add_class("seg-btn"); app.get_style_context().add_class("seg-active")
    def on_apply(*a):
        app.set_sensitive(False); st_lbl.set_text("Применяем..."); saved.clear(); saved.update(_clone(draft))
        def _do(): apply_profile(saved); on_theme_change(); sync_ui(); app.set_sensitive(True); st_lbl.set_text("✓ Применено"); GLib.timeout_add(2500, lambda: (st_lbl.set_text(""), False)[1]); return False
        GLib.idle_add(_do)
    app.connect("clicked", on_apply); act.pack_start(st_lbl, False, False, 0); act.pack_start(rst, False, False, 0); act.pack_start(app, False, False, 0); box.pack_start(act, False, False, 0)
    sync_ui(); return box
