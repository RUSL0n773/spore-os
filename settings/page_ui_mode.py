#!/usr/bin/env python3
import os, math, subprocess, gi, cairo
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib
from settings_core import get_app_cfg, save_app_cfg, apply_ui_variant, xfconf_set, _reload_gtk_selection
from bar_core import get_theme
from page_bar import make_group, make_row
import sys as _sys; _sys.path.insert(0, "/opt/spore") if "/opt/spore" not in _sys.path else None; from spore_i18n import tr, apply_system_locale; apply_system_locale()

def _rrect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x+w-r, y+r, r, -math.pi/2, 0); cr.arc(x+w-r, y+h-r, r, 0, math.pi/2)
    cr.arc(x+r, y+h-r, r, math.pi/2, math.pi); cr.arc(x+r, y+r, r, math.pi, 3*math.pi/2)
    cr.close_path()

def _hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16)/255.0 for i in (0, 2, 4)) if len(h) == 6 else (0.4, 0.7, 0.5)

def _apply_system_appearance(variant, sw, de, ne):
    cfg = get_app_cfg(); cfg.update({"ui_theme": variant, "ui_sync_wall": sw.get_active(), "ui_day_time": de.get_text(), "ui_night_time": ne.get_text()}); save_app_cfg(cfg)
    apply_ui_variant(variant)
    _reload_gtk_selection()
    # Принудительное переключение темы окон xfwm4 для мгновенного обновления шапок
    xfconf_set("xfwm4", "/general/theme", "Default")
    subprocess.Popen("sleep 0.1; xfconf-query -c xfwm4 -p /general/theme -s spore-wm", shell=True)

