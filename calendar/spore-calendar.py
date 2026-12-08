#!/usr/bin/env python3
import os, sys, signal, subprocess, calendar, gi
from datetime import datetime, date, timedelta
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib

sys.path.insert(0, "/opt/spore")
sys.path.insert(0, "/opt/spore/calendar")
from calendar_backend import (
    CalendarStore, get_theme_accent, get_theme_tokens, update_dynamic_app_icon, cat_label, format_date_human,
    MONTHS_RU, MONTHS_EN, WDAYS_SHORT_RU, WDAYS_SHORT_EN, CAL_FILE
)
try:
    from spore_i18n import get_lang
except Exception:
    def get_lang(): return "ru"

def make_color_check(color_hex, active, on_toggle):
    da = Gtk.DrawingArea()
    da.set_size_request(16, 16)
    da.set_valign(Gtk.Align.CENTER)
    da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    st = {"on": bool(active)}
    def draw(w, cr):
        r, g, b = hex_rgb(color_hex)
        cr.new_sub_path()
        rad = 4.2
        cr.arc(16 - rad, rad, rad, -1.5708, 0)
        cr.arc(16 - rad, 16 - rad, rad, 0, 1.5708)
        cr.arc(rad, 16 - rad, rad, 1.5708, 3.1416)
        cr.arc(rad, rad, rad, 3.1416, 4.7124)
        cr.close_path()
        if st["on"]:
            cr.set_source_rgba(r, g, b, 0.95)
            cr.fill()
            cr.set_source_rgb(0.06, 0.08, 0.10)
            cr.set_line_width(1.9)
            cr.set_line_cap(1)
            cr.set_line_join(1)
            cr.move_to(4.2, 8.3); cr.line_to(7.0, 11.1); cr.line_to(11.8, 5.3)
            cr.stroke()
        else:
            cr.set_source_rgba(r, g, b, 0.14)
            cr.fill_preserve()
            cr.set_source_rgba(r, g, b, 0.65)
            cr.set_line_width(1.4)
            cr.stroke()
        return False
    def click(w, ev):
        st["on"] = not st["on"]
        da.queue_draw()
        on_toggle(st["on"])
    da.connect("draw", draw)
    da.connect("button-press-event", click)
    return da

def fit_cairo_text(cr, text, max_w):
    if max_w <= 8: return ""
    if cr.text_extents(text).width <= max_w:
        return text
    while len(text) > 1 and cr.text_extents(text + "…").width > max_w:
        text = text[:-1]
    return text + "…"

def hex_rgb(h):
    h = (h or "#7ec30b").lstrip("#")
    if len(h) != 6: return (0.49, 0.76, 0.04)
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)

def T(ru, en):
    return ru if get_lang() == "ru" else en

def is_light_color(hex_col):
    r, g, b = hex_rgb(hex_col)
    return (0.299 * r + 0.587 * g + 0.114 * b) > 0.56

def tint_svg_icon(svg_name, color_hex, size):
    src = f"/opt/spore/calendar/icons/{svg_name}"
    dst = f"/tmp/spore-cal-{svg_name}-{color_hex.lstrip('#')}-{size}.svg"
    txt = open(src, encoding="utf-8").read().replace("#eef2f0", color_hex)
    open(dst, "w", encoding="utf-8").write(txt)
    return GdkPixbuf.Pixbuf.new_from_file_at_scale(dst, size, size, True)

def build_css(tk):
    if isinstance(tk, str): tk = get_theme_tokens()
    acc = tk["accent"]
    c = tk["colors"]
    is_light = (tk["mode"] == "light") or is_light_color(c["bg"])
    acc_fg = "#111214" if is_light_color(acc) else "#ffffff"
    hover_bg = "rgba(0,0,0,0.06)" if is_light else "rgba(255,255,255,0.07)"
    hover_strong = "rgba(0,0,0,0.10)" if is_light else "rgba(255,255,255,0.12)"
    subtle_bg = "rgba(0,0,0,0.04)" if is_light else "rgba(255,255,255,0.05)"
    seg_bg = "rgba(0,0,0,0.06)" if is_light else "rgba(0,0,0,0.28)"
    return f"""
    window.cal-win {{ background-color: {c["bg"]}; color: {c["text"]}; font-family: "{tk["font"]}", sans-serif; font-size: 13px; }}
    window.cal-win button, window.cal-win entry {{ background-image: none; box-shadow: none; text-shadow: none; -gtk-icon-shadow: none; outline: none; }}
    .cal-topbar {{ background-color: {c["surface"]}; border-bottom: 1px solid {c["border"]}; padding: 9px 14px; }}
    .cal-wdays {{ background-color: {c["surface"]}; border-bottom: 1px solid {c["border"]}; }}
    .cal-sidebar {{ background-color: {c["surface"]}; border-right: 1px solid {c["border"]}; padding: 12px 10px; }}
    .cal-inspector {{ background-color: {c["surface"]}; border-left: 1px solid {c["border"]}; padding: 14px; }}
    .cal-btn, .cal-seg button, .cal-nav button {{ transition: background-color 110ms ease, color 110ms ease; }}
    .cal-btn {{ background-color: {subtle_bg}; color: {c["text"]}; border: 1px solid {c["border"]}; border-radius: 8px; padding: 5px 12px; font-weight: 500; min-height: 20px; }}
    .cal-btn:hover {{ background-color: {hover_strong}; }}
    .cal-new-btn {{ background-color: {subtle_bg}; color: {acc}; border: 1px solid {c["border"]}; border-radius: 8px; padding: 5px 13px; font-weight: 600; min-height: 20px; }}
    .cal-new-btn:hover {{ background-color: {hover_strong}; }}
    .cal-accent-btn {{ background-color: {acc}; color: {acc_fg}; border: none; border-radius: 8px; padding: 6px 14px; font-weight: 600; min-height: 22px; }}
    .cal-accent-btn:hover {{ opacity: 0.90; }}
    dialog button.cal-danger-btn, .cal-danger-btn {{ background-image: none; background-color: #ff453a; color: #ffffff; border: none; border-radius: 8px; padding: 6px 14px; font-weight: 600; min-height: 22px; box-shadow: none; }}
    .cal-seg {{ background-color: {seg_bg}; border: 1px solid {c["border"]}; border-radius: 9px; padding: 2px; }}
    .cal-seg button {{ background-color: transparent; color: {c["text_dim"]}; border: none; border-radius: 7px; padding: 4px 14px; font-weight: 500; min-height: 18px; }}
    .cal-seg button:hover {{ color: {c["text"]}; background-color: {hover_bg}; }}
    .cal-seg button.active {{ background-color: {acc}; color: {acc_fg}; font-weight: 600; }}
    .cal-nav {{ background-color: {subtle_bg}; border: 1px solid {c["border"]}; border-radius: 8px; }}
    .cal-nav button {{ background-color: transparent; color: {c["text"]}; border: none; border-radius: 7px; padding: 4px 10px; font-weight: 500; min-height: 18px; }}
    .cal-nav button:hover {{ background-color: {hover_strong}; }}
    .cal-entry {{ background-color: {c["panel"]}; color: {c["text"]}; border: 1px solid {c["border"]}; border-radius: 8px; padding: 6px 10px; min-height: 20px; }}
    .cal-entry:focus {{ border-color: {acc}; }}
    window.cal-win combobox button.combo {{ background-image: none; background-color: {c["panel"]}; color: {c["text"]}; border: 1px solid {c["border"]}; border-radius: 8px; padding: 5px 10px; box-shadow: none; }}
    window.cal-win combobox button.combo:hover {{ background-color: {hover_strong}; }}
    .sec-title {{ font-size: 11px; font-weight: 700; color: {c["text_dim"]}; letter-spacing: 0.7px; }}
    .icon-ghost {{ background-color: transparent; border: none; border-radius: 6px; padding: 0px; min-width: 20px; min-height: 20px; }}
    .icon-ghost:hover {{ background-color: {hover_strong}; }}
    .del-ghost:hover {{ background-color: rgba(255, 69, 58, 0.18); }}
    .cal-row {{ border-radius: 7px; padding: 4px 6px; }}
    .cal-row:hover {{ background-color: {hover_bg}; }}
    popover.cal-pop, popover.cal-pop label, popover.cal-pop button {{ font-family: "{tk["font"]}", sans-serif; font-size: 12.5px; color: {c["text"]}; background-image: none; box-shadow: none; text-shadow: none; }}
    popover.cal-pop {{ background-color: {c["surface"]}; border: 1px solid {c["border"]}; border-top: 2px solid {acc}; border-radius: 10px; padding: 8px; }}
    popover.cal-pop arrow {{ min-width: 0px; min-height: 0px; background: none; border: none; }}
    .pop-sep {{ background-color: {c["border"]}; min-height: 1px; margin: 4px 2px; }}
    .sug-btn {{ background-color: transparent; color: {c["text"]}; border: none; border-radius: 7px; padding: 6px 9px; }}
    .sug-btn:hover {{ background-color: {hover_bg}; }}
    """

