#!/usr/bin/env python3
import os, math, json, gi, cairo
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib
from settings_core import get_bar_cfg, save_bar_cfg
from bar_core import get_theme
import sys as _sys; _sys.path.insert(0, "/opt/spore") if "/opt/spore" not in _sys.path else None; from spore_i18n import tr, apply_system_locale; apply_system_locale()

ICONS_DIR = "/opt/spore/viget/icons"
TRAY_SVG = {
    "bt":   os.path.join(ICONS_DIR, "bt-on.svg"),
    "vol":  os.path.join(ICONS_DIR, "vol-high.svg"),
    "wifi": os.path.join(ICONS_DIR, "wifi-full.svg"),
    "bat":  "/tmp/spore-bat.svg",
    "ram":  "/tmp/spore-ram.svg",
    "kbd":  "/opt/spore/icons/start/search.svg",
}

WIDGET_META = {
    "bt":   ("Bluetooth", tr("Значок и статус беспроводных устройств"), "On"),
    "vol":  (tr("Громкость"), tr("Регулятор звука и уровень в процентах"), "65%"),
    "wifi": (tr("Сеть Wi-Fi"), tr("Индикатор сигнала и название сети"), "5G"),
    "bat":  (tr("Батарея"), tr("Уровень заряда аккумулятора"), "84%"),
    "ram":  (tr("Оперативная память"), tr("Уровень и объём занятого ОЗУ"), "4.2G"),
}


WIDGET_META["kbd"] = (tr("Раскладка"), tr("Текущий язык ввода и переключение по клику"), "RU")

STD_BAR = {
    "preset": "standard", "center_island": False, "hover_preview": False, "bar_opacity": 0.65,
    "bar_tint": "auto", "color_mode": "auto", "custom_color": "#7aa2f7",
    "right_order": ["kbd", "bt", "vol", "wifi", "bat", "ram"],
    "enabled_widgets": {"kbd": True, "bt": True, "vol": True, "wifi": True, "bat": True, "ram": True},
    "show_text": {"kbd": True, "vol": True, "bt": True, "wifi": True, "ram": True, "bat": True},
}

_PB_CACHE = {}
def _load_svg(path, size=14):
    key = (path, size)
    if key not in _PB_CACHE and os.path.exists(path):
        try: _PB_CACHE[key] = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, True)
        except Exception: _PB_CACHE[key] = None
    return _PB_CACHE.get(key)

def _hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4)) if len(h) == 6 else (0.4, 0.7, 0.5)

def _clone_cfg(src):
    c = {
        "preset": src.get("preset", "standard"),
        "center_island": bool(src.get("center_island", False)),
        "hover_preview": bool(src.get("hover_preview", False)),
        "bar_opacity": round(float(src.get("bar_opacity", 0.65)), 2),
        "bar_tint": src.get("bar_tint", "auto"),
        "color_mode": src.get("color_mode", "auto"),
        "custom_color": src.get("custom_color", "#7aa2f7"),
        "right_order": list(src.get("right_order", ["bt", "vol", "wifi", "bat", "ram"])),
        "enabled_widgets": dict(src.get("enabled_widgets", {"bt": True, "vol": True, "wifi": True, "bat": True, "ram": False})),
        "show_text": dict(src.get("show_text", {"vol": True, "bt": True, "wifi": False, "ram": False, "bat": False})),
    }
    return c

def make_group(rows):
    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    card.get_style_context().add_class("grp-card")
    for idx, r in enumerate(rows):
        if idx > 0:
            sep = Gtk.Box(); sep.get_style_context().add_class("grp-sep")
            card.pack_start(sep, False, False, 0)
        card.pack_start(r, False, False, 0)
    return card

def make_row(title, desc, widget, dim=False, lead=None):
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    row.get_style_context().add_class("grp-row")
    if dim: row.get_style_context().add_class("wm-locked")
    if lead:
        lead.set_valign(Gtk.Align.CENTER)
        row.pack_start(lead, False, False, 0)
    tb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    t = Gtk.Label(label=title); t.set_xalign(0.0); t.get_style_context().add_class("row-title")
    tb.pack_start(t, False, False, 0)
    if desc:
        d = Gtk.Label(label=desc); d.set_xalign(0.0); d.set_line_wrap(True); d.get_style_context().add_class("row-desc")
        tb.pack_start(d, False, False, 0)
    widget.set_valign(Gtk.Align.CENTER)
    row.pack_start(tb, True, True, 0); row.pack_end(widget, False, False, 0)
    return row