def build_ui_mode_page(on_theme_change):
    saved = get_app_cfg().get("ui_theme", "dark")
    st = {"draft": saved, "saved": saved}

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    box.set_margin_top(24); box.set_margin_bottom(28); box.set_margin_start(32); box.set_margin_end(32)
    hdr = Gtk.Label(label=tr("Светлая и тёмная тема")); hdr.set_xalign(0.0); hdr.get_style_context().add_class("page-title")
    box.pack_start(hdr, False, False, 0)

    cards_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
    cards_row.set_halign(Gtk.Align.START)
    CW, CH = 210, 124
    das = {}

    for mode_id, title_txt, is_light in [("dark", tr("Тёмная"), False), ("light", tr("Светлая"), True), ("auto", tr("Авто"), False)]:
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        eb = Gtk.EventBox(); eb.set_visible_window(True); eb.set_size_request(CW, CH); eb.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        eb.connect("button-press-event", lambda w, ev, m=mode_id: (st.update({"draft": m}), sync_ui(), True)[2] if ev.button == 1 else False)
        da = Gtk.DrawingArea(); da.set_size_request(CW, CH)
        def _draw(w, cr, m=mode_id, light=is_light):
            cr.set_antialias(cairo.ANTIALIAS_BEST); _rrect(cr, 0, 0, CW, CH, 10); cr.clip()
            ar, ag, ab = _hex_rgb(get_theme().get("accent", "#62af85"))
            # Фон рабочего стола в карточке
            if m == "auto": cr.set_source_rgb(0.84, 0.87, 0.91); cr.rectangle(0, 0, CW/2, CH); cr.fill(); cr.set_source_rgb(0.08, 0.09, 0.11); cr.rectangle(CW/2, 0, CW/2, CH); cr.fill()
            else: cr.set_source_rgb(0.84, 0.87, 0.91) if light else cr.set_source_rgb(0.08, 0.09, 0.11)
            cr.rectangle(0, 0, CW, CH); cr.fill()
            # Верхняя панель
            cr.set_source_rgba(0.95, 0.96, 0.98, 0.85) if light else cr.set_source_rgba(0.04, 0.05, 0.07, 0.85)
            cr.rectangle(0, 0, CW, 16); cr.fill()
            # Системное окно
            _rrect(cr, 24, 28, CW - 48, CH - 40, 7)
            cr.set_source_rgb(0.97, 0.98, 0.99) if light else cr.set_source_rgb(0.14, 0.16, 0.19)
            cr.fill()
            # Шапка окна
            _rrect(cr, 24, 28, CW - 48, 20, 7)
            cr.set_source_rgb(0.90, 0.91, 0.94) if light else cr.set_source_rgb(0.19, 0.21, 0.25)
            cr.fill()
            # Кнопка и полоски контента
            _rrect(cr, 36, 58, 56, 12, 4); cr.set_source_rgb(ar, ag, ab); cr.fill()
            _rrect(cr, 36, 78, 98, 7, 3)
            cr.set_source_rgb(0.75, 0.78, 0.82) if light else cr.set_source_rgb(0.28, 0.31, 0.37)
            cr.fill()
            cr.reset_clip(); _rrect(cr, 1.5, 1.5, CW - 3, CH - 3, 10)
            sel = (st["draft"] == m)
            cr.set_source_rgb(ar, ag, ab) if sel else cr.set_source_rgba(1, 1, 1, 0.15)
            cr.set_line_width(3.0 if sel else 1.0); cr.stroke()
        da.connect("draw", _draw); eb.add(da); das[mode_id] = da
        lbl = Gtk.Label(label=title_txt); lbl.get_style_context().add_class("row-title")
        wrap.pack_start(eb, False, False, 0); wrap.pack_start(lbl, False, False, 0)
        cards_row.pack_start(wrap, False, False, 0)

    card_grp = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); card_grp.get_style_context().add_class("grp-card")
    cards_row.set_margin_top(18); cards_row.set_margin_bottom(18); cards_row.set_margin_start(18); cards_row.set_margin_end(18)
    card_grp.pack_start(cards_row, False, False, 0); box.pack_start(card_grp, False, False, 0)

    info_lbl = Gtk.Label(label=tr("Переключает фон системных окон, файлового менеджера Thunar и шапок окон xfwm4."))
    info_lbl.set_xalign(0.0); info_lbl.get_style_context().add_class("row-desc")
    box.pack_start(info_lbl, False, False, 0)

    from settings_core import get_wall_cfg
    sw = Gtk.Switch(); sw.set_valign(Gtk.Align.CENTER); sw.set_active(get_app_cfg().get("ui_sync_wall", True))
    de = Gtk.Entry(); de.set_width_chars(5); de.set_text(get_app_cfg().get("ui_day_time", "08:00"))
    ne = Gtk.Entry(); ne.set_width_chars(5); ne.set_text(get_app_cfg().get("ui_night_time", "20:00"))
    ag = make_group([make_row(tr("Синхронизировать с обоями"), tr("Время из раздела Обои"), sw), make_row(tr("День (светлая)"), tr("ЧЧ:ММ"), de), make_row(tr("Ночь (тёмная)"), tr("ЧЧ:ММ"), ne)])
    box.pack_start(ag, False, False, 0)
    def _ua(): ag.set_visible(st["draft"]=="auto"); s=sw.get_active(); de.set_sensitive(not s); ne.set_sensitive(not s); (w:=get_wall_cfg(), de.set_text(w.get("day_time","08:00")), ne.set_text(w.get("night_time","20:00"))) if s else None
    sw.connect("notify::active", lambda *a: _ua())
    def sync_ui():
        _ua()
        for d in das.values(): d.queue_draw()
        dirty = (st["draft"] != st["saved"])
        rst.set_sensitive(dirty); app.set_sensitive(dirty)
        for b in (rst, app):
            sc = b.get_style_context(); sc.remove_class("wm-locked") if dirty else sc.add_class("wm-locked")

    act = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10); act.set_halign(Gtk.Align.END)
    st_lbl = Gtk.Label(label=""); st_lbl.get_style_context().add_class("row-desc")
    rst = Gtk.Button(label=tr("Сбросить")); rst.get_style_context().add_class("seg-btn")
    rst.connect("clicked", lambda *a: (st.update({"draft": st["saved"]}), sync_ui()))
    app = Gtk.Button(label=tr("Применить")); app.get_style_context().add_class("seg-btn"); app.get_style_context().add_class("seg-active")

    def on_apply(*a):
        if st["draft"] == st["saved"]: return
        app.set_sensitive(False); st_lbl.set_text("Применяем...")
        st["saved"] = st["draft"]
        def _do():
            _apply_system_appearance(st["saved"], sw, de, ne); on_theme_change(); sync_ui()
            st_lbl.set_text("✓ Применено"); GLib.timeout_add(2500, lambda: (st_lbl.set_text(""), False)[1]); return False
        GLib.idle_add(_do)

    app.connect("clicked", on_apply)
    act.pack_start(st_lbl, False, False, 0); act.pack_start(rst, False, False, 0); act.pack_start(app, False, False, 0)
    box.pack_start(act, False, False, 0); sync_ui(); return box

def build_lockscreen_page():
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    box.set_margin_top(24); box.set_margin_bottom(28); box.set_margin_start(32); box.set_margin_end(32)
    hdr = Gtk.Label(label=tr("Экран блокировки")); hdr.set_xalign(0.0); hdr.get_style_context().add_class("page-title")
    box.pack_start(hdr, False, False, 0)
    badge = Gtk.Label(label="В разработке"); badge.get_style_context().add_class("row-desc")
    box.pack_start(make_group([make_row("Настройка экрана блокировки SPORE OS", "Выбор обоев, виджета часов и стиля входа появится в следующем обновлении", badge)]), False, False, 0)
    return box