class SporeCalendarApp(Gtk.Window):
    def __init__(self):
        super().__init__(title=T("Календарь SPORE", "SPORE Calendar"))
        self.set_default_size(1120, 700)
        self.set_position(Gtk.WindowPosition.CENTER)
        try:
            disp = Gdk.Display.get_default()
            mon = disp.get_primary_monitor() or disp.get_monitor(0)
            if mon:
                g = mon.get_geometry()
                self.move(g.x + max(0, (g.width - 1120) // 2), g.y + max(34, (g.height - 700) // 2))
        except Exception:
            pass
        self.set_size_request(1120, 700)
        self._last_w = 1140
        self.connect("configure-event", self._on_win_resize)
        self.get_style_context().add_class("cal-win")
        self.store = CalendarStore()
        self.tk = get_theme_tokens()
        self._themed_icons = []
        self.acc = self.tk["accent"]
        self.selected_date = date.today()
        self.view_date = date.today()
        self.view_mode = "month"
        self.editing_id = None
        self.search_q = ""
        self.highlight_ids = set()
        self.filter_mode = "all"

        self.css_prov = Gtk.CssProvider()
        self.css_prov.load_from_data(build_css(self.tk).encode("utf-8"))
        try: self.set_icon_from_file(update_dynamic_app_icon())
        except Exception: pass
        for img_w, svg_n, sz in getattr(self, "_themed_icons", []):
            try:
                img_w.set_from_pixbuf(tint_svg_icon(svg_n, self.tk["colors"]["text"], sz))
            except Exception:
                pass
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.css_prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(root)
        root.pack_start(self._build_topbar(), False, False, 0)

        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        root.pack_start(body, True, True, 0)
        self.sb_rev = Gtk.Revealer()
        self.sb_rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_RIGHT)
        self.sb_rev.set_transition_duration(160)
        self.sb_rev.set_reveal_child(True)
        self.sb_rev.set_hexpand(False)
        self.sb_rev.set_hexpand(False)
        self.sidebar = self._build_sidebar()
        self.sb_rev.add(self.sidebar)
        body.pack_start(self.sb_rev, False, False, 0)

        self.center_stack = Gtk.Stack()
        self.center_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.center_stack.set_transition_duration(120)
        self._stack_seq = 0
        body.pack_start(self.center_stack, True, True, 0)

        self.inspector = self._build_inspector()
        body.pack_start(self.inspector, False, False, 0)

        self._setup_file_watch()
        self.refresh_all()
        self.connect("destroy", Gtk.main_quit)
        signal.signal(signal.SIGUSR2, lambda *_: GLib.idle_add(self.bring_to_front))

    def _svg_img(self, svg_name, size, custom_color=None):
        col = custom_color or self.tk["colors"]["text"]
        img = Gtk.Image.new_from_pixbuf(tint_svg_icon(svg_name, col, size))
        if not custom_color:
            self._themed_icons.append((img, svg_name, size))
        return img

    def _build_topbar(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        bar.get_style_context().add_class("cal-topbar")

        btn_sb = Gtk.Button()
        try:
            pb_menu = tint_svg_icon("menu-lines.svg", self.tk["colors"]["text"], 17)
            btn_sb.add(Gtk.Image.new_from_pixbuf(pb_menu))
        except Exception:
            btn_sb.set_label("☰")
        btn_sb.get_style_context().add_class("cal-btn")
        btn_sb.connect("clicked", lambda *_: self.sb_rev.set_reveal_child(not self.sb_rev.get_reveal_child()))
        bar.pack_start(btn_sb, False, False, 0)

        btn_new = Gtk.Button()
        self.btn_new_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6); nb_box = self.btn_new_box
        try:
            acc_svg = open("/opt/spore/calendar/icons/plus.svg").read().replace("#eef2f0", self.acc)
            open("/tmp/spore-cal-plus-acc.svg", "w").write(acc_svg)
            pb_pa = GdkPixbuf.Pixbuf.new_from_file_at_scale("/tmp/spore-cal-plus-acc.svg", 14, 14, True)
            nb_box.pack_start(Gtk.Image.new_from_pixbuf(pb_pa), False, False, 0)
        except Exception:
            pass
        nb_box.pack_start(Gtk.Label(label=T("Событие", "Event")), False, False, 0)
        btn_new.add(nb_box)
        btn_new.get_style_context().add_class("cal-new-btn")
        btn_new.connect("clicked", lambda *_: self.start_new_event())
        bar.pack_start(btn_new, False, False, 0)

        center_grp = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)

        m_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        m_box.get_style_context().add_class("cal-nav")
        bm_prev = Gtk.Button()
        bm_prev.add(self._svg_img("chev-left.svg", 13))
        bm_prev.connect("clicked", lambda *_: self.step_month(-1))
        self.btn_month_lbl = Gtk.Button(label="—")
        self.btn_month_lbl.set_size_request(92, -1)
        self.btn_month_lbl.connect("clicked", self._show_month_picker)
        bm_next = Gtk.Button()
        bm_next.add(self._svg_img("chev-right.svg", 13))
        bm_next.connect("clicked", lambda *_: self.step_month(1))
        m_box.pack_start(bm_prev, False, False, 0)
        m_box.pack_start(self.btn_month_lbl, False, False, 0)
        m_box.pack_start(bm_next, False, False, 0)

        y_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        y_box.get_style_context().add_class("cal-nav")
        by_prev = Gtk.Button()
        by_prev.add(self._svg_img("chev-left.svg", 13))
        by_prev.connect("clicked", lambda *_: self.step_year(-1))
        self.btn_year_lbl = Gtk.Button(label="—")
        self.btn_year_lbl.set_size_request(56, -1)
        by_next = Gtk.Button()
        by_next.add(self._svg_img("chev-right.svg", 13))
        by_next.connect("clicked", lambda *_: self.step_year(1))
        y_box.pack_start(by_prev, False, False, 0)
        y_box.pack_start(self.btn_year_lbl, False, False, 0)
        y_box.pack_start(by_next, False, False, 0)

        center_grp.pack_start(m_box, False, False, 0)
        center_grp.pack_start(y_box, False, False, 0)

        seg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        seg.get_style_context().add_class("cal-seg")
        self.mode_btns = {}
        for m_id, m_ru, m_en in [("day", "День", "Day"), ("week", "Неделя", "Week"), ("month", "Месяц", "Month")]:
            b = Gtk.Button(label=T(m_ru, m_en))
            b.connect("clicked", self._on_mode_click, m_id)
            seg.pack_start(b, False, False, 0)
            self.mode_btns[m_id] = b
        center_grp.pack_start(seg, False, False, 0)
        bar.set_center_widget(center_grp)

        b_tod = Gtk.Button(label=T("Сегодня", "Today"))
        b_tod.get_style_context().add_class("cal-btn")
        b_tod.connect("clicked", lambda *_: self.go_today())
        bar.pack_end(b_tod, False, False, 0)

        self.search_entry = Gtk.Entry()
        self.search_entry.set_placeholder_text(T("Поиск...", "Search..."))
        self.search_entry.set_width_chars(16)
        self.search_entry.get_style_context().add_class("cal-entry")
        self.search_entry.connect("changed", self._on_search)
        bar.pack_end(self.search_entry, False, False, 4)
        return bar

    def _build_sidebar(self):
        sb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        sb.set_size_request(194, -1)
        sb.set_hexpand(False)
        sb.get_style_context().add_class("cal-sidebar")

        cal_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        lbl_cat = Gtk.Label(label=T("КАЛЕНДАРИ", "CALENDARS"), xalign=0)
        lbl_cat.get_style_context().add_class("sec-title")
        lbl_cat.set_valign(Gtk.Align.CENTER)

        btn_add_cal = Gtk.Button()
        btn_add_cal.set_size_request(22, 22)
        btn_add_cal.set_valign(Gtk.Align.CENTER)
        btn_add_cal.set_halign(Gtk.Align.CENTER)
        try:
            pb_p = tint_svg_icon("plus.svg", self.tk["colors"]["text"], 13)
            img_p = Gtk.Image.new_from_pixbuf(pb_p)
            img_p.set_halign(Gtk.Align.CENTER)
            img_p.set_valign(Gtk.Align.CENTER)
            btn_add_cal.add(img_p)
        except Exception:
            btn_add_cal.set_label("+")
        btn_add_cal.get_style_context().add_class("icon-ghost")
        btn_add_cal.connect("clicked", lambda *_: self.new_cal_rev.set_reveal_child(not self.new_cal_rev.get_reveal_child()))

        cal_hdr.pack_start(lbl_cat, True, True, 0)
        cal_hdr.pack_end(btn_add_cal, False, False, 0)
        sb.pack_start(cal_hdr, False, False, 0)

        self.new_cal_rev = Gtk.Revealer()
        self.new_cal_rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.new_cal_rev.set_transition_duration(150)
        nc_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        self.ent_cal_name = Gtk.Entry()
        self.ent_cal_name.set_width_chars(6)
        self.ent_cal_name.set_max_width_chars(18)
        self.ent_cal_name.set_placeholder_text(T("Название...", "Name..."))
        self.ent_cal_name.get_style_context().add_class("cal-entry")
        nc_box.pack_start(self.ent_cal_name, False, False, 0)

        self._picked_cal_color = "#38bdf8"
        swatches = []
        pal_grid = Gtk.Grid(column_homogeneous=True, row_spacing=6, column_spacing=4)
        palette_cols = [self.acc, "#38bdf8", "#30d158", "#a855f7", "#f59e0b", "#ff453a", "#ec4899"]

        def make_swatch(ch):
            da = Gtk.DrawingArea()
            da.set_size_request(22, 22)
            da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            def draw_sw(w, cr):
                aw, ah = w.get_allocated_width(), w.get_allocated_height()
                cx, cy = aw / 2.0, ah / 2.0
                r, g, b = hex_rgb(ch)
                cr.set_source_rgba(r, g, b, 0.95)
                cr.arc(cx, cy, 7.2, 0, 6.2832); cr.fill()
                if self._picked_cal_color == ch:
                    cr.set_source_rgba(1, 1, 1, 0.95)
                    cr.set_line_width(1.7)
                    cr.arc(cx, cy, 9.4, 0, 6.2832); cr.stroke()
                return False
            def click_sw(w, ev):
                self._picked_cal_color = ch
                for s in swatches: s.queue_draw()
                da_custom.queue_draw()
            da.connect("draw", draw_sw)
            da.connect("button-press-event", click_sw)
            swatches.append(da)
            return da

        for idx_c, ch in enumerate(palette_cols):
            pal_grid.attach(make_swatch(ch), idx_c % 4, idx_c // 4, 1, 1)

        da_custom = Gtk.DrawingArea()
        da_custom.set_size_request(22, 22)
        da_custom.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        def draw_cust(w, cr):
            aw, ah = w.get_allocated_width(), w.get_allocated_height()
            cx, cy = aw / 2.0, ah / 2.0
            for k, col_s in enumerate(["#ff453a", "#f59e0b", "#30d158", "#38bdf8", "#a855f7"]):
                r, g, b = hex_rgb(col_s)
                cr.set_source_rgba(r, g, b, 0.95)
                cr.set_line_width(2.1)
                cr.arc(cx, cy, 7.2, k * 1.2566, (k + 1) * 1.2566); cr.stroke()
            if self._picked_cal_color not in palette_cols:
                r, g, b = hex_rgb(self._picked_cal_color)
                cr.set_source_rgba(r, g, b, 0.95)
                cr.arc(cx, cy, 4.4, 0, 6.2832); cr.fill()
            return False
        def pick_custom(w, ev):
            dlg = Gtk.ColorChooserDialog(title=T("Цвет календаря", "Calendar color"), transient_for=self)
            if dlg.run() == Gtk.ResponseType.OK:
                rgba = dlg.get_rgba()
                self._picked_cal_color = f"#{int(rgba.red*255):02x}{int(rgba.green*255):02x}{int(rgba.blue*255):02x}"
                for s in swatches: s.queue_draw()
                da_custom.queue_draw()
            dlg.destroy()
        da_custom.connect("draw", draw_cust)
        da_custom.connect("button-press-event", pick_custom)
        pal_grid.attach(da_custom, 3, 1, 1, 1)
        nc_box.pack_start(pal_grid, False, False, 0)

        btn_create_cal = Gtk.Button(label=T("Создать", "Create"))
        btn_create_cal.get_style_context().add_class("cal-accent-btn")
        btn_create_cal.connect("clicked", lambda *_: self._create_custom_calendar())
        nc_box.pack_start(btn_create_cal, False, False, 0)
        self.new_cal_rev.add(nc_box)
        sb.pack_start(self.new_cal_rev, False, False, 0)

        self.cat_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        sb.pack_start(self.cat_box, False, False, 0)
        return sb

    def _create_custom_calendar(self):
        name = self.ent_cal_name.get_text().strip()
        if not name: return
        self.store.add_category(name, self._picked_cal_color)
        self.ent_cal_name.set_text("")
        self.new_cal_rev.set_reveal_child(False)
        self._reload_cat_combo()
        self.refresh_all()

    def _reload_cat_combo(self):
        self.cmb_cat.remove_all()
        for c in self.store.get_categories():
            self.cmb_cat.append(c["id"], cat_label(c))
        self.cmb_cat.set_active(0)

    def _rebuild_sidebar(self):
        for w in self.cat_box.get_children(): self.cat_box.remove(w)
        for cat in self.store.get_categories():
            eb = Gtk.EventBox()
            eb.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=9)
            row.get_style_context().add_class("cal-row")
            chk = make_color_check(
                cat["color"],
                cat.get("visible", True),
                lambda state, cid=cat["id"]: (self.store.set_category_visible(cid, state), self.refresh_center())
            )
            lbl = Gtk.Label(label=cat_label(cat), xalign=0); lbl.set_ellipsize(3)
            row.pack_start(chk, False, False, 0)
            row.pack_start(lbl, True, True, 0)

            if len(self.store.get_categories()) > 1:
                x_da = Gtk.DrawingArea()
                x_da.set_size_request(18, 18)
                x_da.set_valign(Gtk.Align.CENTER)
                x_da.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
                x_st = {"row_hov": False, "x_hov": False}

                def draw_x(w, cr, st=x_st):
                    if not st["row_hov"] and not st["x_hov"]:
                        return False
                    if st["x_hov"]:
                        cr.set_source_rgba(1.0, 0.27, 0.23, 0.20)
                        cr.arc(9, 9, 8.5, 0, 6.2832); cr.fill()
                        cr.set_source_rgba(1.0, 0.27, 0.23, 0.95)
                    else:
                        cr.set_source_rgba(0.93, 0.95, 0.94, 0.45)
                    cr.set_line_width(1.7)
                    cr.set_line_cap(1)
                    cr.move_to(5.8, 5.8); cr.line_to(12.2, 12.2)
                    cr.move_to(12.2, 5.8); cr.line_to(5.8, 12.2)
                    cr.stroke()
                    return False

                x_da.connect("draw", draw_x)
                x_da.connect("enter-notify-event", lambda w, e, st=x_st, d=x_da: (st.update({"x_hov": True}), d.queue_draw(), False)[-1])
                x_da.connect("leave-notify-event", lambda w, e, st=x_st, d=x_da: (st.update({"x_hov": False}), d.queue_draw(), False)[-1])
                x_da.connect("button-press-event", lambda w, e, c=cat: (self._ask_delete_category(c), True)[-1])

                def on_row_ent(w, e, st=x_st, d=x_da):
                    st["row_hov"] = True; d.queue_draw(); return False
                def on_row_lve(w, e, st=x_st, d=x_da):
                    if e.detail == Gdk.NotifyType.INFERIOR:
                        return False
                    st["row_hov"] = False; st["x_hov"] = False; d.queue_draw(); return False

                eb.connect("enter-notify-event", on_row_ent)
                eb.connect("leave-notify-event", on_row_lve)
                row.pack_end(x_da, False, False, 0)

            eb.add(row)
            self.cat_box.pack_start(eb, False, False, 0)
        self.sidebar.show_all()

    def _cat_color(self, cat_id):
        for c in self.store.get_categories():
            if c["id"] == cat_id: return c["color"]
        return self.acc

    def _build_month_view(self):
        wdays = WDAYS_SHORT_RU if get_lang() == "ru" else WDAYS_SHORT_EN
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        hdr = Gtk.Grid(column_homogeneous=True)
        hdr.get_style_context().add_class("cal-wdays")
        for col, wd in enumerate(wdays):
            l = Gtk.Label(label=wd); l.set_margin_top(6); l.set_margin_bottom(6)
            l.get_style_context().add_class("sec-title")
            hdr.attach(l, col, 0, 1, 1)
        box.pack_start(hdr, False, False, 0)

        weeks = calendar.Calendar(firstweekday=0).monthdatescalendar(self.view_date.year, self.view_date.month)
        da = Gtk.DrawingArea()
        da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        da.set_has_tooltip(True)
        def on_query_tooltip(w, x, y, kb, tip):
            alloc = w.get_allocation()
            c = max(0, min(6, int(x // max(1, alloc.width / 7.0))))
            cw_c = alloc.width / 7.0; raw_c = alloc.height / len(weeks); ch_c = min(raw_c, max(cw_c * 1.35, raw_c * 0.85)); r = max(0, min(len(weeks) - 1, int(y // max(1, ch_c))))
            d = weeks[r][c]
            [e for e in self.store.events_for_date(d) if (self.filter_mode == "all") or (self.filter_mode == "notes" and e.get("notes","").strip()) or (self.filter_mode == "reminders" and int(e.get("reminder_min", -1)) >= 0)]
            if not evs: return False
            lines = [f"<b>{format_date_human(d)}</b>"]
            for e in evs:
                tm = "" if e.get("all_day") else f'{e.get("start_time","")} '
                lines.append(f"• {GLib.markup_escape_text(tm + e['title'])}")
                if e.get("notes"):
                    lines.append(f"   <i>✎ {GLib.markup_escape_text(e['notes'])}</i>")
            tip.set_markup("\n".join(lines))
            return True
        da.connect("query-tooltip", on_query_tooltip)
        st = {"weeks": weeks, "surf": None, "size": (0, 0), "sel_rc": None, "anim_rc": None, "tid": None}

        def find_rc(dt):
            for ri, wk in enumerate(weeks):
                for ci, d in enumerate(wk):
                    if d == dt: return (float(ri), float(ci))
            return None

        st["sel_rc"] = find_rc(self.selected_date)
        st["anim_rc"] = st["sel_rc"]

        def on_draw(w, cr):
            alloc = w.get_allocation()
            W, H = max(1, alloc.width), max(1, alloc.height)
            rows = len(weeks)
            cw = W / 7.0
            raw_ch = H / max(1, rows)
            ch = min(raw_ch, max(cw * 1.35, raw_ch * 0.85))
            if st["surf"] is None or st["size"] != (W, H):
                cairo_mod = __import__("cairo"); surf = cairo_mod.ImageSurface(cairo_mod.FORMAT_ARGB32, W, H)
                scr = __import__("cairo").Context(surf)
                scr.select_font_face("IBM Plex Sans", 0, 0)
                ar_c, ag_c, ab_c = hex_rgb(self.acc)
                for r, wk in enumerate(weeks):
                    for c, d in enumerate(wk):
                        x, y = c * cw, r * ch
                        bg_r, bg_g, bg_b = hex_rgb(self.tk["colors"]["bg"])
                        sf_r, sf_g, sf_b = hex_rgb(self.tk["colors"]["panel"])
                        bd_r, bd_g, bd_b = hex_rgb(self.tk["colors"]["border"])
                        tx_r, tx_g, tx_b = hex_rgb(self.tk["colors"]["text"])
                        td_r, td_g, td_b = hex_rgb(self.tk["colors"]["text_dim"])
                        scr.set_source_rgb(sf_r, sf_g, sf_b) if d.month != self.view_date.month else scr.set_source_rgb(bg_r, bg_g, bg_b)
                        scr.rectangle(x, y, cw, ch); scr.fill()
                        scr.set_source_rgba(bd_r, bd_g, bd_b, 0.85)
                        scr.rectangle(x, y, cw, ch); scr.stroke()
                        if d == date.today():
                            scr.set_source_rgba(ar_c, ag_c, ab_c, 0.95)
                            scr.arc(x + 19, y + 17, 11, 0, 6.2832); scr.fill()
                            scr.set_source_rgb(0.06, 0.07, 0.09)
                        elif d.month != self.view_date.month:
                            scr.set_source_rgba(td_r, td_g, td_b, 0.55)
                        else:
                            scr.set_source_rgba(tx_r, tx_g, tx_b, 0.95)
                        scr.set_font_size(12)
                        ds = str(d.day)
                        scr.move_to(x + (15 if len(ds) == 1 else 12), y + 21); scr.show_text(ds)
                        evs = self.store.events_for_date(d)
                        if cw < 76 and evs:
                            dots = evs[:4]
                            start_dx = x + cw / 2.0 - (len(dots) - 1) * 4.0
                            for di, ev in enumerate(dots):
                                er, eg, eb = hex_rgb(self._cat_color(ev.get("category", "personal")))
                                scr.set_source_rgba(er, eg, eb, 0.95)
                                scr.arc(start_dx + di * 8.0, y + ch - 10, 2.5, 0, 6.2832); scr.fill()
                            continue
                        max_pills = 1 if ch < 62 else (2 if ch < 86 else 3)
                        for idx, ev in enumerate(evs[:max_pills]):
                            py = y + 34 + idx * 20
                            if py + 17 > y + ch: break
                            er, eg, eb = hex_rgb(self._cat_color(ev.get("category", "personal")))
                            is_hi = ev.get("id") in self.highlight_ids
                            if is_hi:
                                scr.set_source_rgba(er, eg, eb, 0.34)
                                scr.rectangle(x + 6, py, cw - 12, 17); scr.fill()
                                scr.set_source_rgba(er, eg, eb, 0.95)
                                scr.set_line_width(1.2)
                                scr.rectangle(x + 6, py, cw - 12, 17); scr.stroke()
                            else:
                                scr.set_source_rgba(0, 0, 0, 0.04 if self.highlight_ids else 0.07) if (self.tk["mode"] == "light") else scr.set_source_rgba(1, 1, 1, 0.03 if self.highlight_ids else 0.07)
                                scr.rectangle(x + 6, py, cw - 12, 17); scr.fill()
                            scr.set_source_rgba(er, eg, eb, 0.95)
                            scr.rectangle(x + 6, py, 3, 17); scr.fill()
                            scr.set_source_rgba(tx_r, tx_g, tx_b, 0.95)
                            scr.set_font_size(11)
                            t_pref = "" if ev.get("all_day") else f'{ev.get("start_time","")} '
                            scr.move_to(x + 13, py + 12)
                            scr.show_text(fit_cairo_text(scr, t_pref + ev["title"], cw - 20))
                        day_notes = [e.get("notes", "").strip() for e in evs if e.get("notes", "").strip()]
                        if day_notes and ch > 68:
                            scr.set_source_rgba(ar_c, ag_c, ab_c, 0.85)
                            scr.arc(x + 10, y + ch - 10.5, 2.2, 0, 6.2832); scr.fill()
                            scr.set_source_rgba(td_r, td_g, td_b, 0.88)
                            scr.set_font_size(10.5)
                            scr.move_to(x + 16, y + ch - 7)
                            scr.show_text(fit_cairo_text(scr, day_notes[0], cw - 22))
                st["surf"] = surf
                st["size"] = (W, H)

            cr.set_source_surface(st["surf"], 0, 0); cr.paint()
            if st["anim_rc"] is not None:
                ar, ac = st["anim_rc"]
                sx, sy = ac * cw, ar * ch
                ar_c, ag_c, ab_c = hex_rgb(self.acc)
                cr.set_source_rgba(ar_c, ag_c, ab_c, 0.07)
                cr.rectangle(sx + 1, sy + 1, cw - 2, ch - 2); cr.fill()
                cr.set_source_rgba(ar_c, ag_c, ab_c, 0.92)
                cr.set_line_width(1.6)
                cr.rectangle(sx + 1, sy + 1, cw - 2, ch - 2); cr.stroke()
            return False

        def anim_to(target_rc):
            st["sel_rc"] = target_rc
            if st["anim_rc"] is None or target_rc is None:
                st["anim_rc"] = target_rc; da.queue_draw(); return
            if st["tid"] is not None: return
            def tick():
                ar, ac = st["anim_rc"]
                tr, tc = st["sel_rc"]
                if abs(tr - ar) < 0.02 and abs(tc - ac) < 0.02:
                    st["anim_rc"] = (tr, tc); st["tid"] = None; da.queue_draw(); return False
                st["anim_rc"] = (ar + (tr - ar) * 0.36, ac + (tc - ac) * 0.36)
                da.queue_draw()
                return True
            st["tid"] = GLib.timeout_add(16, tick)

        def on_click(w, ev):
            alloc = w.get_allocation()
            c = max(0, min(6, int(ev.x // max(1, alloc.width / 7.0))))
            cw_c = alloc.width / 7.0; raw_c = alloc.height / len(weeks); ch_c = min(raw_c, max(cw_c * 1.35, raw_c * 0.85)); r = max(0, min(len(weeks) - 1, int(ev.y // max(1, ch_c))))
            d = weeks[r][c]
            self.selected_date = d; self.view_date = d
            anim_to((float(r), float(c)))
            self._rebuild_inspector()
            if ev.type == Gdk.EventType._2BUTTON_PRESS: self.start_new_event()

        da.connect("draw", on_draw)
        da.connect("button-press-event", on_click)
        self._month_anim_to = lambda dt: anim_to(find_rc(dt))
        box.pack_start(da, True, True, 0)
        return box

    def _build_timed_view(self, days_list):
        wdays = WDAYS_SHORT_RU if get_lang() == "ru" else WDAYS_SHORT_EN
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        spacer = Gtk.Label(); spacer.set_size_request(54, -1)
        hdr.pack_start(spacer, False, False, 0)
        cols_hdr = Gtk.Grid(column_homogeneous=True)
        hdr.get_style_context().add_class("cal-wdays")
        for i, d in enumerate(days_list):
            lbl = Gtk.Label()
            if d == date.today():
                lbl.set_markup(f'<span foreground="{self.acc}"><b>{wdays[d.weekday()]} {d.day}</b></span>')
            else:
                lbl.set_markup(f'<b>{wdays[d.weekday()]} {d.day}</b>')
            lbl.set_margin_top(6); lbl.set_margin_bottom(6)
            cols_hdr.attach(lbl, i, 0, 1, 1)
        hdr.pack_start(cols_hdr, True, True, 0)
        wrap.pack_start(hdr, False, False, 0)

        scw = Gtk.ScrolledWindow()
        scw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        da = Gtk.DrawingArea()
        row_h = 46
        da.set_size_request(-1, row_h * 24)
        da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        da.set_has_tooltip(True)
        def on_query_tooltip(w, x, y, kb, tip):
            alloc = w.get_allocation()
            c = max(0, min(6, int(x // max(1, alloc.width / 7.0))))
            cw_c = alloc.width / 7.0; raw_c = alloc.height / len(weeks); ch_c = min(raw_c, max(cw_c * 1.35, raw_c * 0.85)); r = max(0, min(len(weeks) - 1, int(y // max(1, ch_c))))
            d = weeks[r][c]
            [e for e in self.store.events_for_date(d) if (self.filter_mode == "all") or (self.filter_mode == "notes" and e.get("notes","").strip()) or (self.filter_mode == "reminders" and int(e.get("reminder_min", -1)) >= 0)]
            if not evs: return False
            lines = [f"<b>{format_date_human(d)}</b>"]
            for e in evs:
                tm = "" if e.get("all_day") else f'{e.get("start_time","")} '
                lines.append(f"• {GLib.markup_escape_text(tm + e['title'])}")
                if e.get("notes"):
                    lines.append(f"   <i>✎ {GLib.markup_escape_text(e['notes'])}</i>")
            tip.set_markup("\n".join(lines))
            return True
        da.connect("query-tooltip", on_query_tooltip)
        da.connect("draw", self._draw_timed_grid, days_list, row_h)
        da.connect("button-press-event", self._on_timed_click, days_list, row_h)
        scw.add(da)
        wrap.pack_start(scw, True, True, 0)
        def _smooth_scroll():
            adj = scw.get_vadjustment()
            target = 8 * row_h
            cur = adj.get_value()
            if abs(target - cur) < 2:
                adj.set_value(target)
                return False
            adj.set_value(cur + (target - cur) * 0.42)
            return True
        GLib.timeout_add(16, _smooth_scroll)
        return wrap

    def _draw_timed_grid(self, widget, cr, days_list, row_h):
        w = widget.get_allocated_width()
        left_w = 54
        col_w = (w - left_w) / max(1, len(days_list))
        for h in range(24):
            y = h * row_h
            cr.set_source_rgba(0, 0, 0, 0.08) if (self.tk["mode"] == "light") else cr.set_source_rgba(1, 1, 1, 0.06)
            cr.move_to(left_w, y); cr.line_to(w, y); cr.stroke()
            cr.set_source_rgba(0, 0, 0, 0.48) if (self.tk["mode"] == "light") else cr.set_source_rgba(1, 1, 1, 0.42)
            cr.set_font_size(11)
            cr.move_to(10, y + 14); cr.show_text(f"{h:02d}:00")

        for i, d in enumerate(days_list):
            x0 = left_w + i * col_w
            cr.set_source_rgba(0, 0, 0, 0.08) if (self.tk["mode"] == "light") else cr.set_source_rgba(1, 1, 1, 0.06)
            cr.move_to(x0, 0); cr.line_to(x0, 24 * row_h); cr.stroke()
            for ev in self.store.events_for_date(d):
                if ev.get("all_day"): sh, sm, eh, em = 0, 0, 1, 0
                sh, sm = map(int, ev.get("start_time", "09:00").split(":"))
                eh, em = map(int, ev.get("end_time", "10:00").split(":"))
                y1 = (sh + sm / 60.0) * row_h + 1
                y2 = max(y1 + 20, (eh + em / 60.0) * row_h - 1)
                cr_r, cr_g, cr_b = hex_rgb(self._cat_color(ev.get("category", "personal")))
                cr.set_source_rgba(cr_r, cr_g, cr_b, 0.26)
                cr.rectangle(x0 + 3, y1, col_w - 6, y2 - y1); cr.fill()
                cr.set_source_rgba(cr_r, cr_g, cr_b, 0.95)
                cr.rectangle(x0 + 3, y1, 3, y2 - y1); cr.fill()
                cr.set_source_rgba(0.11, 0.11, 0.12, 0.95) if (self.tk["mode"] == "light") else cr.set_source_rgba(0.95, 0.97, 0.96, 0.95)
                cr.move_to(x0 + 10, y1 + 14); cr.show_text(ev["title"][:24])
            if d == date.today():
                now = datetime.now()
                ny = (now.hour + now.minute / 60.0) * row_h
                ar_c, ag_c, ab_c = hex_rgb(self.acc)
                cr.set_source_rgba(ar_c, ag_c, ab_c, 0.95)
                cr.set_line_width(1.6)
                cr.move_to(x0, ny); cr.line_to(x0 + col_w, ny); cr.stroke()
        return False

    def _build_inspector(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_size_request(295, -1)
        box.get_style_context().add_class("cal-inspector")

        hdr_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.insp_header = Gtk.Label(xalign=0)
        hdr_row.pack_start(self.insp_header, True, True, 0)
        self.btn_close_form = Gtk.Button()
        try:
            pb_x = tint_svg_icon("close-x.svg", self.tk["colors"]["text"], 14)
            img_x = Gtk.Image.new_from_pixbuf(pb_x)
            img_x.show()
            self.btn_close_form.add(img_x)
        except Exception:
            self.btn_close_form.set_label("✕")
        self.btn_close_form.set_no_show_all(True)
        self.btn_close_form.hide()
        self.btn_close_form.get_style_context().add_class("cal-btn")
        self.btn_close_form.connect("clicked", lambda *_: self.close_editor())
        hdr_row.pack_end(self.btn_close_form, False, False, 0)
        box.pack_start(hdr_row, False, False, 0)

        self.form_rev = Gtk.Revealer()
        self.form_rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.form_rev.set_transition_duration(160)
        self.form_rev.set_reveal_child(False)

        fbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.ent_title = Gtk.Entry()
        self.ent_title.set_placeholder_text(T("Название события...", "Event title..."))
        self.ent_title.get_style_context().add_class("cal-entry")
        fbox.pack_start(self.ent_title, False, False, 0)

        self.cmb_cat = Gtk.ComboBoxText()
        for c in self.store.get_categories():
            self.cmb_cat.append(c["id"], cat_label(c))
        self.cmb_cat.set_active(0)
        fbox.pack_start(self.cmb_cat, False, False, 0)

        self.chk_allday = Gtk.CheckButton(label=T("Весь день", "All day"))
        self.chk_allday.connect("toggled", lambda b: self.time_row.set_sensitive(not b.get_active()))
        fbox.pack_start(self.chk_allday, False, False, 0)

        self.time_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.ent_start = Gtk.Entry(); self.ent_start.set_text("10:00"); self.ent_start.set_width_chars(6)
        self.ent_end = Gtk.Entry(); self.ent_end.set_text("11:00"); self.ent_end.set_width_chars(6)
        self.ent_start.get_style_context().add_class("cal-entry")
        self.ent_end.get_style_context().add_class("cal-entry")
        self.time_row.pack_start(self.ent_start, True, True, 0)
        self.time_row.pack_start(Gtk.Label(label="→"), False, False, 0)
        self.time_row.pack_start(self.ent_end, True, True, 0)
        fbox.pack_start(self.time_row, False, False, 0)

        self.cmb_rem = Gtk.ComboBoxText()
        for val, r_ru, r_en in [("-1", "Без напоминания", "No reminder"), ("0", "В момент события", "At time of event"),
                                ("5", "За 5 минут", "5 min before"), ("15", "За 15 минут", "15 min before"),
                                ("60", "За 1 час", "1 hour before")]:
            self.cmb_rem.append(val, T(r_ru, r_en))
        self.cmb_rem.set_active_id("15")
        fbox.pack_start(self.cmb_rem, False, False, 0)

        self.cmb_rep = Gtk.ComboBoxText()
        for val, r_ru, r_en in [("none", "Не повторять", "Does not repeat"), ("daily", "Каждый день", "Every day"),
                                ("weekly", "Каждую неделю", "Every week"), ("monthly", "Каждый месяц", "Every month"),
                                ("yearly", "Каждый год", "Every year")]:
            self.cmb_rep.append(val, T(r_ru, r_en))
        self.cmb_rep.set_active_id("none")
        fbox.pack_start(self.cmb_rep, False, False, 0)

        self.ent_notes = Gtk.Entry()
        self.ent_notes.set_placeholder_text(T("Заметка...", "Notes..."))
        self.ent_notes.get_style_context().add_class("cal-entry")
        fbox.pack_start(self.ent_notes, False, False, 0)

        act_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        btn_save = Gtk.Button(label=T("Сохранить", "Save"))
        btn_save.get_style_context().add_class("cal-accent-btn")
        btn_save.connect("clicked", lambda *_: self._save_form())
        self.btn_del = Gtk.Button(label=T("Удалить", "Delete"))
        self.btn_del.set_no_show_all(True)
        self.btn_del.get_style_context().add_class("cal-btn")
        self.btn_del.connect("clicked", lambda *_: self._delete_current())
        act_row.pack_start(btn_save, True, True, 0)
        act_row.pack_start(self.btn_del, False, False, 0)
        fbox.pack_start(act_row, False, False, 2)

        self.form_rev.add(fbox)
        box.pack_start(self.form_rev, False, False, 0)

        scw = Gtk.ScrolledWindow()
        scw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.agenda_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        scw.add(self.agenda_box)
        box.pack_start(scw, True, True, 0)
        return box

    def _make_event_card(self, ev, date_prefix=None):
        b = Gtk.Button()
        b.get_style_context().add_class("cal-btn")
        col = self._cat_color(ev.get("category", "personal"))
        tm = T("Весь день", "All day") if ev.get("all_day") else f'{ev.get("start_time","")}–{ev.get("end_time","")}'
        if date_prefix:
            tm = f"{date_prefix} · {tm}"
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        top = Gtk.Label(xalign=0); top.set_ellipsize(3)
        top.set_markup(f'<span foreground="{col}">●</span> <b>{GLib.markup_escape_text(ev["title"])}</b>')
        sub = Gtk.Label(xalign=0); sub.set_ellipsize(3)
        note_txt = f' — {ev["notes"]}' if ev.get("notes") else ""
        sub.set_markup(f'<span alpha="65%">{GLib.markup_escape_text(tm + note_txt)}</span>')
        vbox.pack_start(top, False, False, 0)
        vbox.pack_start(sub, False, False, 0)
        b.add(vbox)
        b.connect("clicked", lambda _, e=ev: self.load_event_to_form(e))
        return b

    def _rebuild_inspector(self):
        self.insp_header.set_markup(f"<b>{format_date_human(self.selected_date)}</b>")
        is_open = getattr(self, "_form_open", False)
        self.form_rev.set_reveal_child(is_open)
        self.btn_close_form.set_visible(is_open)
        self.btn_del.set_visible(is_open and self.editing_id is not None)

        for w in self.agenda_box.get_children(): self.agenda_box.remove(w)

        if self.search_q:
            lbl_s = Gtk.Label(label=T("РЕЗУЛЬТАТЫ ПОИСКА", "SEARCH RESULTS"), xalign=0)
            lbl_s.get_style_context().add_class("sec-title")
            self.agenda_box.pack_start(lbl_s, False, False, 0)
            for ev in self.store.smart_search(self.search_q)[0]:
                self.agenda_box.pack_start(self._make_event_card(ev, ev.get("date")), False, False, 0)
        else:
            lbl_d = Gtk.Label(label=T("НА ЭТОТ ДЕНЬ", "SELECTED DAY"), xalign=0)
            lbl_d.get_style_context().add_class("sec-title")
            self.agenda_box.pack_start(lbl_d, False, False, 0)
            day_evs = self.store.events_for_date(self.selected_date, respect_visibility=False)
            if not day_evs:
                empty = Gtk.Label(label=T("Событий нет", "No events"), xalign=0)
                empty.get_style_context().add_class("sec-title")
                self.agenda_box.pack_start(empty, False, False, 0)
            for ev in day_evs:
                self.agenda_box.pack_start(self._make_event_card(ev), False, False, 0)

            lbl_u = Gtk.Label(label=T("БЛИЖАЙШИЕ СОБЫТИЯ", "UPCOMING EVENTS"), xalign=0)
            lbl_u.get_style_context().add_class("sec-title")
            lbl_u.set_margin_top(10)
            self.agenda_box.pack_start(lbl_u, False, False, 0)
            upcoming = [(d, e) for d, e in self.store.upcoming_events(date.today(), days=21) if d >= date.today()]
            if not upcoming:
                emp_u = Gtk.Label(label=T("Пока пусто", "Nothing scheduled"), xalign=0)
                emp_u.get_style_context().add_class("sec-title")
                self.agenda_box.pack_start(emp_u, False, False, 0)
            for d, ev in upcoming[:8]:
                d_str = T("Сегодня", "Today") if d == date.today() else (T("Завтра", "Tomorrow") if d == date.today() + timedelta(days=1) else d.strftime("%d.%m"))
                self.agenda_box.pack_start(self._make_event_card(ev, d_str), False, False, 0)

        self.inspector.show_all()
        self.btn_close_form.set_visible(is_open)
        self.btn_del.set_visible(is_open and self.editing_id is not None)

    def close_editor(self):
        self._form_open = False; self.editing_id = None; self._rebuild_inspector()

    def start_new_event(self, start_t="10:00"):
        self._form_open = True; self.editing_id = None
        self.ent_title.set_text(""); self.chk_allday.set_active(False)
        self.ent_start.set_text(start_t)
        hh = min(23, int(start_t.split(":")[0]) + 1)
        self.ent_end.set_text(f"{hh:02d}:00"); self.ent_notes.set_text("")
        self._rebuild_inspector(); self.ent_title.grab_focus()

    def load_event_to_form(self, ev):
        self._form_open = True; self.editing_id = ev["id"]
        self.ent_title.set_text(ev.get("title", ""))
        self.cmb_cat.set_active_id(ev.get("category", "personal"))
        self.chk_allday.set_active(ev.get("all_day", False))
        self.ent_start.set_text(ev.get("start_time", "10:00"))
        self.ent_end.set_text(ev.get("end_time", "11:00"))
        self.cmb_rem.set_active_id(str(ev.get("reminder_min", 15)))
        self.cmb_rep.set_active_id(ev.get("repeat", "none"))
        self.ent_notes.set_text(ev.get("notes", ""))
        self._rebuild_inspector()

    def _save_form(self):
        title = self.ent_title.get_text().strip()
        if not title: return
        kw = dict(
        title=title, event_date=self.selected_date.isoformat(),
        start_time=self.ent_start.get_text().strip() or "10:00",
        end_time=self.ent_end.get_text().strip() or "11:00",
        all_day=self.chk_allday.get_active(),
        category=self.cmb_cat.get_active_id() or "personal",
        reminder_min=int(self.cmb_rem.get_active_id() or 15),
        repeat=self.cmb_rep.get_active_id() or "none",
        notes=self.ent_notes.get_text().strip()
        )
        if self.editing_id: self.store.update_event(self.editing_id, **kw)
        else: self.store.add_event(**kw)
        self._form_open = False; self.editing_id = None; self.refresh_all()

    def _confirm_delete(self, title_txt, body_markup, on_confirm):
        dlg = Gtk.Dialog(title=title_txt, transient_for=self, modal=True)
        dlg.set_decorated(False)
        dlg.set_resizable(False)
        dlg.get_style_context().add_class("cal-win")
        act_area = dlg.get_action_area()
        act_area.set_no_show_all(True)
        act_area.hide()
        area = dlg.get_content_area()
        area.set_spacing(0)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_margin_top(16); box.set_margin_bottom(14)
        box.set_margin_start(18); box.set_margin_end(18)

        lbl_t = Gtk.Label(xalign=0)
        lbl_t.set_markup(f'<span size="large"><b>{GLib.markup_escape_text(title_txt)}</b></span>')
        lbl_b = Gtk.Label(xalign=0)
        lbl_b.set_markup(body_markup)
        lbl_b.set_line_wrap(True)
        lbl_b.set_max_width_chars(38)
        lbl_b.set_opacity(0.85)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        b_cancel = Gtk.Button(label=T("Отмена", "Cancel"))
        b_cancel.get_style_context().add_class("cal-btn")
        b_cancel.connect("clicked", lambda *_: dlg.destroy())

        b_ok = Gtk.Button(label=T("Удалить", "Delete"))
        b_ok.get_style_context().add_class("cal-danger-btn")
        b_ok.connect("clicked", lambda *_: (dlg.destroy(), on_confirm()))

        btn_row.pack_end(b_ok, False, False, 0)
        btn_row.pack_end(b_cancel, False, False, 0)

        box.pack_start(lbl_t, False, False, 0)
        box.pack_start(lbl_b, False, False, 0)
        box.pack_start(btn_row, False, False, 4)
        area.add(box)
        dlg.show_all()

    def _ask_delete_category(self, cat):
        cnt = sum(1 for e in self.store.data.get("events", []) if e.get("category") == cat["id"])
        name = GLib.markup_escape_text(cat_label(cat))
        col = cat.get("color", self.acc)
        colored = f'<span foreground="{col}"><b>«{name}»</b></span>'
        msg = T(
            f"Удалить календарь {colored}? Событий внутри: {cnt} (они перейдут в первый оставшийся календарь).",
            f"Delete calendar {colored}? Events inside: {cnt} (they will move to the first remaining calendar)."
        )
        self._confirm_delete(
            T("Удалить календарь?", "Delete calendar?"),
            msg,
            lambda: (self.store.delete_category(cat["id"]), self._reload_cat_combo(), self.refresh_all())
        )

    def _delete_current(self):
        if self.editing_id:
            ev_id = self.editing_id
            title = self.ent_title.get_text().strip() or T("это событие", "this event")
            self._confirm_delete(
                T("Удалить событие?", "Delete event?"),
                T(f"Вы точно хотите удалить <b>«{GLib.markup_escape_text(title)}»</b>?", f"Are you sure you want to delete <b>«{GLib.markup_escape_text(title)}»</b>?"),
                lambda: (self.store.delete_event(ev_id), setattr(self, "_form_open", False), setattr(self, "editing_id", None), self.refresh_all())
            )

    def _on_cell_click(self, w, ev, d):
        self.select_date(d)
        if ev.type == Gdk.EventType._2BUTTON_PRESS: self.start_new_event()

    def _on_timed_click(self, w, ev, days_list, row_h):
        col_w = (w.get_allocated_width() - 54) / max(1, len(days_list))
        idx = max(0, min(len(days_list) - 1, int((ev.x - 54) // col_w)))
        hr = max(0, min(23, int(ev.y // row_h)))
        self.select_date(days_list[idx]); self.start_new_event(f"{hr:02d}:00")

    def select_date(self, d):
        same_month = (self.view_mode == "month" and d.year == self.view_date.year and d.month == self.view_date.month)
        self.selected_date = d; self.view_date = d
        if same_month and getattr(self, "_month_anim_to", None):
            self._month_anim_to(d); self._rebuild_inspector()
        else:
            self.refresh_all()

    def go_today(self): self.select_date(date.today())

    def step_month(self, delta):
        self.center_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT if delta > 0 else Gtk.StackTransitionType.SLIDE_RIGHT)
        m = self.view_date.month - 1 + delta
        y = self.view_date.year + m // 12; m = m % 12 + 1
        self.select_date(date(y, m, min(self.view_date.day, calendar.monthrange(y, m)[1])))

    def step_year(self, delta):
        self.center_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT if delta > 0 else Gtk.StackTransitionType.SLIDE_RIGHT)
        y = self.view_date.year + delta
        m = self.view_date.month
        self.select_date(date(y, m, min(self.view_date.day, calendar.monthrange(y, m)[1])))

    def _show_month_picker(self, btn):
        pop = Gtk.Popover.new(btn)
        pop.get_style_context().add_class("cal-pop")
        grid = Gtk.Grid(column_homogeneous=True, row_spacing=4, column_spacing=4)
        months = MONTHS_RU if get_lang() == "ru" else MONTHS_EN
        for idx, m_name in enumerate(months):
            mb = Gtk.Button(label=m_name)
            mb.get_style_context().add_class("cal-accent-btn" if (idx + 1) == self.view_date.month else "cal-btn")
            mb.connect("clicked", lambda _, m_num=idx + 1: (pop.popdown(), self.select_date(date(self.view_date.year, m_num, min(self.view_date.day, calendar.monthrange(self.view_date.year, m_num)[1])))))
            grid.attach(mb, idx % 3, idx // 3, 1, 1)
        pop.add(grid)
        pop.show_all()

    def step_period(self, delta):
        self.center_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT if delta > 0 else Gtk.StackTransitionType.SLIDE_RIGHT)
        if self.view_mode == "day": self.select_date(self.view_date + timedelta(days=delta))
        elif self.view_mode == "week": self.select_date(self.view_date + timedelta(weeks=delta))
        else:
            m = self.view_date.month - 1 + delta
            y = self.view_date.year + m // 12; m = m % 12 + 1
            self.select_date(date(y, m, min(self.view_date.day, calendar.monthrange(y, m)[1])))

    def _on_mode_click(self, btn, mode):
        if self.view_mode == mode: return
        self.view_mode = mode
        self.center_stack.set_transition_type(Gtk.StackTransitionType.NONE)
        for m_id, b in self.mode_btns.items():
            sc = b.get_style_context()
            sc.add_class("active") if m_id == self.view_mode else sc.remove_class("active")
        self.refresh_center()

    def _on_search(self, entry):
        self.search_q = entry.get_text().strip()
        if not self.search_q:
            self.highlight_ids = set()
            if getattr(self, "_search_pop", None): self._search_pop.popdown()
            self.refresh_center(); self._rebuild_inspector()
            return
        evs, cats = self.store.smart_search(self.search_q)
        self.highlight_ids = {e["id"] for e in evs}
        self.refresh_center()
        self._rebuild_inspector()
        self._show_search_suggestions(evs, cats)

    def _show_search_suggestions(self, evs, cats):
        if not getattr(self, "_search_pop", None):
            self._search_pop = Gtk.Popover.new(self.search_entry)
            self._search_pop.set_modal(False)
            self._search_pop.get_style_context().add_class("cal-pop")
            self._sug_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            self._sug_box.set_size_request(270, -1)
            self._search_pop.add(self._sug_box)
        for w in self._sug_box.get_children(): self._sug_box.remove(w)
        hdr_s = Gtk.Label(xalign=0)
        hdr_s.set_markup(f'<span foreground="{self.acc}">●</span> <span size="small" alpha="70%">{T("Найдено совпадений:", "Matches found:")} <b>{len(evs) + len(cats)}</b></span>')
        self._sug_box.pack_start(hdr_s, False, False, 1)
        if not evs and not cats:
            self._search_pop.popdown(); return
        if cats:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            for c in cats[:4]:
                tb = Gtk.Button()
                tb.get_style_context().add_class("cal-btn")
                tl = Gtk.Label()
                tl.set_markup(f'<span foreground="{c["color"]}">●</span> #{GLib.markup_escape_text(cat_label(c))}')
                tb.add(tl)
                tb.connect("clicked", lambda _, nm=cat_label(c): (self.search_entry.set_text(nm), self._search_pop.popdown()))
                row.pack_start(tb, False, False, 0)
            self._sug_box.pack_start(row, False, False, 2)
            if evs:
                sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
                sep.get_style_context().add_class("pop-sep")
                self._sug_box.pack_start(sep, False, False, 2)
        for ev in evs[:6]:
            sb = Gtk.Button()
            sb.get_style_context().add_class("sug-btn")
            col = self._cat_color(ev.get("category", "personal"))
            lbl = Gtk.Label(xalign=0); lbl.set_ellipsize(3)
            lbl.set_markup(f'<span foreground="{col}">●</span> <b>{GLib.markup_escape_text(ev["title"])}</b>  <span alpha="60%">{ev.get("date","")}</span>')
            sb.add(lbl)
            sb.connect("clicked", lambda _, e=ev: (self._search_pop.popdown(), self.select_date(date.fromisoformat(e["date"])), self.load_event_to_form(e)))
            self._sug_box.pack_start(sb, False, False, 0)
        self._sug_box.show_all()
        self._search_pop.popup()

    def refresh_center(self):
        old_children = list(self.center_stack.get_children())
        if self.view_mode == "month": view = self._build_month_view()
        elif self.view_mode == "week":
            mon = self.view_date - timedelta(days=self.view_date.weekday())
            view = self._build_timed_view([mon + timedelta(days=i) for i in range(7)])
        else: view = self._build_timed_view([self.view_date])
        view.show_all()
        self._stack_seq += 1
        name = f"v_{self._stack_seq}"
        self.center_stack.add_named(view, name)
        self.center_stack.set_visible_child_name(name)
        GLib.timeout_add(135, lambda: [self.center_stack.remove(c) for c in old_children] and False)

    def refresh_all(self):
        months = MONTHS_RU if get_lang() == "ru" else MONTHS_EN
        self.btn_month_lbl.set_label(months[self.view_date.month - 1])
        self.btn_year_lbl.set_label(str(self.view_date.year))
        for m_id, b in self.mode_btns.items():
            sc = b.get_style_context()
            sc.add_class("active") if m_id == self.view_mode else sc.remove_class("active")
        self._rebuild_sidebar(); self._sb_key = None; self.refresh_center(); self._rebuild_inspector()

    def _on_win_resize(self, w, ev):
        try:
            sw = self.sidebar.get_allocated_width()
            iw = self.inspector.get_allocated_width()
            with open("/tmp/spore-cal-geometry.log", "w") as lf:
                lf.write(f"win={ev.width}x{ev.height} sidebar={sw} inspector={iw}\n")
        except Exception:
            pass
        if ev.width == getattr(self, "_last_w", 0):
            return False
        self._last_w = ev.width
        if ev.width < 960:
            self.sb_rev.set_reveal_child(False)
            self.inspector.set_size_request(245, -1)
        else:
            self.sb_rev.set_reveal_child(True)
        self.sb_rev.set_hexpand(False)
        self.sb_rev.set_hexpand(False)
        self.inspector.set_size_request(295, -1)
        self.search_entry.set_width_chars(10 if ev.width < 840 else 16)
        return False

    def _poll_theme(self):
        try:
            mt = sum(os.path.getmtime(os.path.expanduser(f"~/.config/spore/{fn}")) for fn in ("theme.json", "appearance.json", "wallpaper.json") if os.path.exists(os.path.expanduser(f"~/.config/spore/{fn}")))
            if mt != self._theme_mtime:
                self._theme_mtime = mt
                self._on_theme_changed()
        except Exception:
            pass
        return True

    def _on_theme_changed(self):
        new_acc = get_theme_accent()
        if new_acc == self.acc:
            return
        self.acc = new_acc
        self.css_prov.load_from_data(build_css(self.tk).encode("utf-8"))
        try: self.set_icon_from_file(update_dynamic_app_icon())
        except Exception: pass
        for img_w, svg_n, sz in getattr(self, "_themed_icons", []):
            try:
                img_w.set_from_pixbuf(tint_svg_icon(svg_n, self.tk["colors"]["text"], sz))
            except Exception:
                pass
        try:
            acc_svg = open("/opt/spore/calendar/icons/plus.svg").read().replace("#eef2f0", self.acc)
            open("/tmp/spore-cal-plus-acc.svg", "w").write(acc_svg)
            pb_pa = GdkPixbuf.Pixbuf.new_from_file_at_scale("/tmp/spore-cal-plus-acc.svg", 14, 14, True)
            for child in self.btn_new_box.get_children():
                if isinstance(child, Gtk.Image):
                    child.set_from_pixbuf(pb_pa)
        except Exception:
            pass
        self.store.reload()
        self.refresh_all()

    def bring_to_front(self):
        self.deiconify()
        self.present_with_time(Gdk.CURRENT_TIME)
        return False

    def _setup_file_watch(self):
        f = Gio.File.new_for_path(CAL_FILE)
        self._mon = f.monitor_file(Gio.FileMonitorFlags.NONE, None)
        self._mon.connect("changed", lambda *_: (self.store.reload(), self.refresh_all()))
        tf = Gio.File.new_for_path(os.path.expanduser("~/.config/spore/theme.json"))
        self._tmon = tf.monitor_file(Gio.FileMonitorFlags.NONE, None)
        self._tmon.connect("changed", lambda *_: GLib.idle_add(self._on_theme_changed))

if __name__ == "__main__":
    try:
        out = subprocess.check_output(["pgrep", "-f", "[s]pore-calendar.py"], text=True)
        pids = [int(x) for x in out.split() if int(x) != os.getpid()]
        if pids:
            for pid in pids:
                os.kill(pid, signal.SIGUSR2)
            sys.exit(0)
    except Exception:
        pass
    app = SporeCalendarApp()
    app.show_all()
    Gtk.main()