def _rrect(cr, x, y, w, h, r_tl, r_tr, r_br, r_bl):
    cr.new_sub_path()
    cr.arc(x + w - r_tr, y + r_tr, r_tr, -math.pi/2, 0)
    cr.arc(x + w - r_br, y + h - r_br, r_br, 0, math.pi/2)
    cr.arc(x + r_bl, y + h - r_bl, r_bl, math.pi/2, math.pi)
    cr.arc(x + r_tl, y + r_tl, r_tl, math.pi, 3*math.pi/2)
    cr.close_path()

def build_bar_page(on_theme_change):
    raw_cfg = get_bar_cfg()
    if raw_cfg.get("preset") == "custom":
        saved = _clone_cfg(raw_cfg)
    else:
        saved = _clone_cfg(STD_BAR)
    draft = _clone_cfg(saved)
    st = {"lock": False}

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    box.set_margin_top(24); box.set_margin_bottom(28); box.set_margin_start(32); box.set_margin_end(32)

    hdr = Gtk.Label(label=tr("Панель")); hdr.set_xalign(0.0); hdr.get_style_context().add_class("page-title")
    box.pack_start(hdr, False, False, 0)

    prev_outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    prev_outer.get_style_context().add_class("prev-outer")
    da = Gtk.DrawingArea(); da.set_size_request(-1, 88)

    def draw_prev(w, cr):
        W, H = w.get_allocation().width, w.get_allocation().height
        cr.set_antialias(cairo.ANTIALIAS_BEST)
        acc_hex = draft.get("custom_color", "#62af85") if draft.get("color_mode") == "custom" else get_theme()["accent"]
        ar, ag, ab = _hex_rgb(acc_hex)

        grad = cairo.LinearGradient(0, 0, W, H)
        grad.add_color_stop_rgb(0, 0.08 + ar*0.2, 0.09 + ag*0.2, 0.11 + ab*0.2)
        grad.add_color_stop_rgb(1, 0.06, 0.07, 0.09)
        cr.set_source(grad); cr.rectangle(0, 0, W, H); cr.fill()

        op = float(draft.get("bar_opacity", 0.65))
        if draft.get("bar_tint") == "dark": cr.set_source_rgba(0.07, 0.08, 0.10, op)
        else: cr.set_source_rgba(0.07 + ar*0.09, 0.08 + ag*0.09, 0.10 + ab*0.09, op)
        bh = 30
        cr.rectangle(0, 0, W, bh); cr.fill()

        logo = _load_svg(os.path.join(ICONS_DIR, "spore-logo.svg"), 15)
        if logo:
            Gdk.cairo_set_source_pixbuf(cr, logo, 11, 7.5); cr.paint()
        cr.set_source_rgba(1, 1, 1, 0.22); cr.rectangle(33, 5, 1.5, 20); cr.fill()
        for i, fn in enumerate(("dock-files.svg", "dock-term.svg", "dock-web.svg")):
            pb = _load_svg(os.path.join(ICONS_DIR, fn), 14)
            if pb:
                if i == 0:
                    _rrect(cr, 40, 4, 22, 22, 6, 6, 6, 6)
                    cr.set_source_rgba(1, 1, 1, 0.10); cr.fill()
                    cr.set_source_rgb(ar, ag, ab); _rrect(cr, 47, 24, 8, 2, 1, 1, 1, 1); cr.fill()
                Gdk.cairo_set_source_pixbuf(cr, pb, 44 + i*25, 8); cr.paint()

        cw = 116; cx = (W - cw) / 2.0
        if draft.get("center_island", False):
            cr.set_source_rgb(0.024, 0.028, 0.036)
            _rrect(cr, cx, 0, cw, bh + 3, 0, 0, 11, 11); cr.fill()
        cr.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(11)
        cr.set_source_rgb(0.92, 0.94, 0.96); cr.move_to(cx + 13, 19); cr.show_text("Сб 5 дек")
        cr.set_source_rgb(ar, ag, ab); cr.rectangle(cx + 67, 10, 2, 10); cr.fill()
        cr.set_source_rgb(0.95, 0.96, 0.98); cr.move_to(cx + 74, 19); cr.show_text("14:20")

        cr.set_font_size(10.0)
        pills = []
        tot_w = 0
        for k in reversed(draft.get("right_order", [])):
            if not draft.get("enabled_widgets", {}).get(k, True): continue
            txt = WIDGET_META[k][2] if draft.get("show_text", {}).get(k, False) else ""
            tw = (cr.text_extents(txt).width + 4) if txt else 0
            pw = 22 + tw
            pills.append((k, txt, pw))
            tot_w += pw + 4
        avail = max(80.0, W - (cx + cw + 18) - 8)
        sc_t = min(1.0, avail / max(1.0, tot_w))
        cr.save()
        cr.translate(W - 8, 0)
        cr.scale(sc_t, 1.0)
        rx = 0.0
        for k, txt, pw in pills:
            rx -= pw
            _rrect(cr, rx, 5, pw, 20, 6, 6, 6, 6)
            cr.set_source_rgba(1, 1, 1, 0.07); cr.fill()
            pb = _load_svg(TRAY_SVG.get(k, ""), 13)
            if pb:
                Gdk.cairo_set_source_pixbuf(cr, pb, rx + 4.5, 8.5); cr.paint()
            if txt:
                cr.set_source_rgb(0.88, 0.90, 0.93); cr.move_to(rx + 19.5, 18.5); cr.show_text(txt)
            rx -= 4
        cr.restore()

    da.connect("draw", draw_prev)
    prev_outer.pack_start(da, True, True, 0); box.pack_start(prev_outer, False, False, 0)

    p_wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    p_wrap.get_style_context().add_class("seg-wrap")
    p_btns = {}
    for k, lbl in [("standard", tr("Стандарт")), ("custom", tr("Свой стиль"))]:
        b = Gtk.Button(label=lbl); b.get_style_context().add_class("seg-btn")
        p_btns[k] = b; p_wrap.pack_start(b, True, True, 0)

    p_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); p_card.get_style_context().add_class("grp-card")
    p_wrap.set_margin_top(8); p_wrap.set_margin_bottom(8); p_wrap.set_margin_start(8); p_wrap.set_margin_end(8)
    p_card.pack_start(p_wrap, True, True, 0); box.pack_start(p_card, False, False, 0)

    c_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    isl_sw = Gtk.Switch()
    hov_sw = Gtk.Switch()
    sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.15, 1.0, 0.05)
    sc.set_size_request(180, -1); sc.set_draw_value(True); sc.set_value_pos(Gtk.PositionType.RIGHT)

    tint_cb = Gtk.ComboBoxText()
    tint_cb.append("auto", tr("Авто под обои")); tint_cb.append("dark", tr("Тёмный графит"))

    acc_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    mode_cb = Gtk.ComboBoxText()
    mode_cb.append("auto", tr("Авто с обоев")); mode_cb.append("custom", tr("Свой цвет"))
    col_btn = Gtk.ColorButton()
    acc_box.pack_start(mode_cb, False, False, 0); acc_box.pack_start(col_btn, False, False, 0)

    c_box.pack_start(make_group([
        make_row(tr("Центральный островок (Бета)"), tr("Чёлка вокруг часов и даты. Новые функции появятся в будущих версиях"), isl_sw),
        make_row(tr("Превью окон при наведении"), tr("Показывать миниатюру и название при наведении на значок в панели"), hov_sw),
        make_row(tr("Прозрачность стекла"), tr("Плотность фона верхней панели поверх обоев"), sc),
        make_row(tr("Оттенок подложки"), tr("Адаптация цвета самой панели под текущие обои"), tint_cb),
        make_row(tr("Акцентный цвет"), tr("Подбирать цвет по обоям или задать вручную"), acc_box),
    ]), False, False, 0)

    sub = Gtk.Label(label=tr("КОНСТРУКТОР ПРАВОГО ТРЕЯ (ПЕРЕТАСКИВАНИЕ, ЦИФРЫ И ВКЛ/ВЫКЛ)"))
    sub.set_xalign(0.0); sub.get_style_context().add_class("row-desc"); sub.set_margin_top(4)
    c_box.pack_start(sub, False, False, 0)

    tray_host = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    c_box.pack_start(tray_host, False, False, 0)
    box.pack_start(c_box, False, False, 0)

    drag_st = {"key": None, "start_y": 0.0, "grab_dev": None}
    row_widgets = {}

    def _release_grab():
        if drag_st["grab_dev"]:
            try: drag_st["grab_dev"].get_seat().ungrab()
            except Exception: pass
            drag_st["grab_dev"] = None

    def render_tray_list():
        for c in tray_host.get_children(): tray_host.remove(c)
        row_widgets.clear()
        order = draft.setdefault("right_order", ["kbd", "bt", "vol", "wifi", "bat", "ram"])
        for k in WIDGET_META:
            if k not in order: order.append(k)
        enabled = draft.setdefault("enabled_widgets", {k: True for k in WIDGET_META})
        show_t = draft.setdefault("show_text", {k: True for k in WIDGET_META})

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.get_style_context().add_class("grp-card")

        for idx, k in enumerate(order):
            title, desc, _ = WIDGET_META[k]
            is_en = bool(enabled.get(k, True))

            grip_eb = Gtk.EventBox()
            grip_eb.set_visible_window(True)
            grip_eb.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            grip_lbl = Gtk.Label(label="⋮⋮")
            grip_lbl.set_size_request(28, 32)
            grip_lbl.get_style_context().add_class("row-title")
            grip_eb.add(grip_lbl)
            grip_eb.connect("realize", lambda w: w.get_window().set_cursor(Gdk.Cursor.new_from_name(w.get_display(), "grab")))

            ctrl = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            num_b = Gtk.Button(label="123")
            num_b.get_style_context().add_class("seg-btn"); num_b.get_style_context().add_class("tray-mini")
            if show_t.get(k, False) and is_en: num_b.get_style_context().add_class("seg-active")
            num_b.set_sensitive(is_en)
            if not is_en: num_b.get_style_context().add_class("wm-locked")
            num_b.connect("clicked", lambda w, key=k: (show_t.__setitem__(key, not show_t.get(key, False)), sync_ui()))

            sw = Gtk.Switch(); sw.set_active(is_en)
            sw.connect("state-set", lambda s, val, key=k: (enabled.__setitem__(key, val), sync_ui(), False)[2] if not st["lock"] else False)

            ctrl.pack_start(num_b, False, False, 0); ctrl.pack_start(sw, False, False, 0)
            row_box = make_row(title, desc, ctrl, dim=False, lead=grip_eb)

            wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            sep = Gtk.Box(); sep.get_style_context().add_class("grp-sep")
            if idx > 0: wrap.pack_start(sep, False, False, 0)
            wrap.pack_start(row_box, False, False, 0)
            row_widgets[k] = {"wrap": wrap, "row": row_box, "sep": sep, "card": card}

            def on_press(w, ev, key=k, rb=row_box):
                if ev.button == 1 and draft.get("preset") == "custom":
                    drag_st["key"] = key
                    drag_st["start_y"] = ev.y_root
                    rb.get_style_context().add_class("tray-drag-active")
                    top = w.get_toplevel()
                    dev = ev.device
                    if dev and top and top.get_window():
                        cur = Gdk.Cursor.new_from_name(w.get_display(), "grabbing")
                        dev.get_seat().grab(top.get_window(), Gdk.SeatCapabilities.POINTER, False, cur, ev, None, None)
                        drag_st["grab_dev"] = dev
                    return True
                return False

            grip_eb.connect("button-press-event", on_press)
            card.pack_start(wrap, False, False, 0)

        tray_host.pack_start(card, False, False, 0)
        tray_host.show_all()

    dnd_bind = {"done": False}
    def _bind_top_drag(*a):
        if dnd_bind["done"]: return
        top = tray_host.get_toplevel()
        if not isinstance(top, Gtk.Window): return
        dnd_bind["done"] = True
        top.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        def _top_motion(w, ev):
            key = drag_st["key"]
            if not key or key not in row_widgets: return False
            order = draft.get("right_order", [])
            if key not in order: return False
            dy = ev.y_root - drag_st["start_y"]
            step = 44.0
            if abs(dy) >= step:
                cur_i = order.index(key)
                new_i = cur_i + (1 if dy > 0 else -1)
                if 0 <= new_i < len(order):
                    order.pop(cur_i); order.insert(new_i, key)
                    drag_st["start_y"] += step if dy > 0 else -step
                    c = row_widgets[key]["card"]
                    for pos_i, ik in enumerate(order):
                        info = row_widgets[ik]
                        c.reorder_child(info["wrap"], pos_i)
                        if pos_i == 0 and info["sep"].get_parent():
                            info["wrap"].remove(info["sep"])
                        elif pos_i > 0 and not info["sep"].get_parent():
                            info["wrap"].pack_start(info["sep"], False, False, 0)
                            info["wrap"].reorder_child(info["sep"], 0)
                    da.queue_draw()
            return True
        def _top_release(w, ev):
            key = drag_st["key"]
            if not key: return False
            drag_st["key"] = None
            if key in row_widgets:
                row_widgets[key]["row"].get_style_context().remove_class("tray-drag-active")
            _release_grab()
            dirty = (_clone_cfg(draft) != _clone_cfg(saved))
            rst.set_sensitive(dirty)
            rsc = rst.get_style_context()
            rsc.remove_class("wm-locked") if dirty else rsc.add_class("wm-locked")
            return True
        top.connect("motion-notify-event", _top_motion)
        top.connect("button-release-event", _top_release)
    tray_host.connect("realize", _bind_top_drag)

    def sync_ui():
        st["lock"] = True
        try:
            da.queue_draw()
            p = draft.get("preset", "standard")
            for k, b in p_btns.items():
                bsc = b.get_style_context()
                bsc.add_class("seg-active") if k == p else bsc.remove_class("seg-active")
            isl_sw.set_active(bool(draft.get("center_island", False)))
            hov_sw.set_active(bool(draft.get("hover_preview", False)))
            sc.set_value(round(float(draft.get("bar_opacity", 0.65)), 2))
            tint_cb.set_active_id(draft.get("bar_tint", "auto"))
            mode_cb.set_active_id(draft.get("color_mode", "auto"))
            col_btn.set_sensitive(p == "custom" and draft.get("color_mode", "auto") == "custom")
            rgba = Gdk.RGBA(); rgba.parse(draft.get("custom_color", "#7aa2f7")); col_btn.set_rgba(rgba)
            c_box.set_sensitive(p == "custom")
            csc = c_box.get_style_context()
            csc.add_class("wm-locked") if p != "custom" else csc.remove_class("wm-locked")
            render_tray_list()
            dirty = (_clone_cfg(draft) != _clone_cfg(saved))
            rst.set_sensitive(dirty)
            rsc = rst.get_style_context()
            rsc.remove_class("wm-locked") if dirty else rsc.add_class("wm-locked")
        finally:
            st["lock"] = False

    def patch(d):
        if st["lock"] or draft.get("preset") != "custom": return
        draft.update(d); sync_ui()

    for k, b in p_btns.items():
        def on_mode(w, key=k):
            if st["lock"]: return
            if key == "standard": draft.clear(); draft.update(_clone_cfg(STD_BAR))
            else: draft["preset"] = "custom"
            sync_ui()
        b.connect("clicked", on_mode)

    isl_sw.connect("state-set", lambda s, val: (patch({"center_island": val}), False)[1])
    hov_sw.connect("state-set", lambda s, val: (patch({"hover_preview": val}), False)[1])
    sc.connect("value-changed", lambda s: patch({"bar_opacity": round(s.get_value(), 2)}))
    tint_cb.connect("changed", lambda c: patch({"bar_tint": c.get_active_id() or "auto"}))
    mode_cb.connect("changed", lambda c: patch({"color_mode": c.get_active_id()}))
    col_btn.connect("color-set", lambda cb: patch({"custom_color": f"#{int(cb.get_rgba().red*255):02x}{int(cb.get_rgba().green*255):02x}{int(cb.get_rgba().blue*255):02x}"}))

    act = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10); act.set_halign(Gtk.Align.END)
    rst = Gtk.Button(label=tr("Сбросить")); rst.get_style_context().add_class("seg-btn")
    rst.connect("clicked", lambda *a: (draft.clear(), draft.update(_clone_cfg(saved)), sync_ui()))
    app = Gtk.Button(label=tr("Применить")); app.get_style_context().add_class("seg-btn"); app.get_style_context().add_class("seg-active")
    app.connect("clicked", lambda *a: (saved.clear(), saved.update(_clone_cfg(draft)), save_bar_cfg(saved), on_theme_change(), sync_ui()))
    act.pack_start(rst, False, False, 0); act.pack_start(app, False, False, 0)
    box.pack_start(act, False, False, 0)

    sync_ui()
    return box
