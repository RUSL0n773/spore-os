#!/usr/bin/env python3
import os
import sys
import math
import time
import uuid
import fcntl
import signal
import datetime
import subprocess
from zoneinfo import ZoneInfo

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf

ICONS_DIR = '/opt/spore/clock/icons'

def load_svg_pixbuf(name, size=14):
    try:
        fp = os.path.join(ICONS_DIR, name)
        with open(fp, "r", encoding="utf-8") as f:
            svg = f.read()
        if get_ui_mode() == "light":
            svg = svg.replace("#ffffff", "#141416").replace("#98989f", "#5c5c63").replace("#9ea3b0", "#5c5c63")
        loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
        loader.set_size(size, size)
        loader.write(svg.encode("utf-8"))
        loader.close()
        return loader.get_pixbuf()
    except Exception:
        return None

def svg_image(name, size=14):
    pb = load_svg_pixbuf(name, size)
    return Gtk.Image.new_from_pixbuf(pb) if pb else Gtk.Label(label='')

sys.path.insert(0, "/opt/spore/clock")
sys.path.insert(0, "/opt/spore/viget")
sys.path.insert(0, "/opt/spore/settings")

from clock_backend import (
    load_cfg, save_cfg, add_timer, toggle_timer, reset_timer,
    delete_timer, timer_remaining, CATALOG_CITIES
)
from sound_gen import list_sounds

APP_LOCK = "/tmp/spore-clock-ui.lock"
PID_FILE = "/tmp/spore-clock-ui.pid"

def get_spore_accent():
    try:
        from bar_core import get_theme
        th = get_theme()
        return th.get("accent", "#ff9f0a"), th.get("accent_f", (1.0, 0.62, 0.04))
    except Exception:
        return "#ff9f0a", (1.0, 0.62, 0.04)

def get_ui_mode():
    try:
        from settings_core import resolve_effective_ui_theme
        return resolve_effective_ui_theme()
    except Exception:
        return "dark"

