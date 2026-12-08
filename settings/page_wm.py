#!/usr/bin/env python3
import sys as _sys; _sys.path.insert(0, "/opt/spore") if "/opt/spore" not in _sys.path else None; from spore_i18n import tr
import gi, cairo
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk
from page_bar import make_group, make_row
from wm_theme_engine import (
    load_wm_cfg, apply_wm_theme,
    _hex_to_rgb, resolve_icon_rgb, draw_glyph
)

def make_seg(options, current, on_pick, expand=False):
    wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    wrap.get_style_context().add_class("seg-wrap")
    btns = {}
    def sync(val):
        for k, b in btns.items():
            sc = b.get_style_context()
            sc.add_class("seg-active") if k == val else sc.remove_class("seg-active")
    for k, label in options:
        b = Gtk.Button(label=label); b.get_style_context().add_class("seg-btn")
        b.connect("clicked", lambda w, key=k: (sync(key), on_pick(key)))
        btns[k] = b
        wrap.pack_start(b, expand, expand, 0)
    sync(current); wrap.sync_val = sync
    return wrap

def build_wm_page():
    saved = load_wm_cfg()
    if saved.get("preset") not in ("standard", "custom"):
        saved["preset"] = "standard"
    draft = dict(saved)
    state = {"lock": False}

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    box.set_margin_top(24); box.set_margin_bottom(28); box.set_margin_start(32); box.set_margin_end(32)

    hdr = Gtk.Label(label=tr("Окна")); hdr.set_xalign(0.0); hdr.get_style_context().add_class("page-title")
    box.pack_start(hdr, False, False, 0)

    prev_outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    prev_outer.get_style_context().add_class("prev-outer")
    da = Gtk.DrawingArea(); da.set_size_request(-1, 92)

    def draw_prev(w, cr):
        W, H = w.get_allocation().width, w.get_allocation().height
        cr.set_antialias(cairo.ANTIALIAS_BEST)
        cr.set_source_rgb(0.09, 0.10, 0.12); cr.rectangle(0, 0, W, H); cr.fill()
        tb_h = 32
        cr.set_source_rgb(0.17, 0.17, 0.18); cr.rectangle(0, 0, W, tb_h); cr.fill()
        pos = draft.get("btn_pos", "right")
        order = [("close", draft["close_color"]), ("hide", draft["hide_color"]), ("maximize", draft["max_color"])] if pos == "left" else [("hide", draft["hide_color"]), ("maximize", draft["max_color"]), ("close", draft["close_color"])]
        sx = 18 if pos == "left" else (W - 62)
        for i, (k, col) in enumerate(order):
            cx, cy = sx + i * 22, tb_h / 2.0
            cr.set_source_rgb(*_hex_to_rgb(col)); cr.arc(cx, cy, 6.2, 0, 6.2831853); cr.fill()
            if draft.get("show_icons", False):
                draw_glyph(cr, k, cx, cy, resolve_icon_rgb(draft, col))
        cr.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(12.5)
        ext = cr.text_extents(tr("Окно SPORE OS"))
        al = draft.get("title_align", "left")
        tx = (W - ext.width) / 2.0 if al == "center" else ((W - 92 - ext.width if pos == "right" else W - 16 - ext.width) if al == "right" else (88 if pos == "left" else 16))
        cr.set_source_rgb(0.85, 0.87, 0.90); cr.move_to(tx, tb_h / 2.0 + ext.height / 2.0 - 1); cr.show_text(tr("Окно SPORE OS"))

    da.connect("draw", draw_prev)
    prev_outer.pack_start(da, True, True, 0); box.pack_start(prev_outer, False, False, 0)

    c_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    def set_rgba(b, h): r = Gdk.RGBA(); r.parse(h); b.set_rgba(r)

    def sync_ui():
        state["lock"] = True
        try:
            da.queue_draw()
            p = draft.get("preset", "standard")
            p_seg.sync_val(p)
            pos_seg.sync_val(draft.get("btn_pos", "right"))
            al_seg.sync_val(draft.get("title_align", "left"))
            ico_sw.set_active(bool(draft.get("show_icons", False)))
            im_cb.set_active_id(draft.get("icon_mode", "auto"))
            ic_btn.set_sensitive(p == "custom" and draft.get("icon_mode", "auto") == "custom")
            set_rgba(ic_btn, draft.get("icon_custom", "#111317"))
            set_rgba(b_cl, draft["close_color"]); set_rgba(b_hd, draft["hide_color"]); set_rgba(b_mx, draft["max_color"])
            c_box.set_sensitive(p == "custom")
            sc = c_box.get_style_context()
            sc.add_class("wm-locked") if p != "custom" else sc.remove_class("wm-locked")

            dirty = (draft != saved)
            rst.set_sensitive(dirty)
            rsc = rst.get_style_context()
            rsc.remove_class("wm-locked") if dirty else rsc.add_class("wm-locked")
        finally:
            state["lock"] = False

    def on_preset(p):
        if state["lock"]: return
        draft["preset"] = p
        if p == "standard":
            draft.update({
                "btn_pos": "right", "title_align": "left",
                "show_icons": False, "icon_mode": "auto",
                "close_color": "#ff5f57", "hide_color": "#febc2e", "max_color": "#28c840"
            })
        sync_ui()

    p_seg = make_seg([("standard", tr("Стандарт")), ("custom", tr("Свой стиль"))], draft.get("preset", "standard"), on_preset, expand=True)
    p_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    p_card.get_style_context().add_class("grp-card")
    p_seg.set_margin_top(8); p_seg.set_margin_bottom(8); p_seg.set_margin_start(8); p_seg.set_margin_end(8)
    p_card.pack_start(p_seg, True, True, 0)
    box.pack_start(p_card, False, False, 0)

    def patch(d):
        if state["lock"] or draft.get("preset") != "custom": return
        draft.update(d)
        sync_ui()

    pos_seg = make_seg([("left", tr("Слева")), ("right", tr("Справа"))], draft["btn_pos"], lambda v: patch({"btn_pos": v}))
    al_seg = make_seg([("left", tr("Слева")), ("center", tr("По центру")), ("right", tr("Справа"))], draft["title_align"], lambda v: patch({"title_align": v}))
    ico_sw = Gtk.Switch(); ico_sw.connect("state-set", lambda s, st: (patch({"show_icons": st}), False)[1])

    im_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    im_cb = Gtk.ComboBoxText()
    for k, l in [("auto", tr("Авто (контраст)")), ("accent", "В цвет обоев"), ("custom", tr("Свой цвет"))]: im_cb.append(k, l)
    ic_btn = Gtk.ColorButton()
    im_cb.connect("changed", lambda c: patch({"icon_mode": c.get_active_id()}))
    ic_btn.connect("color-set", lambda cb: patch({"icon_custom": f"#{int(cb.get_rgba().red*255):02x}{int(cb.get_rgba().green*255):02x}{int(cb.get_rgba().blue*255):02x}"}))
    im_box.pack_start(im_cb, False, False, 0); im_box.pack_start(ic_btn, False, False, 0)

    c_box.pack_start(make_group([
        make_row(tr("Расположение кнопок"), tr("Перенести управление окном влево или вправо"), pos_seg),
        make_row(tr("Выравнивание заголовка"), tr("Положение названия окна в верхней полосе"), al_seg),
        make_row(tr("Символы в покое"), tr("Если выключено — значки видны только при наведении"), ico_sw),
        make_row(tr("Цвет символов"), tr("Контрастный автоподбор, акцент обоев или свой цвет"), im_box),
    ]), False, False, 0)

    def mk_pick(k):
        b = Gtk.ColorButton()
        b.connect("color-set", lambda cb: patch({k: f"#{int(cb.get_rgba().red*255):02x}{int(cb.get_rgba().green*255):02x}{int(cb.get_rgba().blue*255):02x}"}))
        return b

    b_cl, b_hd, b_mx = mk_pick("close_color"), mk_pick("hide_color"), mk_pick("max_color")
    c_box.pack_start(make_group([
        make_row(tr("Кнопка закрытия"), tr("Цвет кружка закрытия окна"), b_cl),
        make_row(tr("Кнопка сворачивания"), tr("Цвет кружка сворачивания в панель"), b_hd),
        make_row(tr("Кнопка расширения"), tr("Цвет кружка разворачивания на весь экран"), b_mx),
    ]), False, False, 0)
    box.pack_start(c_box, False, False, 0)

    act = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10); act.set_halign(Gtk.Align.END)
    rst = Gtk.Button(label=tr("Сбросить")); rst.get_style_context().add_class("seg-btn")
    rst.connect("clicked", lambda *a: (draft.clear(), draft.update(saved), sync_ui()))
    app = Gtk.Button(label=tr("Применить")); app.get_style_context().add_class("seg-btn"); app.get_style_context().add_class("seg-active")
    app.connect("clicked", lambda *a: (saved.clear(), saved.update(draft), apply_wm_theme(saved), sync_ui()))
    act.pack_start(rst, False, False, 0); act.pack_start(app, False, False, 0)
    box.pack_start(act, False, False, 0)

    sync_ui()
    return box