def ensure_daemon():
    try:
        subprocess.Popen(
            [sys.executable, "/opt/spore/clock/clock_daemon.py"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True,
        )
    except Exception:
        pass

def send_daemon_sig(sig):
    try:
        out = subprocess.check_output(["pgrep", "-f", "[c]lock_daemon.py"], text=True)
        for line in out.strip().splitlines():
            os.kill(int(line.strip()), sig)
    except Exception:
        pass

def fmt_hms(sec):
    s = max(0, int(math.ceil(sec)))
    h, rem = divmod(s, 3600)
    m, ss = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{ss:02d}" if h > 0 else f"{m:02d}:{ss:02d}"

def build_css(accent, mode="dark"):
    is_light = (mode == "light")
    bg = "#f2f2f7" if is_light else "#141416"
    hdr_bg = "#e8e8ed" if is_light else "#1b1b1f"
    card = "#ffffff" if is_light else "#212126"
    pill = "#dcdce2" if is_light else "#2a2a30"
    seg_act = "#ffffff" if is_light else "#36363e"
    fg = "#0b0b0d" if is_light else "#f5f5f7"
    cta_fg = "#111317" if is_light else "#ffffff"
    dim = "#6e6e73" if is_light else "#98989f"
    brd = "rgba(0,0,0,0.09)" if is_light else "rgba(255,255,255,0.11)"
    shine = "inset 0 1px 0 rgba(255,255,255,0.65)" if is_light else "inset 0 1px 0 rgba(255,255,255,0.12)"

    return f"""
    window.spore-clock, window.spore-clock.background, window.spore-clock stack {{ background-color: {bg}; background-image: none; color: {fg}; font-family: "IBM Plex Sans", sans-serif; }}
    window.spore-clock label {{ color: {fg}; }}
    window.spore-clock label.dim {{ color: {dim}; }}
    window.spore-clock .cta-btn label, window.spore-clock .day-dot.on label {{ color: {cta_fg}; }}
    .hdr-bar {{ background-color: {hdr_bg}; border-bottom: 1px solid {brd}; padding: 8px 18px; }}
    .nav-capsule {{
        background-color: {pill}; border-radius: 11px; padding: 3px;
        border: 1px solid {brd};
    }}
    .nav-btn {{
        min-width: 0; min-height: 0; background: transparent; border: none; box-shadow: none;
        border-radius: 8px; padding: 5px 14px; color: {dim}; font-weight: 500; font-size: 12.5px;
        transition: all 140ms ease;
    }}
    .nav-btn:hover {{ color: {fg}; background-color: rgba(255,255,255,0.05); }}
    .nav-btn.active {{
        background-color: {seg_act}; color: {fg}; font-weight: 600;
        box-shadow: {shine}, 0 1px 3px rgba(0,0,0,0.28);
    }}
    .plus-btn {{
        min-width: 28px; min-height: 28px; padding: 0;
        background-color: {seg_act}; color: {fg}; border: 1px solid {brd};
        box-shadow: {shine}; border-radius: 14px;
        transition: all 140ms ease;
    }}
    .plus-btn:hover {{
        background-image: none; background-color: {accent}; border-color: {accent};
        box-shadow: 0 2px 8px rgba(0,0,0,0.35);
    }}
    .plus-btn:active {{ opacity: 0.82; }}
    .mac-card {{
        background-color: {card}; border: 1px solid {brd}; border-radius: 13px; padding: 7px 13px;
        box-shadow: {shine};
        transition: all 140ms ease;
    }}
    .mac-card:hover {{
        background-color: {seg_act}; border-color: rgba(255,255,255,0.22);
    }}
    .mini-card {{
        background-color: {card}; border: 1px solid {brd}; border-radius: 11px; padding: 3px 10px;
        box-shadow: {shine}; transition: all 130ms ease;
    }}
    .mini-card:hover {{
        background-color: {seg_act}; border-color: {accent};
    }}
    .mac-card.selected {{
        border: 1.5px solid {accent}; background-color: {seg_act};
    }}
    .day-dot {{
        min-width: 24px; min-height: 24px; padding: 0;
        background-color: {pill}; color: {dim}; border: 1px solid transparent; box-shadow: none;
        border-radius: 12px; font-size: 11px; font-weight: 600;
        transition: all 130ms ease;
    }}
    .day-dot:hover {{ color: {fg}; border-color: {brd}; }}
    .day-dot.on {{
        background-image: none; background-color: {accent}; color: #ffffff;
        box-shadow: {shine};
    }}
    .icon-del {{
        min-width: 24px; min-height: 24px; padding: 0;
        background-color: transparent; color: {dim}; border: 1px solid transparent; box-shadow: none;
        border-radius: 8px;
        transition: all 130ms ease;
    }}
    .icon-del:hover {{
        background-color: rgba(255,69,58,0.18); border-color: rgba(255,69,58,0.32);
    }}
    .picker-digit {{
        font-feature-settings: "tnum"; font-weight: 300; font-size: 44px; color: {fg};
        padding: 6px 10px; border-radius: 14px; background-color: {card};
        border: 1.5px solid {brd}; box-shadow: {shine};
        transition: all 140ms ease;
    }}
    .picker-digit:hover {{
        border-color: {accent}; background-color: {seg_act};
        box-shadow: {shine}, 0 0 12px rgba(160,160,180,0.16);
    }}
    .picker-sep {{ font-weight: 300; font-size: 36px; color: {dim}; }}
    .chip-btn {{
        min-width: 0; min-height: 0; background-color: {card}; color: {fg};
        border: 1px solid {brd}; box-shadow: {shine}; border-radius: 10px;
        padding: 4px 10px; font-size: 11.5px; font-weight: 500;
        transition: all 130ms ease;
    }}
    .chip-btn:hover {{
        background-color: {seg_act}; border-color: {accent}; color: {accent};
    }}
    .chip-btn:active {{ opacity: 0.8; }}
    .cta-btn {{
        min-width: 128px; min-height: 36px; background-color: {accent}; color: #ffffff;
        border: none; box-shadow: {shine}, 0 3px 10px rgba(0,0,0,0.32);
        border-radius: 18px; padding: 7px 26px; font-size: 13.5px; font-weight: 600;
        transition: all 140ms ease;
    }}
    .cta-btn:hover {{ opacity: 0.92; }}
    .cta-btn:active {{ opacity: 0.78; }}
    button, button:focus, button:active {{
        outline: none; outline-width: 0; -gtk-outline-radius: 99px;
    }}
    .circle-btn {{
        min-width: 54px; min-height: 54px; padding: 0;
        background-image: none; background-color: {seg_act}; color: {fg};
        border: 1.5px solid {brd};
        box-shadow: {shine}, 0 2px 8px rgba(0,0,0,0.25);
        border-radius: 27px; -gtk-outline-radius: 27px;
        font-size: 11.5px; font-weight: 600;
        transition: all 140ms ease;
    }}
    .circle-btn:hover {{ background-color: {pill}; }}
    .circle-btn.accent {{
        background-color: rgba(48, 209, 88, 0.20); color: #32d74b;
        border: 1.5px solid rgba(50, 215, 75, 0.45);
    }}
    .circle-btn.accent:hover {{ background-color: rgba(48, 209, 88, 0.30); }}
    .circle-btn.danger {{
        background-color: rgba(255, 69, 58, 0.20); color: #ff453a;
        border: 1.5px solid rgba(255, 69, 58, 0.45);
    }}
    .circle-btn.danger:hover {{ background-color: rgba(255, 69, 58, 0.30); }}
    .tnum-hero {{ font-feature-settings: "tnum"; font-weight: 300; font-size: 52px; color: {fg}; }}
    .tnum-card {{ font-feature-settings: "tnum"; font-weight: 400; font-size: 22px; color: {fg}; }}
    .dim {{ color: {dim}; font-size: 11.5px; }}
    .ring-toast {{ background-color: {accent}; color: #ffffff; border-radius: 12px; padding: 8px 14px; }}
    switch {{
        background-color: {pill}; border: 1px solid {brd}; border-radius: 99px;
        min-width: 42px; min-height: 24px; box-shadow: none;
    }}
    switch:checked {{
        background-image: none; background-color: {accent}; border-color: {accent};
    }}
    switch slider {{
        background-color: #ffffff; border-radius: 99px; min-width: 18px; min-height: 18px;
        margin: 2px; box-shadow: 0 1px 3px rgba(0,0,0,0.3);
    }}
    scrolledwindow, scrolledwindow border, viewport {{ background: transparent; border: none; box-shadow: none; }}
    scrollbar {{ background: transparent; border: none; }}
    scrollbar trough {{ background: transparent; border: none; margin: 6px 2px 12px 0px; }}
    scrollbar slider {{
        min-width: 5px; min-height: 28px; border-radius: 99px;
        background-color: rgba(150, 150, 160, 0.35); border: none;
    }}
    scrollbar slider:hover {{ background-color: rgba(150, 150, 160, 0.65); }}
    dialog, messagedialog {{ background-color: {bg}; color: {fg}; font-family: "IBM Plex Sans", sans-serif; }}
    dialog entry, dialog combobox button {{
        background-color: {card}; color: {fg}; border: 1px solid {brd};
        border-radius: 10px; padding: 6px 10px; box-shadow: none;
    }}
    .dlg-digit {{
        font-feature-settings: "tnum"; font-weight: 300; font-size: 38px; color: {fg};
        padding: 4px 12px; border-radius: 12px; background-color: {card};
        border: 1px solid {brd}; box-shadow: {shine};
    }}
    """

class SporeClockApp(Gtk.Window):
    def __init__(self, initial_tab="timer"):
        super().__init__(title="Часы")
        self.get_style_context().add_class("spore-clock")
        self.set_default_size(595, 334)
        self.set_size_request(595, 334)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        app_pb = load_svg_pixbuf("app-clock.svg", 48)
        if app_pb:
            self.set_icon(app_pb)

        self.accent_hex, self.accent_f = get_spore_accent()
        self.ui_mode = get_ui_mode()
        self.css_prov = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), self.css_prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self.reload_theme()

        self.cur_tab = initial_tab
        self.selected_city_idx = 0
        self.world_offset = 0.0
        self.world_target_offset = 0.0
        self.scroll_alpha = 0.0
        self.anim_hr_ang = None
        self.anim_min_ang = None
        self.anim_night_f = 1.0
        self.anim_fade = 1.0
        self.pick_hour = 0
        self.pick_min = 5
        self.pick_sec = 0
        _sw = load_cfg().get("stopwatch", {})
        self.sw_running = bool(_sw.get("running", False))
        self.sw_elapsed = float(_sw.get("elapsed", 0.0))
        self.sw_last_ts = float(_sw.get("start_ts", time.time()))
        self.sw_laps = []

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        hdr.get_style_context().add_class("hdr-bar")
        root.pack_start(hdr, False, False, 0)

        spacer = Gtk.Box()
        spacer.set_size_request(28, -1)
        hdr.pack_start(spacer, False, False, 0)

        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        nav.get_style_context().add_class("nav-capsule")
        nav.set_halign(Gtk.Align.CENTER)
        nav.set_valign(Gtk.Align.CENTER)
        hdr.pack_start(nav, True, True, 0)

        self.tab_btns = {}
        for tid, title in [("world", "Мировые часы"), ("alarm", "Будильник"), ("stopwatch", "Секундомер"), ("timer", "Таймер")]:
            b = Gtk.Button(label=title)
            b.get_style_context().add_class("nav-btn")
            b.connect("clicked", lambda _, k=tid: self.switch_tab(k))
            nav.pack_start(b, False, False, 0)
            self.tab_btns[tid] = b

        self.plus_btn = Gtk.Button()
        self.plus_btn.set_always_show_image(True)
        self.plus_btn.set_image(svg_image("plus.svg", 14))
        self.plus_btn.get_style_context().add_class("plus-btn")
        self.plus_btn.set_valign(Gtk.Align.CENTER)
        self.plus_btn.connect("clicked", self._on_plus_clicked)
        hdr.pack_start(self.plus_btn, False, False, 0)

        self.ring_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.ring_box.get_style_context().add_class("ring-toast")
        self.ring_box.set_margin_start(18)
        self.ring_box.set_margin_end(18)
        self.ring_box.set_margin_top(10)
        self.ring_lbl = Gtk.Label(label="")
        self.ring_lbl.set_xalign(0)
        self.ring_box.pack_start(self.ring_lbl, True, True, 0)
        for txt, sig in [("+5 мин", signal.SIGUSR2), ("Стоп", signal.SIGUSR1)]:
            btn = Gtk.Button(label=txt)
            btn.get_style_context().add_class("chip-btn")
            btn.connect("clicked", lambda _, s=sig: send_daemon_sig(s))
            self.ring_box.pack_start(btn, False, False, 0)
        root.pack_start(self.ring_box, False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_homogeneous(True)
        self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.stack.set_transition_duration(220)
        root.pack_start(self.stack, True, True, 0)

        self.stack.add_named(self._build_world_page(), "world")
        self.stack.add_named(self._build_alarm_page(), "alarm")
        self.stack.add_named(self._build_stopwatch_page(), "stopwatch")
        self.stack.add_named(self._build_timer_page(), "timer")

        self.ring_box.set_no_show_all(True)
        self.show_all()
        self.switch_tab(initial_tab)
        GLib.timeout_add(30, self._on_tick)

    def reload_theme(self):
        self.accent_hex, self.accent_f = get_spore_accent()
        self.ui_mode = get_ui_mode()
        self._theme_sig = (self.accent_hex, self.ui_mode)
        self.css_prov.load_from_data(build_css(self.accent_hex, self.ui_mode).encode("utf-8"))
        if hasattr(self, "plus_btn"):
            self.plus_btn.set_image(svg_image("plus.svg", 14))
            self._refresh_world_list()
            self._refresh_alarm_list()
            self._refresh_recent_timers()
            self.world_dial.queue_draw()
            self.timer_ring.queue_draw()

    def switch_tab(self, tab_id):
        self.cur_tab = tab_id
        self.stack.set_visible_child_name(tab_id)
        GLib.idle_add(lambda: (self.resize(595, 334), False)[1])
        for k, b in self.tab_btns.items():
            ctx = b.get_style_context()
            ctx.add_class("active") if k == tab_id else ctx.remove_class("active")
        vis = tab_id in ("world", "alarm")
        self.plus_btn.set_opacity(1.0 if vis else 0.0)
        self.plus_btn.set_sensitive(vis)

    def _on_plus_clicked(self, _):
        if self.cur_tab == "world":
            self._open_add_city_dialog()
        elif self.cur_tab == "alarm":
            self._open_add_alarm_dialog()
        elif self.cur_tab == "timer":
            timers = load_cfg().get("timers", [])
            if timers and not self.timer_mode_force_setup:
                rem = fmt_hms(timer_remaining(timers[0]))
                if not self._confirm_replace_timer(f"Сейчас идёт таймер ({rem}). Сбросить его и задать новый?"):
                    return
                self._on_primary_timer_del(None)
            self.timer_mode_force_setup = True
            self._sync_timer_view()

    def _build_world_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=20)
        box.set_margin_start(14)
        box.set_margin_end(18)
        box.set_margin_top(12)
        box.set_margin_bottom(14)

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        left.set_valign(Gtk.Align.CENTER)
        self.world_dial = Gtk.DrawingArea()
        self.world_dial.set_size_request(192, 192)
        self.world_dial.connect("draw", self._draw_world_dial)
        left.pack_start(self.world_dial, False, False, 0)

        self.world_city_title = Gtk.Label(label="Амстердам")
        self.world_city_title.get_style_context().add_class("tnum-card")
        left.pack_start(self.world_city_title, False, False, 0)

        self.world_city_sub = Gtk.Label(label="")
        self.world_city_sub.get_style_context().add_class("dim")
        left.pack_start(self.world_city_sub, False, False, 0)
        box.pack_start(left, False, False, 4)

        list_wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        list_wrap.set_valign(Gtk.Align.CENTER)

        eb_list = Gtk.EventBox()
        eb_list.add_events(Gdk.EventMask.SCROLL_MASK)
        eb_list.connect("scroll-event", self._on_world_scroll)
        self.world_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        eb_list.add(self.world_list)
        list_wrap.pack_start(eb_list, True, True, 0)

        self.world_scrollbar = Gtk.DrawingArea()
        self.world_scrollbar.set_size_request(4, 240)
        self.world_scrollbar.set_valign(Gtk.Align.CENTER)
        self.world_scrollbar.connect("draw", self._draw_world_scrollbar)
        list_wrap.pack_start(self.world_scrollbar, False, False, 0)

        box.pack_start(list_wrap, True, True, 0)

        self._refresh_world_list()
        return box

    def _open_add_city_dialog(self):
        dlg = Gtk.Dialog(title="Добавить город", transient_for=self, flags=Gtk.DialogFlags.MODAL)
        dlg.set_default_size(300, -1)
        box = dlg.get_content_area()
        box.set_spacing(12)
        box.set_margin_start(18)
        box.set_margin_end(18)
        box.set_margin_top(14)
        box.set_margin_bottom(14)

        lbl = Gtk.Label(label="Выберите город для мировых часов")
        lbl.set_xalign(0)
        lbl.get_style_context().add_class("dim")
        combo = Gtk.ComboBoxText()
        for c in CATALOG_CITIES:
            combo.append_text(f"{c['name']} ({c['code']})")
        combo.set_active(0)

        acts = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        acts.set_halign(Gtk.Align.END)
        b_can = Gtk.Button(label="Отмена")
        b_can.get_style_context().add_class("chip-btn")
        b_can.connect("clicked", lambda _: dlg.response(Gtk.ResponseType.CANCEL))
        b_ok = Gtk.Button(label="Добавить")
        b_ok.get_style_context().add_class("cta-btn")
        b_ok.connect("clicked", lambda _: dlg.response(Gtk.ResponseType.OK))
        acts.pack_start(b_can, False, False, 0)
        acts.pack_start(b_ok, False, False, 0)

        box.add(lbl)
        box.add(combo)
        box.add(acts)
        dlg.show_all()
        if dlg.run() == Gtk.ResponseType.OK:
            cand = CATALOG_CITIES[combo.get_active()]
            cfg = load_cfg()
            if not any(c["tz"] == cand["tz"] for c in cfg["cities"]):
                cfg["cities"].append(dict(cand))
                save_cfg(cfg)
                self._refresh_world_list()
        dlg.destroy()

    def _select_city(self, idx):
        if self.selected_city_idx != idx:
            self.selected_city_idx = idx
            self.anim_fade = 0.0
            self._refresh_world_list()
            self.world_dial.queue_draw()

    def _on_world_scroll(self, _, ev):
        total = len(load_cfg().get("cities", []))
        if total <= 4:
            return
        d = -1.0 if ev.direction == Gdk.ScrollDirection.UP else 1.0
        self.world_target_offset = max(0.0, min(float(total - 4), self.world_target_offset + d))
        self.scroll_alpha = 1.0

    def _draw_world_scrollbar(self, widget, cr):
        total = len(load_cfg().get("cities", []))
        if total <= 4 or self.scroll_alpha <= 0.02:
            return
        w, h = widget.get_allocated_width(), widget.get_allocated_height()
        frac_vis = 4.0 / float(total)
        bar_h = max(28.0, h * frac_vis)
        max_travel = h - bar_h
        pos_f = self.world_offset / max(1.0, float(total - 4))
        y = max_travel * pos_f

        cr.set_source_rgba(0.65, 0.67, 0.72, 0.55 * self.scroll_alpha)
        r = w / 2.0
        cr.arc(r, y + r, r, math.pi, 2 * math.pi)
        cr.arc(r, y + bar_h - r, r, 0, math.pi)
        cr.close_path()
        cr.fill()

    def _refresh_world_list(self):
        for ch in self.world_list.get_children():
            self.world_list.remove(ch)
        cfg = load_cfg()
        cities = cfg.get("cities", [])
        max_off = float(max(0, len(cities) - 4))
        self.world_target_offset = max(0.0, min(max_off, self.world_target_offset))
        self.world_offset = max(0.0, min(max_off, self.world_offset))
        self.world_rows = []
        start_i = int(round(self.world_offset))
        for idx in range(start_i, min(len(cities), start_i + 4)):
            c = cities[idx]
            eb = Gtk.EventBox()
            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            card.get_style_context().add_class("mac-card")
            if idx == self.selected_city_idx:
                card.get_style_context().add_class("selected")
            eb.add(card)

            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            nl = Gtk.Label(label=c["name"])
            nl.set_xalign(0)
            sl = Gtk.Label(label="")
            sl.set_xalign(0)
            sl.get_style_context().add_class("dim")
            vb.pack_start(nl, False, False, 0)
            vb.pack_start(sl, False, False, 0)
            card.pack_start(vb, True, True, 0)

            tl = Gtk.Label(label="00:00")
            tl.get_style_context().add_class("tnum-card")
            card.pack_start(tl, False, False, 4)

            db = Gtk.Button()
            db.set_always_show_image(True)
            db.set_image(svg_image("close.svg", 12))
            db.get_style_context().add_class("icon-del")
            db.set_valign(Gtk.Align.CENTER)
            db.connect("clicked", lambda _, e=eb, tz=c["tz"]: (e.set_opacity(0.25), GLib.timeout_add(160, lambda: (self._del_city(tz), False)[1])))
            card.pack_start(db, False, False, 0)

            eb.connect("button-press-event", lambda _, __, i=idx: self._select_city(i))
            self.world_list.pack_start(eb, False, False, 0)
            self.world_rows.append((idx, tl, sl, card))
        self.world_list.show_all()

    def _del_city(self, tz):
        cfg = load_cfg()
        if len(cfg["cities"]) > 1:
            cfg["cities"] = [c for c in cfg["cities"] if c["tz"] != tz]
            save_cfg(cfg)
            self.selected_city_idx = 0
            self.world_offset = 0.0
            self.world_target_offset = 0.0
            self.scroll_alpha = 0.0
            self._refresh_world_list()

    def _draw_world_dial(self, widget, cr):
        w, h = widget.get_allocated_width(), widget.get_allocated_height()
        cx, cy = w / 2.0, h / 2.0
        r = min(w, h) / 2.0 - 4.0

        cfg = load_cfg()
        cities = cfg.get("cities", [])
        city = cities[min(self.selected_city_idx, max(0, len(cities) - 1))] if cities else {"code": "ЛОК", "tz": "UTC"}
        try:
            now = datetime.datetime.now(ZoneInfo(city["tz"]))
        except Exception:
            now = datetime.datetime.now()

        local_now = datetime.datetime.now().astimezone()
        try:
            dh = int(round((now.utcoffset().total_seconds() - local_now.utcoffset().total_seconds()) / 3600))
        except Exception:
            dh = 0
        diff_txt = f"{'+' if dh >= 0 else ''}{dh} Ч"
        code_txt = city.get("code", city.get("name", "")[:3].upper())

        target_night = 1.0 if (now.hour < 6 or now.hour >= 20) else 0.0
        self.anim_night_f += (target_night - self.anim_night_f) * 0.16
        nf = self.anim_night_f

        # Круглый фон (белый днём, угольный ночью — с плавным переходом)
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        cr.set_source_rgb(0.96 + (0.07 - 0.96) * nf, 0.96 + (0.07 - 0.96) * nf, 0.98 + (0.09 - 0.98) * nf)
        cr.fill()

        cr.set_line_width(1.2)
        cr.set_source_rgba(nf, nf, nf, 0.14)
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        cr.stroke()

        fg_v = 0.08 + (0.94 - 0.08) * nf
        fg = (fg_v, fg_v, min(1.0, fg_v + 0.02))

        # 60 минутных и часовых рисок по кругу
        for i in range(60):
            a = i * math.pi / 30.0 - math.pi / 2.0
            is_hr = (i % 5 == 0)
            r_in = r - (11.0 if is_hr else 6.5)
            r_out = r - 3.5
            cr.set_line_width(2.2 if is_hr else 1.1)
            cr.set_source_rgba(*fg, 0.9 if is_hr else 0.45)
            cr.move_to(cx + math.cos(a) * r_in, cy + math.sin(a) * r_in)
            cr.line_to(cx + math.cos(a) * r_out, cy + math.sin(a) * r_out)
            cr.stroke()

        # Цифры 1..12
        cr.set_source_rgb(*fg)
        cr.select_font_face("IBM Plex Sans", 0, 1)
        cr.set_font_size(14.5)
        r_num = r - 23.0
        for num in range(1, 13):
            a = num * math.pi / 6.0 - math.pi / 2.0
            txt = str(num)
            ext = cr.text_extents(txt)
            nx = cx + math.cos(a) * r_num - ext.width / 2.0 - ext.x_bearing
            ny = cy + math.sin(a) * r_num + ext.height / 2.0
            cr.move_to(nx, ny)
            cr.show_text(txt)

        # Код города сверху (АМС) и разница во времени снизу (+0 Ч)
        cr.set_source_rgba(*fg, 0.58)
        cr.set_font_size(11.5)
        e_code = cr.text_extents(code_txt)
        cr.move_to(cx - e_code.width / 2.0 - e_code.x_bearing, cy - r * 0.25)
        cr.show_text(code_txt)

        e_diff = cr.text_extents(diff_txt)
        cr.move_to(cx - e_diff.width / 2.0 - e_diff.x_bearing, cy + r * 0.34)
        cr.show_text(diff_txt)

        # Плавный полёт часовой и минутной стрелок
        tgt_hr = ((now.hour % 12) + now.minute / 60.0) * math.pi / 6.0 - math.pi / 2.0
        tgt_min = (now.minute + now.second / 60.0) * math.pi / 30.0 - math.pi / 2.0
        if self.anim_hr_ang is None:
            self.anim_hr_ang, self.anim_min_ang = tgt_hr, tgt_min
        else:
            dh = (tgt_hr - self.anim_hr_ang + math.pi) % (2 * math.pi) - math.pi
            dm = (tgt_min - self.anim_min_ang + math.pi) % (2 * math.pi) - math.pi
            self.anim_hr_ang += dh * 0.22
            self.anim_min_ang += dm * 0.22

        cr.set_line_cap(1)
        cr.set_source_rgb(*fg)
        for ang, ln, lw in [(self.anim_hr_ang, r * 0.48, 3.8), (self.anim_min_ang, r * 0.72, 2.5)]:
            cr.set_line_width(lw)
            cr.move_to(cx, cy)
            cr.line_to(cx + math.cos(ang) * ln, cy + math.sin(ang) * ln)
            cr.stroke()

        # Акцентная секундная стрелка
        sa = (now.second + now.microsecond / 1e6) * math.pi / 30.0 - math.pi / 2.0
        cr.set_source_rgb(*self.accent_f)
        cr.set_line_width(1.5)
        cr.move_to(cx - math.cos(sa) * 14, cy - math.sin(sa) * 14)
        cr.line_to(cx + math.cos(sa) * (r * 0.80), cy + math.sin(sa) * (r * 0.80))
        cr.stroke()

        cr.arc(cx, cy, 3.6, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgb(0.96, 0.96, 0.98) if nf < 0.5 else cr.set_source_rgb(0.08, 0.08, 0.1)
        cr.arc(cx, cy, 1.4, 0, 2 * math.pi)
        cr.fill()

    def _build_alarm_page(self):
        sc = Gtk.ScrolledWindow()
        sc.set_shadow_type(Gtk.ShadowType.NONE)
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sc.set_min_content_height(10)
        self.alarm_flow = Gtk.FlowBox()
        self.alarm_flow.set_valign(Gtk.Align.START)
        self.alarm_flow.set_homogeneous(True)
        self.alarm_flow.set_max_children_per_line(2)
        self.alarm_flow.set_min_children_per_line(2)
        self.alarm_flow.set_column_spacing(10)
        self.alarm_flow.set_row_spacing(8)
        self.alarm_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.alarm_flow.set_margin_start(20)
        self.alarm_flow.set_margin_end(20)
        self.alarm_flow.set_margin_top(8)
        self.alarm_flow.set_margin_bottom(20)
        sc.add(self.alarm_flow)
        self._refresh_alarm_list()
        return sc

    def _open_add_alarm_dialog(self):
        dlg = Gtk.Dialog(title="Новый будильник", transient_for=self, flags=Gtk.DialogFlags.MODAL)
        dlg.set_default_size(320, -1)
        box = dlg.get_content_area()
        box.set_spacing(12)
        box.set_margin_start(18)
        box.set_margin_end(18)
        box.set_margin_top(12)
        box.set_margin_bottom(14)

        state = {"h": 8, "m": 0, "days": set()}

        hint = Gtk.Label(label="Колесо мыши над цифрами")
        hint.get_style_context().add_class("dim")
        box.add(hint)

        t_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        t_row.set_halign(Gtk.Align.CENTER)
        lh = Gtk.Label(label="08")
        lh.get_style_context().add_class("dlg-digit")
        ebh = Gtk.EventBox()
        ebh.add_events(Gdk.EventMask.SCROLL_MASK)
        ebh.add(lh)
        ebh.connect("scroll-event", lambda _, e: (state.update(h=(state["h"] + (1 if e.direction == Gdk.ScrollDirection.UP else -1)) % 24), lh.set_text(f"{state['h']:02d}")))

        sep = Gtk.Label(label=":")
        sep.get_style_context().add_class("picker-sep")

        lm = Gtk.Label(label="00")
        lm.get_style_context().add_class("dlg-digit")
        ebm = Gtk.EventBox()
        ebm.add_events(Gdk.EventMask.SCROLL_MASK)
        ebm.add(lm)
        ebm.connect("scroll-event", lambda _, e: (state.update(m=(state["m"] + (5 if e.direction == Gdk.ScrollDirection.UP else -5)) % 60), lm.set_text(f"{state['m']:02d}")))

        t_row.pack_start(ebh, False, False, 0)
        t_row.pack_start(sep, False, False, 0)
        t_row.pack_start(ebm, False, False, 0)
        box.add(t_row)

        # Дни повтора
        d_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        d_row.set_halign(Gtk.Align.CENTER)
        for di, dt in enumerate(["П", "В", "С", "Ч", "П", "С", "В"]):
            db = Gtk.Button(label=dt)
            db.get_style_context().add_class("day-dot")
            def _tog_d(btn, i=di):
                if i in state["days"]:
                    state["days"].remove(i)
                    btn.get_style_context().remove_class("on")
                else:
                    state["days"].add(i)
                    btn.get_style_context().add_class("on")
            db.connect("clicked", _tog_d)
            d_row.pack_start(db, False, False, 0)
        box.add(d_row)

        ent = Gtk.Entry()
        ent.set_placeholder_text("Подпись (например, Подъём)")
        box.add(ent)

        # Выбор рингтона + кнопка предпрослушивания
        snd_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        snd = Gtk.ComboBoxText()
        sounds = list_sounds()
        for sn, _ in sounds:
            snd.append_text(sn)
        snd.set_active(0)

        b_prev = Gtk.Button()
        b_prev.set_always_show_image(True)
        b_prev.set_image(svg_image("play.svg", 11))
        b_prev.get_style_context().add_class("plus-btn")
        def _preview_snd(_):
            name = snd.get_active_text() or "Radar"
            path = next((fp for sn, fp in sounds if sn == name), None)
            if path:
                subprocess.Popen(["pw-play", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        b_prev.connect("clicked", _preview_snd)

        snd_row.pack_start(snd, True, True, 0)
        snd_row.pack_start(b_prev, False, False, 0)
        box.add(snd_row)

        acts = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        acts.set_halign(Gtk.Align.END)
        b_can = Gtk.Button(label="Отмена")
        b_can.get_style_context().add_class("chip-btn")
        b_can.connect("clicked", lambda _: dlg.response(Gtk.ResponseType.CANCEL))
        b_ok = Gtk.Button(label="Сохранить")
        b_ok.get_style_context().add_class("cta-btn")
        b_ok.connect("clicked", lambda _: dlg.response(Gtk.ResponseType.OK))
        acts.pack_start(b_can, False, False, 0)
        acts.pack_start(b_ok, False, False, 0)
        box.add(acts)

        dlg.show_all()
        if dlg.run() == Gtk.ResponseType.OK:
            cfg = load_cfg()
            cfg["alarms"].append({
                "id": str(uuid.uuid4())[:8],
                "hour": state["h"],
                "minute": state["m"],
                "label": ent.get_text().strip() or "Будильник",
                "days": sorted(state["days"]),
                "enabled": True,
                "sound": snd.get_active_text() or "Radar",
                "snooze_until": 0,
            })
            save_cfg(cfg)
            self._refresh_alarm_list()
        dlg.destroy()

    def _refresh_alarm_list(self):
        for ch in self.alarm_flow.get_children():
            self.alarm_flow.remove(ch)
        cfg = load_cfg()
        dnames = ["П", "В", "С", "Ч", "П", "С", "В"]
        for a in cfg.get("alarms", []):
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            card.get_style_context().add_class("mac-card")

            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            tl = Gtk.Label(label=f"{int(a['hour']):02d}:{int(a['minute']):02d}")
            tl.set_xalign(0)
            tl.get_style_context().add_class("tnum-card")

            del_b = Gtk.Button()
            del_b.set_always_show_image(True)
            del_b.set_image(svg_image("close.svg", 12))
            del_b.get_style_context().add_class("icon-del")
            del_b.set_valign(Gtk.Align.CENTER)
            del_b.connect("clicked", lambda _, c=card, aid=a["id"]: (c.set_opacity(0.25), GLib.timeout_add(160, lambda: (self._del_alarm(aid), False)[1])))

            sw = Gtk.Switch()
            sw.set_active(bool(a.get("enabled")))
            sw.set_valign(Gtk.Align.CENTER)
            sw.connect("notify::active", lambda w, _, aid=a["id"]: self._toggle_alarm(aid, w.get_active()))

            top.pack_start(tl, True, True, 0)
            top.pack_start(del_b, False, False, 0)
            top.pack_start(sw, False, False, 0)

            sub = Gtk.Label(label=f"{a.get('label', 'Будильник')} · {a.get('sound', 'Radar')}")
            sub.set_xalign(0)
            sub.get_style_context().add_class("dim")

            bot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
            bot.set_halign(Gtk.Align.START)
            for di, dt in enumerate(dnames):
                b = Gtk.Button(label=dt)
                b.get_style_context().add_class("day-dot")
                if di in a.get("days", []):
                    b.get_style_context().add_class("on")
                b.connect("clicked", lambda _, aid=a["id"], i=di: self._toggle_alarm_day(aid, i))
                bot.pack_start(b, False, False, 0)

            card.pack_start(top, False, False, 0)
            card.pack_start(sub, False, False, 0)
            card.pack_start(bot, False, False, 2)
            self.alarm_flow.add(card)
        self.alarm_flow.show_all()

    def _toggle_alarm(self, aid, st):
        cfg = load_cfg()
        for a in cfg["alarms"]:
            if a["id"] == aid:
                a["enabled"], a["snooze_until"] = bool(st), 0
        save_cfg(cfg)

    def _toggle_alarm_day(self, aid, di):
        cfg = load_cfg()
        for a in cfg["alarms"]:
            if a["id"] == aid:
                ds = set(a.get("days", []))
                ds.remove(di) if di in ds else ds.add(di)
                a["days"] = sorted(ds)
        save_cfg(cfg)
        self._refresh_alarm_list()

    def _del_alarm(self, aid):
        cfg = load_cfg()
        cfg["alarms"] = [a for a in cfg["alarms"] if a["id"] != aid]
        save_cfg(cfg)
        self._refresh_alarm_list()

    def _build_stopwatch_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        box.set_margin_start(18)
        box.set_margin_end(18)
        box.set_margin_top(12)
        box.set_margin_bottom(14)

        # Левая колонка: крупное время + две круглые кнопки
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        left.set_valign(Gtk.Align.CENTER)
        left.set_size_request(220, -1)

        self.sw_lbl = Gtk.Label(label="00:00.00")
        self.sw_lbl.get_style_context().add_class("tnum-hero")
        left.pack_start(self.sw_lbl, False, False, 0)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=22)
        row.set_halign(Gtk.Align.CENTER)
        self.sw_lap_btn = Gtk.Button(label="Круг")
        self.sw_lap_btn.set_can_focus(False)
        self.sw_lap_btn.get_style_context().add_class("circle-btn")
        self.sw_lap_btn.connect("clicked", self._on_sw_lap_reset)

        self.sw_start_btn = Gtk.Button(label="Старт")
        self.sw_start_btn.set_can_focus(False)
        self.sw_start_btn.get_style_context().add_class("circle-btn")
        self.sw_start_btn.get_style_context().add_class("accent")
        self.sw_start_btn.connect("clicked", self._on_sw_start_stop)

        row.pack_start(self.sw_lap_btn, False, False, 0)
        row.pack_start(self.sw_start_btn, False, False, 0)
        left.pack_start(row, False, False, 0)
        box.pack_start(left, False, False, 0)

        # Правая колонка: живая инфа (текущий / лучший / средний круг) + список кругов
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        box.pack_start(right, True, True, 0)

        stats_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        stats_card.get_style_context().add_class("mac-card")
        stats_card.set_homogeneous(True)

        def _make_stat(title):
            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            t = Gtk.Label(label=title)
            t.get_style_context().add_class("dim")
            v = Gtk.Label(label="—")
            v.set_markup('<span font_features="tnum" size="small" weight="bold">—</span>')
            vb.pack_start(t, False, False, 0)
            vb.pack_start(v, False, False, 0)
            stats_card.pack_start(vb, True, True, 0)
            return v

        self.sw_stat_cur = _make_stat("Текущий")
        self.sw_stat_best = _make_stat("Лучший")
        self.sw_stat_avg = _make_stat("Средний")
        right.pack_start(stats_card, False, False, 0)

        sc = Gtk.ScrolledWindow()
        sc.set_shadow_type(Gtk.ShadowType.NONE)
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sc.set_overlay_scrolling(True)
        self.sw_laps_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        sc.add(self.sw_laps_box)
        right.pack_start(sc, True, True, 0)

        if not self.sw_running:
            cfg = load_cfg()
            cfg["stopwatch"] = {"running": False, "elapsed": 0.0, "start_ts": 0.0}
            save_cfg(cfg)
        if self.sw_running:
            self.sw_start_btn.set_label("Стоп")
            self.sw_start_btn.get_style_context().remove_class("accent")
            self.sw_start_btn.get_style_context().add_class("danger")
        elif self.sw_elapsed > 0:
            self.sw_lbl.set_text(f"{int(self.sw_elapsed//60):02d}:{self.sw_elapsed%60:05.2f}")
            self.sw_lap_btn.set_label("Сброс")
        self._refresh_laps()
        return box

    def _on_sw_start_stop(self, _):
        now = time.time()
        ctx = self.sw_start_btn.get_style_context()
        if self.sw_running:
            self.sw_elapsed += now - self.sw_last_ts
            self.sw_running = False
            self.sw_start_btn.set_label("Старт")
            self.sw_lap_btn.set_label("Сброс")
            ctx.remove_class("danger")
            ctx.add_class("accent")
        else:
            self.sw_last_ts = now
            self.sw_running = True
            self.sw_start_btn.set_label("Стоп")
            self.sw_lap_btn.set_label("Круг")
            ctx.remove_class("accent")
            ctx.add_class("danger")
        cfg = load_cfg()
        cfg["stopwatch"] = {"running": self.sw_running, "elapsed": self.sw_elapsed, "start_ts": self.sw_last_ts}
        save_cfg(cfg)

    def _on_sw_lap_reset(self, _):
        if self.sw_running:
            tot = self.sw_elapsed + (time.time() - self.sw_last_ts)
            prev = self.sw_laps[0][1] if self.sw_laps else 0.0
            self.sw_laps.insert(0, (len(self.sw_laps) + 1, tot, tot - prev))
        else:
            self.sw_elapsed = 0.0
            self.sw_last_ts = 0.0
            self.sw_laps.clear()
            self.sw_lbl.set_text("00:00.00")
            self.sw_lap_btn.set_label("Круг")
            self.sw_stat_cur.set_markup('<span font_features="tnum" size="small" weight="bold">—</span>')
            cfg = load_cfg()
            cfg["stopwatch"] = {"running": False, "elapsed": 0.0, "start_ts": 0.0}
            save_cfg(cfg)
        self._refresh_laps()

    def _refresh_laps(self):
        for ch in self.sw_laps_box.get_children():
            self.sw_laps_box.remove(ch)

        if not self.sw_laps:
            self.sw_stat_best.set_markup('<span font_features="tnum" size="small" weight="bold">—</span>')
            self.sw_stat_avg.set_markup('<span font_features="tnum" size="small" weight="bold">—</span>')
            empty = Gtk.Label(label="Нажмите «Старт» и фиксируйте круги")
            empty.get_style_context().add_class("dim")
            empty.set_margin_top(36)
            self.sw_laps_box.pack_start(empty, False, False, 0)
            self.sw_laps_box.show_all()
            return

        splits = [sp for _, _, sp in self.sw_laps]
        best_sp = min(splits)
        worst_sp = max(splits)
        avg_sp = sum(splits) / len(splits)

        self.sw_stat_best.set_markup(f'<span foreground="#30d158" font_features="tnum" size="small" weight="bold">{int(best_sp//60):02d}:{best_sp%60:05.2f}</span>')
        self.sw_stat_avg.set_markup(f'<span font_features="tnum" size="small" weight="bold">{int(avg_sp//60):02d}:{avg_sp%60:05.2f}</span>')

        for num, tot, split in self.sw_laps:
            r = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            r.get_style_context().add_class("mac-card")

            col = ""
            if len(self.sw_laps) >= 2:
                if split == best_sp:
                    col = ' foreground="#30d158"'
                elif split == worst_sp:
                    col = ' foreground="#ff453a"'

            l1 = Gtk.Label()
            l1.set_markup(f'<span{col} weight="600">Круг {num}</span>')
            l1.set_xalign(0)

            l2 = Gtk.Label()
            l2.set_markup(f'<span{col} font_features="tnum">+{int(split//60):02d}:{split%60:05.2f}</span>')

            l3 = Gtk.Label()
            l3.set_markup(f'<span font_features="tnum" weight="600">{int(tot//60):02d}:{tot%60:05.2f}</span>')

            r.pack_start(l1, True, True, 0)
            r.pack_start(l2, False, False, 10)
            r.pack_start(l3, False, False, 0)
            self.sw_laps_box.pack_start(r, False, False, 0)
        self.sw_laps_box.show_all()

    def _build_timer_page(self):
        root_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        root_box.set_margin_start(18)
        root_box.set_margin_end(18)
        root_box.set_margin_top(12)
        root_box.set_margin_bottom(14)

        # ЛЕВАЯ КОЛОНКА: 3 бесконечных барабана (часы : минуты : секунды) + кнопка Старт
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        left.set_valign(Gtk.Align.CENTER)
        left.set_size_request(240, -1)
        root_box.pack_start(left, False, False, 0)


        digits = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        digits.set_halign(Gtk.Align.CENTER)

        def _make_col(init_txt, unit_txt, scroll_cb):
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            lbl = Gtk.Label(label=init_txt)
            lbl.get_style_context().add_class("picker-digit")
            eb = Gtk.EventBox()
            eb.add_events(Gdk.EventMask.SCROLL_MASK)
            eb.add(lbl)
            eb.connect("scroll-event", scroll_cb)
            u = Gtk.Label(label=unit_txt)
            u.get_style_context().add_class("dim")
            col.pack_start(eb, False, False, 0)
            col.pack_start(u, False, False, 0)
            return col, lbl

        col_h, self.lbl_pick_h = _make_col("00", "ч", self._on_scroll_hour)
        sep1 = Gtk.Label(label=":")
        sep1.get_style_context().add_class("picker-sep")
        sep1.set_margin_bottom(16)

        col_m, self.lbl_pick_m = _make_col("05", "мин", self._on_scroll_min)
        sep2 = Gtk.Label(label=":")
        sep2.get_style_context().add_class("picker-sep")
        sep2.set_margin_bottom(16)

        col_s, self.lbl_pick_s = _make_col("00", "сек", self._on_scroll_sec)

        digits.pack_start(col_h, False, False, 0)
        digits.pack_start(sep1, False, False, 0)
        digits.pack_start(col_m, False, False, 0)
        digits.pack_start(sep2, False, False, 0)
        digits.pack_start(col_s, False, False, 0)
        left.pack_start(digits, False, False, 0)

        btn_start = Gtk.Button(label="Старт")
        btn_start.get_style_context().add_class("cta-btn")
        btn_start.set_halign(Gtk.Align.CENTER)
        btn_start.connect("clicked", lambda _: self._launch_timer(self.pick_hour * 3600 + self.pick_min * 60 + self.pick_sec))
        left.pack_start(btn_start, False, False, 4)

        # ПРАВАЯ КОЛОНКА: прокручиваемая лента (Активные -> Недавние -> Быстрый старт)
        sc = Gtk.ScrolledWindow()
        sc.set_shadow_type(Gtk.ShadowType.NONE)
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sc.set_overlay_scrolling(True)
        root_box.pack_start(sc, True, True, 0)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        right.set_margin_end(8)
        sc.add(right)

        self.active_hdr_rev = Gtk.Revealer()
        self.active_hdr_rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.active_hdr_rev.set_transition_duration(220)
        self.active_timers_hdr = Gtk.Label(label="Активные")
        self.active_timers_hdr.set_xalign(0)
        self.active_timers_hdr.get_style_context().add_class("dim")
        self.active_hdr_rev.add(self.active_timers_hdr)
        right.pack_start(self.active_hdr_rev, False, False, 0)

        self.active_timers_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        right.pack_start(self.active_timers_box, False, False, 0)

        rec_hdr = Gtk.Label(label="Недавние")
        rec_hdr.set_xalign(0)
        rec_hdr.get_style_context().add_class("dim")
        right.pack_start(rec_hdr, False, False, 0)

        self.recent_timers_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        right.pack_start(self.recent_timers_box, False, False, 0)

        pre_hdr = Gtk.Label(label="Быстрый старт")
        pre_hdr.set_xalign(0)
        pre_hdr.get_style_context().add_class("dim")
        right.pack_start(pre_hdr, False, False, 0)

        grid = Gtk.Grid(column_spacing=6, row_spacing=6)
        grid.set_column_homogeneous(True)
        for idx, (lbl, sec) in enumerate([("1 мин", 60), ("3 мин", 180), ("5 мин", 300), ("10 мин", 600), ("15 мин", 900), ("30 мин", 1800)]):
            b = Gtk.Button(label=lbl)
            b.get_style_context().add_class("chip-btn")
            b.connect("clicked", lambda _, s=sec: self._launch_timer(s))
            grid.attach(b, idx % 3, idx // 3, 1, 1)
        right.pack_start(grid, False, False, 0)

        self._refresh_active_timers()
        self._refresh_recent_timers()
        return root_box

    def _on_scroll_hour(self, _, ev):
        d = 1 if ev.direction == Gdk.ScrollDirection.UP else -1
        self.pick_hour = (self.pick_hour + d) % 24
        self.lbl_pick_h.set_text(f"{self.pick_hour:02d}")

    def _on_scroll_min(self, _, ev):
        d = 1 if ev.direction == Gdk.ScrollDirection.UP else -1
        self.pick_min = (self.pick_min + d) % 60
        self.lbl_pick_m.set_text(f"{self.pick_min:02d}")

    def _on_scroll_sec(self, _, ev):
        d = 1 if ev.direction == Gdk.ScrollDirection.UP else -1
        self.pick_sec = (self.pick_sec + d) % 60
        self.lbl_pick_s.set_text(f"{self.pick_sec:02d}")

    def _record_recent_timer(self, sec):
        cfg = load_cfg()
        rec = [r for r in cfg.get("recent_timers", []) if int(r.get("seconds", 0)) != int(sec)]
        rec.insert(0, {"seconds": int(sec), "label": fmt_hms(sec)})
        cfg["recent_timers"] = rec[:3]
        save_cfg(cfg)

    def _launch_timer(self, sec):
        if sec > 0:
            self._record_recent_timer(sec)
            add_timer(sec, label=fmt_hms(sec), sound="Chime", autostart=True)
            self._refresh_active_timers()
            self._refresh_recent_timers()

    def _draw_mini_ring(self, widget, cr, tid):
        w, h = widget.get_allocated_width(), widget.get_allocated_height()
        cx, cy, r = w / 2.0, h / 2.0, min(w, h) / 2.0 - 2.5
        t = next((x for x in load_cfg().get("timers", []) if x["id"] == tid), None)
        frac = 0.0
        if t:
            rem = timer_remaining(t)
            frac = max(0.0, min(1.0, rem / max(1.0, float(t.get("total", 1)))))
        cr.set_line_width(3.0)
        cr.set_line_cap(1)
        cr.set_source_rgba(0.6, 0.6, 0.65, 0.22)
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        cr.stroke()
        if frac > 0.001:
            cr.set_source_rgb(*self.accent_f)
            cr.arc(cx, cy, r, -math.pi / 2.0, -math.pi / 2.0 + 2 * math.pi * frac)
            cr.stroke()

    def _animate_remove_timer(self, rev, tid):
        rev.set_reveal_child(False)
        if len(load_cfg().get("timers", [])) <= 1:
            self.active_hdr_rev.set_reveal_child(False)
        def _finish():
            delete_timer(tid)
            self._refresh_active_timers()
            return False
        GLib.timeout_add(230, _finish)

    def _refresh_active_timers(self):
        prev_ids = {tid for tid, _, _, _ in getattr(self, "active_timer_rows", [])}
        for ch in self.active_timers_box.get_children():
            self.active_timers_box.remove(ch)
        timers = load_cfg().get("timers", [])
        self.active_timer_rows = []
        self.active_hdr_rev.set_reveal_child(bool(timers))
        self.active_timers_box.set_visible(bool(timers))

        for t in timers:
            tid = t["id"]
            rev = Gtk.Revealer()
            rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
            rev.set_transition_duration(220)

            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            card.get_style_context().add_class("mini-card")

            ring = Gtk.DrawingArea()
            ring.set_size_request(30, 30)
            ring.connect("draw", self._draw_mini_ring, tid)

            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            rem_lbl = Gtk.Label()
            rem_lbl.set_markup(f'<span font_features="tnum" size="large" weight="600">{fmt_hms(timer_remaining(t))}</span>')
            rem_lbl.set_xalign(0)

            eta_txt = f"до {datetime.datetime.fromtimestamp(t['end_ts']).strftime('%H:%M')}" if t.get("running") else "На паузе"
            sub_lbl = Gtk.Label(label=f"{fmt_hms(t['total'])} · {eta_txt}")
            sub_lbl.set_xalign(0)
            sub_lbl.get_style_context().add_class("dim")
            vb.pack_start(rem_lbl, False, False, 0)
            vb.pack_start(sub_lbl, False, False, 0)

            b_tog = Gtk.Button(label="Пауза" if t.get("running") else "Пуск")
            b_tog.get_style_context().add_class("chip-btn")
            b_tog.set_valign(Gtk.Align.CENTER)
            b_tog.connect("clicked", lambda _, x=tid: (toggle_timer(x), self._refresh_active_timers()))

            b_del = Gtk.Button()
            b_del.set_always_show_image(True)
            b_del.set_image(svg_image("close.svg", 12))
            b_del.get_style_context().add_class("icon-del")
            b_del.set_valign(Gtk.Align.CENTER)
            b_del.connect("clicked", lambda _, r=rev, x=tid: self._animate_remove_timer(r, x))

            card.pack_start(ring, False, False, 0)
            card.pack_start(vb, True, True, 2)
            card.pack_start(b_tog, False, False, 0)
            card.pack_start(b_del, False, False, 0)

            rev.add(card)
            self.active_timers_box.pack_start(rev, False, False, 0)
            is_new = (tid not in prev_ids)
            rev.set_reveal_child(not is_new)
            if is_new:
                GLib.idle_add(lambda r=rev: (r.set_reveal_child(True), False)[1])
            self.active_timer_rows.append((tid, rem_lbl, sub_lbl, ring))
        self.active_timers_box.show_all()

    def _refresh_recent_timers(self):
        for ch in self.recent_timers_box.get_children():
            self.recent_timers_box.remove(ch)
        cfg = load_cfg()
        rec = cfg.get("recent_timers")
        if not rec:
            rec = [{"seconds": 300}, {"seconds": 600}, {"seconds": 1500}]
            cfg["recent_timers"] = rec
            save_cfg(cfg)

        for item in rec[:3]:
            sec = int(item.get("seconds", 300))
            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            card.get_style_context().add_class("mini-card")

            t_val = Gtk.Label()
            t_val.set_markup(f'<span font_features="tnum" weight="600">{fmt_hms(sec)}</span>')
            t_val.set_xalign(0)

            b_run = Gtk.Button()
            b_run.set_always_show_image(True)
            b_run.set_image(svg_image("play.svg", 11))
            b_run.get_style_context().add_class("plus-btn")
            b_run.connect("clicked", lambda _, s=sec: self._launch_timer(s))

            card.pack_start(t_val, True, True, 2)
            card.pack_start(b_run, False, False, 0)
            self.recent_timers_box.pack_start(card, False, False, 0)
        self.recent_timers_box.show_all()

    def _on_tick(self):
        self._th_chk = getattr(self, '_th_chk', 0) + 1
        if self._th_chk >= 25:
            self._th_chk = 0
            if (get_spore_accent()[0], get_ui_mode()) != getattr(self, '_theme_sig', None):
                self.reload_theme()
        cfg = load_cfg()
        ring = cfg.get("active_ringing")
        if ring:
            self.ring_lbl.set_text(f"⏰ {ring.get('title', 'Сигнал')}")
            if not self.ring_box.get_visible():
                self.ring_box.show_all()
        elif self.ring_box.get_visible():
            self.ring_box.hide()

        timers = cfg.get("timers", [])
        t_map = {t["id"]: t for t in timers}
        if len(t_map) != len(getattr(self, "active_timer_rows", [])):
            self._refresh_active_timers()
        else:
            for tid, r_lbl, s_lbl, ring in getattr(self, "active_timer_rows", []):
                if tid in t_map:
                    t = t_map[tid]
                    r_lbl.set_markup(f'<span font_features="tnum" size="large" weight="600">{fmt_hms(timer_remaining(t))}</span>')
                    eta_txt = f"до {datetime.datetime.fromtimestamp(t['end_ts']).strftime('%H:%M')}" if t.get("running") else "На паузе"
                    s_lbl.set_text(f"{fmt_hms(t['total'])} · {eta_txt}")
                    ring.queue_draw()

        if self.sw_running:
            tot = self.sw_elapsed + (time.time() - self.sw_last_ts)
            self.sw_lbl.set_text(f"{int(tot//60):02d}:{tot%60:05.2f}")
            prev = self.sw_laps[0][1] if self.sw_laps else 0.0
            cur_sp = max(0.0, tot - prev)
            self.sw_stat_cur.set_markup(f'<span font_features="tnum" size="small" weight="bold">{int(cur_sp//60):02d}:{cur_sp%60:05.2f}</span>')

        diff_off = self.world_target_offset - self.world_offset
        if abs(diff_off) > 0.003:
            self.world_offset += diff_off * 0.24
            self.scroll_alpha = 1.0
            self._refresh_world_list()
        elif self.scroll_alpha > 0.0:
            self.scroll_alpha = max(0.0, self.scroll_alpha - 0.03)
        self.world_scrollbar.queue_draw()

        if self.anim_fade < 1.0:
            self.anim_fade = min(1.0, self.anim_fade + 0.14)
            self.world_city_title.set_opacity(self.anim_fade)
            self.world_city_sub.set_opacity(self.anim_fade)

        local_now = datetime.datetime.now().astimezone()
        cities_all = cfg.get("cities", [])
        for r_idx, tl, sl, _ in getattr(self, "world_rows", []):
            if r_idx >= len(cities_all):
                continue
            c = cities_all[r_idx]
            try:
                dt = datetime.datetime.now(ZoneInfo(c["tz"]))
                tl.set_text(dt.strftime("%H:%M"))
                dh = int(round((dt.utcoffset().total_seconds() - local_now.utcoffset().total_seconds()) / 3600))
                day = "Сегодня" if dt.date() == local_now.date() else ("Завтра" if dt.date() > local_now.date() else "Вчера")
                sl.set_text(f"{day}, {'+' if dh >= 0 else ''}{dh} Ч")
            except Exception:
                pass

        if cities_all:
            sel = cities_all[min(self.selected_city_idx, len(cities_all) - 1)]
            self.world_city_title.set_text(sel["name"])
            try:
                self.world_city_sub.set_text(datetime.datetime.now(ZoneInfo(sel["tz"])).strftime("%H:%M:%S"))
            except Exception:
                pass
        self.world_dial.queue_draw()
        return True

def main():
    ensure_daemon()
    fd = open(APP_LOCK, "w")
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        try:
            with open(PID_FILE, "r") as pf:
                os.kill(int(pf.read().strip()), signal.SIGUSR2)
        except Exception:
            pass
        sys.exit(0)
    with open(PID_FILE, "w") as pf:
        pf.write(str(os.getpid()))

    app = SporeClockApp(initial_tab=sys.argv[1] if len(sys.argv) > 1 else "world")
    app.connect("destroy", Gtk.main_quit)
    signal.signal(signal.SIGUSR2, lambda *_: GLib.idle_add(lambda: (app.present(), False)[1]))
    signal.signal(signal.SIGUSR1, lambda *_: GLib.idle_add(lambda: (app.reload_theme(), False)[1]))
    Gtk.main()

if __name__ == "__main__":
    main()
    # --- 4. ТАЙМЕР ---
    def _build_timer_page(self):
        self.timer_mode_force_setup = False
        root_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        root_box.set_margin_start(18)
        root_box.set_margin_end(18)
        root_box.set_margin_top(12)
        root_box.set_margin_bottom(14)

        self.timer_stack = Gtk.Stack()
        self.timer_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.timer_stack.set_transition_duration(150)
        self.timer_stack.set_size_request(245, -1)
        root_box.pack_start(self.timer_stack, False, False, 0)

        setup = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        setup.set_valign(Gtk.Align.CENTER)

        hint = Gtk.Label(label="Колесо мыши над цифрами")
        hint.get_style_context().add_class("dim")
        setup.pack_start(hint, False, False, 0)

        digits = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        digits.set_halign(Gtk.Align.CENTER)

        def _make_col(init_txt, unit_txt, scroll_cb):
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            lbl = Gtk.Label(label=init_txt)
            lbl.get_style_context().add_class("picker-digit")
            eb = Gtk.EventBox()
            eb.add_events(Gdk.EventMask.SCROLL_MASK)
            eb.add(lbl)
            eb.connect("scroll-event", scroll_cb)
            u = Gtk.Label(label=unit_txt)
            u.get_style_context().add_class("dim")
            col.pack_start(eb, False, False, 0)
            col.pack_start(u, False, False, 0)
            return col, lbl

        col_h, self.lbl_pick_h = _make_col("00", "ч", self._on_scroll_hour)
        sep1 = Gtk.Label(label=":")
        sep1.get_style_context().add_class("picker-sep")
        sep1.set_margin_bottom(16)

        col_m, self.lbl_pick_m = _make_col("05", "мин", self._on_scroll_min)
        sep2 = Gtk.Label(label=":")
        sep2.get_style_context().add_class("picker-sep")
        sep2.set_margin_bottom(16)

        col_s, self.lbl_pick_s = _make_col("00", "сек", self._on_scroll_sec)

        digits.pack_start(col_h, False, False, 0)
        digits.pack_start(sep1, False, False, 0)
        digits.pack_start(col_m, False, False, 0)
        digits.pack_start(sep2, False, False, 0)
        digits.pack_start(col_s, False, False, 0)
        setup.pack_start(digits, False, False, 0)
