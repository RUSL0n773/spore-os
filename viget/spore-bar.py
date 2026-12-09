import sys; sys.path.insert(0, '/opt/spore'); from spore_i18n import tr
#!/usr/bin/env python3
import math
import os, sys, glob, colorsys, fcntl, json, signal, subprocess, time, threading

_LOCK_FD = open("/tmp/spore-bar.lock", "w")
try:
    fcntl.flock(_LOCK_FD, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    sys.exit(0)
_pid_dir = os.path.expanduser("~/.cache/spore")
os.makedirs(_pid_dir, exist_ok=True)
with open(os.path.join(_pid_dir, "bar.pid"), "w", encoding="utf-8") as _pf:
    _pf.write(str(os.getpid()))

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, Gio, GLib

sys.path.insert(0, "/opt/spore/viget")
from bar_core import load_pixbuf, get_theme, parse_desktop_file, ICONS
SCRIPTS = "/opt/spore/viget/scripts"
def sh(cmd):
    try: return subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL).decode().strip()
    except Exception: return ""
from bar_taskbar import SporeTaskbar
from bar_popups import open_start_menu, open_vol_popup, open_wifi_popup, open_calendar_popup, open_clock_island_popup, create_floating_card, open_bat_popup, open_bt_popup

class SporeBar(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis: self.set_visual(vis)

        mon = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        geo = mon.get_geometry()
        self.w, self.h = geo.width, 30
        self.set_default_size(self.w, self.h)
        self.move(geo.x, geo.y)
        scr = Gdk.Screen.get_default()
        scr.connect("size-changed", lambda *a: GLib.idle_add(self._on_screen_resize))
        scr.connect("monitors-changed", lambda *a: GLib.idle_add(self._on_screen_resize))

        self.theme = get_theme()
        self.accent_hex, (r, g, b) = self.theme["accent"], self.theme["accent_f"]
        try:
            import sys as _s; _s.path.insert(0, "/opt/spore/settings") if "/opt/spore/settings" not in _s.path else None
            from settings_core import render_terminal_icon
            render_terminal_icon(self.accent_hex)
        except Exception: pass
        self.apply_css(r, g, b)

        root = Gtk.Overlay()
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        bar.get_style_context().add_class("spore-bar")

        brand = Gtk.Button()
        brand.get_style_context().add_class("brand-btn")
        self.brand_img = Gtk.Image.new_from_pixbuf(load_pixbuf(f"{ICONS}/spore-logo.svg", 16))
        brand.add(self.brand_img)
        brand.connect("clicked", lambda b: open_start_menu(b))
        bar.pack_start(brand, False, False, 0)

        brand_sep = Gtk.DrawingArea()
        brand_sep.set_size_request(2, 30)
        def draw_brand_sep(w, cr):
            _, (r, g, b) = self.theme["accent"], self.theme["accent_f"]
            cr.set_source_rgba(r, g, b, 0.55)
            cr.rectangle(0, 0, 1.5, 30)
            cr.fill()
            return False
        brand_sep.connect("draw", draw_brand_sep)
        self.brand_sep = brand_sep
        bar.pack_start(brand_sep, False, False, 0)

        self.taskbar = SporeTaskbar()
        bar.pack_start(self.taskbar, False, False, 0)

        targets = [
            Gtk.TargetEntry.new("text/uri-list", 0, 0),
            Gtk.TargetEntry.new("x-special/gnome-icon-list", 0, 1),
            Gtk.TargetEntry.new("UTF8_STRING", 0, 2),
            Gtk.TargetEntry.new("STRING", 0, 3),
        ]
        self.drag_dest_set(Gtk.DestDefaults.ALL, targets, Gdk.DragAction.COPY | Gdk.DragAction.LINK)
        self.connect("drag-data-received", self.on_window_drop)

        right = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.tray_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.bt_img, self.bt_lbl, bt_btn = self.make_pill(self.tray_box, lambda b: open_bt_popup(b, self.update_slow), ret_btn=True)
        self.vol_img, self.vol_lbl, vol_btn = self.make_pill(self.tray_box, lambda b: open_vol_popup(b, self.update_fast), ret_btn=True)
        vol_btn.add_events(Gdk.EventMask.SCROLL_MASK)
        vol_btn.connect("scroll-event", self.on_vol_scroll)
        vol_btn.connect("button-press-event", lambda w, e: subprocess.Popen("pavucontrol &", shell=True) if e.button == 3 else None)

        self.wifi_img, self.wifi_lbl, wifi_btn = self.make_pill(self.tray_box, lambda b: open_wifi_popup(b, self.update_slow), ret_btn=True)
        self.kbd_img, self.kbd_lbl, kbd_btn = self.make_pill(self.tray_box, self._toggle_kbd_layout, ret_btn=True)
        kbd_btn.connect("button-release-event", lambda w, e: (self._restore_pill_cursor(w), False)[-1])
        kbox = self.kbd_lbl.get_parent()
        kbox.remove(self.kbd_img)
        kbox.set_spacing(0); kbox.set_margin_start(7); kbox.set_margin_end(7)
        self.kbd_lbl.set_text(self._get_kbd_layout())

        self.ram_img, self.ram_lbl, ram_btn = self.make_pill(self.tray_box, lambda *a: subprocess.Popen("xfce4-taskmanager &", shell=True), ret_btn=True)
        self.bat_img, self.bat_lbl, bat_btn = self.make_pill(self.tray_box, lambda b: open_bat_popup(b), ret_btn=True)

        self.tray_pills = {"kbd": kbd_btn, "bt": bt_btn, "vol": vol_btn, "wifi": wifi_btn, "ram": ram_btn, "bat": bat_btn}
        self.tray_lbls = {"kbd": self.kbd_lbl, "bt": self.bt_lbl, "vol": self.vol_lbl, "wifi": self.wifi_lbl, "ram": self.ram_lbl, "bat": self.bat_lbl}
        right.pack_start(self.tray_box, False, False, 0)

        desk_btn = Gtk.EventBox(); desk_btn.set_size_request(10, 30); desk_btn.get_style_context().add_class("show-desktop")
        desk_btn.connect("button-press-event", lambda *a: subprocess.Popen(f"{SCRIPTS}/toggle-desktop.sh", shell=True))
        right.pack_start(desk_btn, False, False, 0)

        bar.pack_end(right, False, False, 0); root.add(bar)

        Gtk.Settings.get_default().set_property("gtk-button-images", True)
        self.c_btn = Gtk.Button()
        self.c_btn.set_always_show_image(True)
        self.c_btn.set_halign(Gtk.Align.CENTER); self.c_btn.set_valign(Gtk.Align.CENTER)
        self.c_btn.get_style_context().add_class("center-island")

        self.c_stack = Gtk.Stack()
        self.c_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.c_stack.set_transition_duration(240)
        self.c_stack.set_interpolate_size(False)
        self.c_stack.set_vhomogeneous(False)
        self.c_stack.set_hhomogeneous(False)
        self.c_stack.add_named(Gtk.Box(), "blank")

        cbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        cbox.set_halign(Gtk.Align.CENTER)
        _sg_center = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)
        self.date_lbl = Gtk.Label(); self.date_lbl.get_style_context().add_class("date-lbl")
        sep_lbl = Gtk.Label(label="•"); sep_lbl.get_style_context().add_class("sep-lbl")
        self.time_lbl = Gtk.Label(); self.time_lbl.get_style_context().add_class("time-lbl")
        self.mic_rev = Gtk.Revealer()
        self.mic_rev.set_transition_type(Gtk.RevealerTransitionType.CROSSFADE)
        self.mic_rev.set_transition_duration(260)
        self.mic_dot = Gtk.Box(); self.mic_dot.set_size_request(7, 7); self.mic_dot.set_valign(Gtk.Align.CENTER)
        self.mic_dot.set_margin_start(4)
        self.mic_dot.get_style_context().add_class("priv-dot-mic")
        self.mic_rev.add(self.mic_dot)

        self.cam_rev = Gtk.Revealer()
        self.cam_rev.set_transition_type(Gtk.RevealerTransitionType.CROSSFADE)
        self.cam_rev.set_transition_duration(260)
        self.cam_dot = Gtk.Box(); self.cam_dot.set_size_request(7, 7); self.cam_dot.set_valign(Gtk.Align.CENTER)
        self.cam_dot.set_margin_start(4)
        self.cam_dot.get_style_context().add_class("priv-dot-cam")
        self.cam_rev.add(self.cam_dot)

        self.date_stack = Gtk.Stack()
        self.date_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.date_stack.set_transition_duration(280)
        self.date_stack.set_interpolate_size(False)
        self.date_stack.set_hhomogeneous(True)
        self.date_stack.set_size_request(96, -1)
        self.date_lbl.set_halign(Gtk.Align.END)
        self.clk_eb = Gtk.EventBox()
        self.clk_eb.set_halign(Gtk.Align.END)
        self.date_stack.add_named(self.date_lbl, "date")
        self.date_stack.add_named(Gtk.Box(), "empty")


        self.clk_eb.set_visible_window(False)
        self.clk_eb.connect("button-press-event", self._on_clk_badge_click)

        self.live_stack = Gtk.Stack()
        self.live_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.live_stack.set_transition_duration(260)
        self.live_stack.set_interpolate_size(False)
        self.live_stack.set_hhomogeneous(True)

        tm_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.tm_dial = Gtk.DrawingArea()
        self.tm_dial.set_size_request(16, 16)
        self.tm_dial.set_valign(Gtk.Align.CENTER)
        self.tm_dial.connect("draw", self._draw_bar_timer)
        self.tm_val = Gtk.Label(label="")
        self.tm_val.get_style_context().add_class("time-lbl")
        tm_box.pack_start(self.tm_dial, False, False, 0)
        tm_box.pack_start(self.tm_val, False, False, 0)

        sw_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.sw_dial = Gtk.DrawingArea()
        self.sw_dial.set_size_request(16, 16)
        self.sw_dial.set_valign(Gtk.Align.CENTER)
        self.sw_dial.connect("draw", self._draw_bar_stopwatch)
        self.sw_val = Gtk.Label(label="")
        self.sw_val.get_style_context().add_class("time-lbl")
        sw_box.pack_start(self.sw_dial, False, False, 0)
        sw_box.pack_start(self.sw_val, False, False, 0)

        self.live_stack.add_named(tm_box, "tm")
        self.live_stack.add_named(sw_box, "sw")
        self.clk_eb.add(self.live_stack)
        self.clk_eb.show_all()
        self.date_stack.set_vhomogeneous(False)
        self.date_stack.add_named(self.clk_eb, "live")
        self.date_stack.set_visible_child_name("date")

        self.date_stack.set_halign(Gtk.Align.END)
        r_side = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        r_side.set_halign(Gtk.Align.START)
        r_side.pack_start(self.time_lbl, False, False, 0)
        r_side.pack_start(self.mic_rev, False, False, 0)
        r_side.pack_start(self.cam_rev, False, False, 0)
        _sg_center.add_widget(self.date_stack)
        _sg_center.add_widget(r_side)
        cbox.pack_start(self.date_stack, False, False, 0)
        cbox.pack_start(sep_lbl, False, False, 0)
        cbox.pack_start(r_side, False, False, 0)
        self.c_stack.add_named(cbox, "clock")

        # Страница звонка ("ring") в центральном островке — заменяет дату при срабатывании!
        rbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        rbox.set_halign(Gtk.Align.CENTER)
        self.ring_bar_icon = Gtk.Image.new_from_pixbuf(self._make_anim_pixbuf("bar-bell.svg", {"#ACCENT": "#ff9f0a", "ANGLE": "0"}))
        self.ring_bar_icon.set_valign(Gtk.Align.CENTER)
        self.ring_bar_lbl = Gtk.Label(label="Таймер")
        self.ring_bar_lbl.get_style_context().add_class("time-lbl")

        b_snz = Gtk.Button(label="+5м")
        b_snz.get_style_context().add_class("ring-pill")
        b_snz.connect("clicked", lambda *_: self._send_clock_daemon_sig(signal.SIGUSR2))

        b_stp = Gtk.Button(label="Стоп")
        b_stp.get_style_context().add_class("ring-stop")
        b_stp.connect("clicked", lambda *_: self._send_clock_daemon_sig(signal.SIGUSR1))

        rbox.pack_start(self.ring_bar_icon, False, False, 0)
        rbox.pack_start(self.ring_bar_lbl, False, False, 0)
        rbox.pack_start(b_snz, False, False, 0)
        rbox.pack_start(b_stp, False, False, 0)
        self.c_stack.add_named(rbox, "ring")

        obox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        obox.set_halign(Gtk.Align.CENTER)
        self.osd_icon = Gtk.Image()
        self.osd_bar = Gtk.DrawingArea()
        self.osd_bar.set_size_request(154, 6)
        self.osd_bar.set_valign(Gtk.Align.CENTER)
        self.osd_bar.connect("draw", self._draw_osd_bar)
        self.osd_val = Gtk.Label(label="65%")
        self.osd_val.get_style_context().add_class("osd-val")
        obox.pack_start(self.osd_icon, False, False, 0)
        obox.pack_start(self.osd_bar, False, False, 0)
        obox.pack_start(self.osd_val, False, False, 0)
        self.c_stack.add_named(obox, "osd")
        self.c_stack.set_visible_child_name("clock")

        self.c_btn.add(self.c_stack)
        self.c_btn.connect("clicked", lambda b: open_calendar_popup(b))
        root.add_overlay(self.c_btn)

        self._osd_timer = None
        self._osd_anim_id = None
        self._osd_cur_frac = 0.0
        self._osd_target_frac = 0.0
        self.add(root)
        self.sys_cache = {}
        threading.Thread(target=self.bg_worker, daemon=True).start()
        threading.Thread(target=self.watch_wallpaper, daemon=True).start()
        threading.Thread(target=self.watch_power_events, daemon=True).start()
        threading.Thread(target=self.watch_audio_events, daemon=True).start()
        threading.Thread(target=self.watch_privacy_devices, daemon=True).start()
        self.setup_brightness_monitor()
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, lambda: (self.reload_theme(), True)[1])
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR2, lambda: (self.on_osd_signal(), True)[1])
        self._bar_clk_state = None
        GLib.timeout_add(100, self._tick_bar_clock)
        GLib.timeout_add(500, self.apply_ui_cache)


    def _xkb_names(self):
        raw = sh("setxkbmap -query 2>/dev/null | awk '/layout:/ {print $2}'")
        parts = [p.strip()[:2].upper() for p in raw.split(",") if p.strip()]
        parts = ["EN" if p == "US" else p for p in parts]
        return parts if parts else ["EN", "RU"]

    def _xkb_lib(self):
        if not hasattr(self, "_x11_xkb"):
            import ctypes
            lib = ctypes.cdll.LoadLibrary("libX11.so.6")
            lib.XOpenDisplay.argtypes = [ctypes.c_char_p]
            lib.XOpenDisplay.restype = ctypes.c_void_p
            lib.XCloseDisplay.argtypes = [ctypes.c_void_p]
            lib.XkbGetState.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p]
            lib.XkbGetState.restype = ctypes.c_int
            lib.XkbLockGroup.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint]
            lib.XkbLockGroup.restype = ctypes.c_int
            self._x11_xkb = (ctypes, lib)
        return self._x11_xkb

    def _get_kbd_group(self):
        try:
            ctypes, lib = self._xkb_lib()
            dpy = lib.XOpenDisplay(None)
            if dpy:
                buf = (ctypes.c_ubyte * 32)()
                lib.XkbGetState(dpy, 0x0100, buf)
                grp = int(buf[0])
                lib.XCloseDisplay(dpy)
                return grp
        except Exception:
            pass
        return 0

    def _get_kbd_layout(self):
        names = self._xkb_names()
        grp = self._get_kbd_group()
        return names[grp % len(names)]

    def _restore_pill_cursor(self, btn):
        try:
            gw = btn.get_window()
            if gw:
                gw.set_cursor(Gdk.Cursor.new_for_display(btn.get_display(), Gdk.CursorType.HAND2))
        except Exception:
            pass
        return False

    def _toggle_kbd_layout(self, btn=None, *a):
        names = self._xkb_names()
        nxt = (self._get_kbd_group() + 1) % max(2, len(names))
        try:
            ctypes, lib = self._xkb_lib()
            dpy = lib.XOpenDisplay(None)
            if dpy:
                lib.XkbLockGroup(dpy, 0x0100, nxt)
                lib.XCloseDisplay(dpy)
        except Exception:
            pass
        self.kbd_lbl.set_text(names[nxt % len(names)])
        target_btn = btn or self.tray_pills.get("kbd")
        if target_btn:
            self._restore_pill_cursor(target_btn)
            GLib.idle_add(self._restore_pill_cursor, target_btn)
            GLib.timeout_add(60, self._restore_pill_cursor, target_btn)

    def on_window_drop(self, w, ctx, x, y, sel, info, t):
        raw = sel.get_text() or (sel.get_data() or b"").decode("utf-8", errors="ignore")
        for u in (sel.get_uris() or [l.strip() for l in raw.splitlines() if l.strip()]):
            parsed = parse_desktop_file(u)
            if parsed: GLib.idle_add(self.taskbar.add_pin, parsed)

    def sync_tray_layout(self):
        try:
            _bp = os.path.expanduser("~/.config/spore/bar-config.json")
            cfg = json.load(open(_bp if os.path.exists(_bp) else "/opt/spore/viget/bar-config.json"))
            order = cfg.get("right_order", ["kbd", "bt", "vol", "wifi", "bat", "ram"])
            if "kbd" not in order: order.insert(0, "kbd")
            en = cfg.get("enabled_widgets", {k: True for k in ["kbd", "bt", "vol", "wifi", "bat", "ram"]})
            st = cfg.get("show_text", {})
            for idx, k in enumerate(order):
                btn, lbl = self.tray_pills.get(k), self.tray_lbls.get(k)
                if not btn: continue
                self.tray_box.reorder_child(btn, idx)
                btn.set_visible(en.get(k, True))
                if lbl: lbl.set_visible(en.get(k, True) and (True if k == "kbd" else bool(st.get(k, False))))
            for k, btn in self.tray_pills.items():
                if k not in order: btn.set_visible(False)
            ctx = self.c_btn.get_style_context()
            ctx.remove_class("center-flat" if cfg.get("center_island", True) else "center-island")
            ctx.add_class("center-island" if cfg.get("center_island", True) else "center-flat")
        except Exception: pass

    def reload_theme(self):
        self.theme = get_theme()
        self.accent_hex, (r, g, b) = self.theme["accent"], self.theme["accent_f"]
        self.taskbar.accent = (self.accent_hex, (r, g, b))
        self.apply_css(r, g, b); self.sync_tray_layout()
        if hasattr(self.taskbar, "rebuild"): self.taskbar.rebuild()
        elif hasattr(self.taskbar, "sync_windows"): self.taskbar.sync_windows()
        self.queue_draw(); return False

    def _on_wall_changed(self):
        self._wall_timer = None
        try:
            if "/opt/spore" not in sys.path:
                sys.path.insert(0, "/opt/spore")
            from spore_wall import current_wallpaper   # любой монитор (Virtual-1, HDMI-A-1, eDP-1 ...)
            cur_w = current_wallpaper()
            if cur_w and getattr(self, "_last_applied_wall", None) == cur_w:
                return False
            self._last_applied_wall = cur_w
        except Exception:
            pass

        open('/tmp/spore_debug.log','a').write(f'[{time.strftime("%H:%M:%S")}] bar._on_wall_changed()\n')
        self.reload_theme()
        try:
            p = os.path.expanduser("~/.config/spore/appearance.json")
            if (json.load(open(p)).get("profile_mode", "standard") if os.path.exists(p) else "standard") == "standard":
                sys.path.insert(0, "/opt/spore/settings")
                from settings_core import get_app_cfg, apply_profile
                threading.Thread(target=lambda: apply_profile(get_app_cfg(), notify_bar=False), daemon=True).start()
        except Exception: pass
        return False

    def watch_wallpaper(self):
        last_ev = 0.0
        try:
            proc = subprocess.Popen(["xfconf-query", "-c", "xfce4-desktop", "-m"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True); __import__("atexit").register(proc.terminate)
            for line in proc.stdout:
                if "last-image" in line:
                    now = time.monotonic()
                    if now - last_ev < 0.8:
                        continue
                    last_ev = now
                    open("/tmp/spore_debug.log","a").write(f"[{time.strftime('%H:%M:%S')}] watch_wallpaper: {line.strip()}\n")
                    GLib.timeout_add(120, self._on_wall_changed)
        except Exception: pass

    def _on_screen_resize(self):
        mon = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        geo = mon.get_geometry()
        self.w, self.h = geo.width, 30
        self.set_default_size(self.w, self.h)
        self.resize(self.w, self.h)
        self.move(geo.x, geo.y)
        self.set_struts()
        self.queue_draw()
        return False

    def set_struts(self):
        gw = self.get_window()
        if gw:
            vals = f"0, 0, {self.h}, 0, 0, 0, 0, 0, 0, {self.w - 1}, 0, 0"
            subprocess.Popen(f"xprop -id {gw.get_xid()} -f _NET_WM_STRUT_PARTIAL 32c -set _NET_WM_STRUT_PARTIAL '{vals}' && xprop -id {gw.get_xid()} -f _NET_WM_STRUT 32c -set _NET_WM_STRUT '0, 0, {self.h}, 0'", shell=True)

    def apply_css(self, r, g, b):
        self.theme = get_theme()
        ri, gi_c, bi = int(r*255), int(g*255), int(b*255)
        is_lt = (self.theme.get("mode") == "light")
        fg = "#1b1b1f" if is_lt else "#eef2f0"
        fg_sub = "#5a5a64" if is_lt else "#8a9992"
        fg_pill = "#222227" if is_lt else "#d6e0da"
        bar_op = min(0.46, max(0.38, self.theme["opacity"] * 0.68)) if is_lt else self.theme["opacity"]
        island_bg = "rgba(240, 242, 248, 0.46)" if is_lt else "#060709"
        island_hov = "rgba(245, 246, 250, 0.62)" if is_lt else "#0f1217"
        card_bg = "#ffffff" if is_lt else "#0f1115"
        hov_bg = "rgba(0,0,0,0.06)" if is_lt else "rgba(255,255,255,0.08)"
        sep_bg = "rgba(0,0,0,0.10)" if is_lt else "rgba(255,255,255,0.08)"
        inp_bg = "rgba(0,0,0,0.05)" if is_lt else "rgba(0,0,0,0.38)"
        tile_bg = "rgba(0,0,0,0.04)" if is_lt else "rgba(255,255,255,0.04)"
        tile_bd = "rgba(0,0,0,0.10)" if is_lt else "rgba(255,255,255,0.08)"
        trough_bg = "rgba(0,0,0,0.14)" if is_lt else "rgba(255,255,255,0.16)"
        slider_bg = "#1b1b1f" if is_lt else "#ffffff"
        slider_bd = "rgba(255,255,255,0.35)" if is_lt else "rgba(0,0,0,0.35)"
        css = f"""
        window {{ background-color: transparent; }}
        window, window * {{ text-shadow: none; box-shadow: none; }}
        .spore-bar {{ background-color: rgba({self.theme['bg_rgb'][0]}, {self.theme['bg_rgb'][1]}, {self.theme['bg_rgb'][2]}, {bar_op}); border-bottom: 1.5px solid rgba({ri},{gi_c},{bi},0.55); color: {fg}; font-family: "Inter", "Sans"; font-size: 12px; }}
        .brand-btn {{ all: unset; background: transparent; border-right: 1px solid {sep_bg}; padding: 0 12px; min-height: 30px; }}
        .brand-btn:hover {{ background-color: rgba({ri},{gi_c},{bi},0.16); }}
        .pill-btn {{ background-color: transparent; min-height: 30px; color: {fg_pill}; }}
        .center-island {{ background-image: none; background-color: {island_bg}
    ; border: none; border-radius: 0px 0px 12px 12px; padding: 0px 18px; margin: 0px; min-height: 30px; box-shadow: none; }}
        .center-island:hover {{ background-color: {island_hov}; border: none; }}
        .center-flat {{ background-image: none; background: transparent; border: none; border-radius: 0px; padding: 0px 18px; margin: 0px; min-height: 30px; box-shadow: none; }}
        .date-lbl {{ color: {fg_sub}; font-weight: 500; font-feature-settings: "tnum"; }}
        .sep-lbl {{ color: {self.accent_hex}; font-weight: bold; }}
        .time-lbl {{ color: {fg}; font-weight: 700; font-feature-settings: "tnum"; }}
        .show-desktop {{ background-color: {tile_bg}; border-left: 1px solid {tile_bd}; }}
        .show-desktop:hover {{ background-color: rgba({ri},{gi_c},{bi},0.25); }}
        window.spore-card {{ background-color: {card_bg}; border: 1px solid rgba({ri},{gi_c},{bi},0.48); border-radius: 8px; color: {fg}; }}
        .pop-val {{ color: {fg}; font-weight: 800; font-size: 13px; }}
        .pop-title {{ color: {self.accent_hex}; font-weight: 800; font-size: 12px; }}
        .pop-sub {{ color: {fg_sub}; font-size: 11px; }}
        .prev-title {{ color: {fg}; font-weight: 600; }}
        .prev-win-card {{ background-color: {tile_bg}; border: 1px solid {tile_bd}; border-radius: 6px; }}
        .prev-win-active {{ background-color: rgba({ri},{gi_c},{bi},0.14); border: 1px solid rgba({ri},{gi_c},{bi},0.55); border-radius: 6px; }}
        .prev-win-card-hover {{ background-color: {hov_bg}; border-color: rgba({ri},{gi_c},{bi},0.45); }}
        .prev-thumb-bg {{ background-color: {inp_bg}; border-radius: 4px; }}
        .prev-cls-btn {{ background-image: none; box-shadow: none; background-color: transparent; border: none; border-radius: 4px; padding: 1px 5px; color: {fg_sub}; font-size: 11px; min-width: 18px; min-height: 18px; }}
        .prev-cls-btn:hover {{ background-color: #ef4444; color: #ffffff; }}
        .pop-item, .pop-item-active {{ background: transparent; border: none; border-radius: 5px; padding: 5px 8px; color: {fg_pill}; }}
        .pop-item:hover {{ background-color: {hov_bg}; color: {fg}; }}
        .pop-item-active {{ background-color: rgba({ri},{gi_c},{bi},0.16); color: {self.accent_hex}; font-weight: 600; }}
        .pop-accent-btn {{ background-image: none; box-shadow: none; background-color: rgba({ri},{gi_c},{bi},0.18); border: 1px solid rgba({ri},{gi_c},{bi},0.50); color: {self.accent_hex}; border-radius: 6px; padding: 5px 10px; font-weight: 700; }}
        .pop-accent-btn:hover {{ background-color: rgba({ri},{gi_c},{bi},0.28); }}
        .pop-sep {{ background-color: {sep_bg}; min-height: 1px; margin: 2px 0; }}
        .mac-sec-lbl {{ color: {fg_sub}; font-size: 11px; font-weight: 600; }}
        .mac-hscale trough {{ background-color: {trough_bg}; min-height: 4px; border-radius: 2px; border: none; }}
        .mac-hscale highlight {{ background-color: {self.accent_hex}; border-radius: 2px; }}
        .mac-hscale slider {{ background-image: none; box-shadow: none; background-color: {slider_bg}; min-width: 14px; min-height: 14px; border-radius: 7px; margin: -5px 0; border: 1px solid {slider_bd}; }}
        .mac-mute-btn, .mac-dev-btn, .mac-foot-btn {{ all: unset; padding: 4px 8px; color: {fg_pill}; font-size: 12px; border-radius: 5px; }}
        .mac-mute-btn:hover, .mac-dev-btn:hover, .mac-foot-btn:hover {{ background-color: rgba({ri},{gi_c},{bi},0.20); color: {fg}; }}
        .mac-dev-active {{ color: {fg}; font-weight: 700; }}
        .mac-check {{ color: {self.accent_hex}; font-weight: 800; min-width: 16px; }}
        .st-search-box {{ background-color: {inp_bg}; border: 1px solid rgba({ri},{gi_c},{bi},0.48); border-radius: 6px; padding: 4px 10px; }}
        .st-entry {{ background: transparent; border: none; box-shadow: none; color: {fg}; caret-color: {fg}; font-size: 13.5px; min-height: 24px; padding: 0; }}
        .st-kbd {{ color: {self.accent_hex}; background-color: rgba({ri},{gi_c},{bi},0.15); border: 1px solid rgba({ri},{gi_c},{bi},0.35); border-radius: 4px; padding: 1px 6px; font-size: 10.5px; font-weight: 700; }}
        .st-sec {{ color: {fg_sub}; font-size: 11px; font-weight: 700; letter-spacing: 0.05em; }}
        .st-vsep {{ background-color: {sep_bg}; min-width: 1px; }}
        .st-tile, .st-all-btn, .st-list-btn, .st-side-btn, .st-side-acc, .st-user-btn {{ background-image: none; background-color: transparent; border: none; box-shadow: none; padding: 6px 8px; border-radius: 5px; color: {fg}; font-size: 12.5px; }}
        .st-tile {{ background-color: {tile_bg}; border: 1px solid {tile_bd}; }}
        .st-tile:hover, .st-all-btn:hover, .st-list-btn:hover, .st-side-btn:hover, .st-side-acc:hover {{ background-color: rgba({ri},{gi_c},{bi},0.18); color: {fg}; }}
        .st-all-btn, .st-side-acc, .st-back-btn {{ color: {self.accent_hex}; font-weight: 600; }}
        .st-res-first {{ all: unset; padding: 6px 8px; border-radius: 4px; background-color: rgba({ri},{gi_c},{bi},0.18); border: 1px solid rgba({ri},{gi_c},{bi},0.45); color: {fg}; font-weight: 600; }}
        window.spore-card button.st-pwr, .st-pwr {{ all: unset; background-image: none; box-shadow: none; background-color: {tile_bg}; border: 1px solid {tile_bd}; border-radius: 7px; padding: 0px; margin: 0px; min-width: 34px; min-height: 34px; color: {fg_pill}; }}
        window.spore-card button.st-pwr:hover, .st-pwr:hover {{ background-color: {hov_bg}; border-color: rgba({ri},{gi_c},{bi},0.65); color: {fg}; }}
        window.spore-card button.st-pwr:active, .st-pwr:active {{ background-color: rgba({ri},{gi_c},{bi},0.22); }}
        .st-pwr:hover {{ background-color: {hov_bg}; color: {fg}; }}
        window.spore-card button.st-pwr-danger, .st-pwr-danger {{ all: unset; background-image: none; box-shadow: none; background-color: rgba(239,68,68,0.12); border: 1px solid rgba(239,68,68,0.38); border-radius: 7px; padding: 0px; margin: 0px; min-width: 34px; min-height: 34px; color: #dc2626; }}
        window.spore-card button.st-pwr-danger:hover, .st-pwr-danger:hover {{ background-color: rgba(239,68,68,0.24); border-color: #ef4444; color: #ef4444; }}
        window.spore-card button.st-pwr-sleep, .st-pwr-sleep {{ all: unset; background-image: none; box-shadow: none; background-color: rgba(59,130,246,0.13); border: 1px solid rgba(59,130,246,0.42); border-radius: 7px; padding: 0px; margin: 0px; min-width: 34px; min-height: 34px; color: #2563eb; }}
        window.spore-card button.st-pwr-sleep:hover, .st-pwr-sleep:hover {{ background-color: rgba(59,130,246,0.25); border-color: #3b82f6; color: #3b82f6; }}
        window.spore-card button.st-pwr-reboot, .st-pwr-reboot {{ all: unset; background-image: none; box-shadow: none; background-color: rgba(245,158,11,0.14); border: 1px solid rgba(245,158,11,0.44); border-radius: 7px; padding: 0px; margin: 0px; min-width: 34px; min-height: 34px; color: #d97706; }}
        window.spore-card button.st-pwr-reboot:hover, .st-pwr-reboot:hover {{ background-color: rgba(245,158,11,0.26); border-color: #f59e0b; color: #f59e0b; }}
        window.spore-card button.st-pwr-danger:hover, window.spore-card button.st-pwr-confirm, .st-pwr-danger:hover, .st-pwr-confirm {{ background-color: rgba(239,68,68,0.32); border-color: #ef4444; color: #ffffff; font-weight: 700; padding: 0px 8px; }}
        
    .center-island image {{ min-width: 16px; min-height: 16px; opacity: 1; }}
    .ring-pill {{
        min-height: 20px; min-width: 0; padding: 1px 9px;
        border-radius: 99px; border: 1px solid rgba(255,255,255,0.18);
        background-image: none; background-color: rgba(128,128,140,0.22);
        font-size: 11px; font-weight: 600; box-shadow: none;
    }}
    .ring-pill:hover {{ background-color: rgba(128,128,140,0.38); }}
    .ring-stop {{
        min-height: 20px; min-width: 0; padding: 1px 10px;
        border-radius: 99px; border: none;
        background-image: none; background-color: #ff453a; color: #ffffff;
        font-size: 11px; font-weight: 600; box-shadow: none;
    }}
    .ring-stop:hover {{ opacity: 0.88; }}
"""
        if getattr(self, "_css_prov", None): Gtk.StyleContext.remove_provider_for_screen(Gdk.Screen.get_default(), self._css_prov)
        self._css_prov = Gtk.CssProvider(); self._css_prov.load_from_data(css.encode())
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self._css_prov, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        if hasattr(self, "brand_img"):
            self.brand_img.set_from_pixbuf(load_pixbuf(f"{ICONS}/spore-logo.svg", 16))
        if hasattr(self, "update_fast"): GLib.idle_add(self.update_fast)
        if hasattr(self, "update_slow"): GLib.idle_add(self.update_slow)

    def bind_hover(self, w):
        w.set_visible_window(True); w.set_app_paintable(True); w.hovered = False
        w.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        w.connect("draw", lambda wid, cr: (cr.set_source_rgba(1, 1, 1, 0.11), cr.rectangle(0, 0, wid.get_allocation().width, wid.get_allocation().height), cr.fill(), False)[3] if getattr(wid, "hovered", False) else False)
        w.connect("enter-notify-event", lambda wid, e: (setattr(wid, "hovered", True), wid.queue_draw(), wid.get_window().set_cursor(Gdk.Cursor.new_from_name(wid.get_display(), "pointer")) if wid.get_window() else None))
        w.connect("leave-notify-event", lambda wid, e: (setattr(wid, "hovered", False), wid.queue_draw(), wid.get_window().set_cursor(None) if wid.get_window() else None))

    def make_pill(self, parent, cb, ret_btn=False):
        btn = Gtk.EventBox(); btn.get_style_context().add_class("pill-btn"); self.bind_hover(btn)
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5); box.set_margin_start(8); box.set_margin_end(8)
        img, lbl = Gtk.Image(), Gtk.Label()
        box.pack_start(img, False, False, 0); box.pack_start(lbl, False, False, 0); btn.add(box)
        btn.connect("button-press-event", lambda w, e: cb(w) if e.button == 1 else None)
        parent.pack_start(btn, False, False, 0)
        return (img, lbl, btn) if ret_btn else (img, lbl)

    def _check_mic_active(self):
        out = sh("pactl list short source-outputs")
        for line in out.splitlines():
            if line.strip() and "cava" not in line.lower():
                return True
        return False

    def _check_cam_active(self):
        devs = set(glob.glob("/dev/video*"))
        if not devs:
            return False
        for fd_dir in glob.glob("/proc/[0-9]*/fd"):
            try:
                for fd in os.listdir(fd_dir):
                    try:
                        if os.readlink(os.path.join(fd_dir, fd)) in devs:
                            return True
                    except Exception:
                        pass
            except Exception:
                pass
        return False

    def _update_privacy_ui(self, mic_on, cam_on):
        self.mic_rev.set_reveal_child(mic_on)
        self.cam_rev.set_reveal_child(cam_on)
        return False

    def watch_privacy_devices(self):
        last_state = None
        while True:
            try:
                state = (self._check_mic_active(), self._check_cam_active())
                if state != last_state:
                    last_state = state
                    GLib.idle_add(self._update_privacy_ui, state[0], state[1])
            except Exception:
                pass
            time.sleep(1.0)

    def setup_brightness_monitor(self):
        self._bri_monitors = []
        self._last_bri = None
        for bdir in glob.glob("/sys/class/backlight/*"):
            bfile = os.path.join(bdir, "brightness")
            mfile = os.path.join(bdir, "max_brightness")
            if os.path.exists(bfile) and os.path.exists(mfile):
                try:
                    max_v = int(open(mfile).read().strip())
                    cur_v = int(open(bfile).read().strip())
                    self._last_bri = int(round(cur_v * 100 / max(1, max_v)))
                    mon = Gio.File.new_for_path(bfile).monitor_file(Gio.FileMonitorFlags.NONE, None)
                    def on_bri_change(m, f, of, ev, bf=bfile, mv=max_v):
                        if ev in (Gio.FileMonitorEvent.CHANGED, Gio.FileMonitorEvent.CHANGES_DONE_HINT):
                            try:
                                v = int(open(bf).read().strip())
                                pct = int(round(v * 100 / max(1, mv)))
                                if pct != self._last_bri:
                                    self._last_bri = pct
                                    self.show_osd("bri", pct, False)
                            except Exception:
                                pass
                    mon.connect("changed", on_bri_change)
                    self._bri_monitors.append(mon)
                except Exception:
                    pass

    def watch_audio_events(self):
        self._last_vol_state = None
        def _read_vol():
            raw = sh("wpctl get-volume @DEFAULT_AUDIO_SINK@")
            if not raw:
                return None
            try:
                parts = raw.split()
                pct = int(round(float(parts[1]) * 100))
                muted = ("MUTED" in raw)
                return (pct, muted)
            except Exception:
                return None

        self._last_vol_state = _read_vol()

        def _check_and_emit():
            st = _read_vol()
            if st and st != self._last_vol_state:
                self._last_vol_state = st
                GLib.idle_add(self._apply_hw_vol, st[0], st[1])

        # Сначала пробуем мгновенный поток событий pw-mon / pactl subscribe
        for cmd in (["pw-mon", "-N"], ["pactl", "subscribe"]):
            try:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
                __import__("atexit").register(proc.terminate)
                for line in proc.stdout:
                    low = line.lower()
                    if ("sink" in low or "node" in low or "volume" in low or "props" in low):
                        _check_and_emit()
            except Exception:
                continue

        # Резервный лёгкий цикл на случай отсутствия pw-mon/pactl
        while True:
            _check_and_emit()
            time.sleep(0.25)

    def _apply_hw_vol(self, pct, muted):
        from bar_popups import _active_pop
        if _active_pop[1] != "vol":
            self.show_osd("vol", pct, muted)
        if getattr(self, "_vol_fast_tid", None):
            GLib.source_remove(self._vol_fast_tid)
        self._vol_fast_tid = GLib.timeout_add(140, lambda: (setattr(self, "_vol_fast_tid", None), self.update_fast(), False)[2])
        return False

    def _draw_osd_bar(self, w, cr):
        alloc = w.get_allocation()
        bw, bh = float(alloc.width), float(alloc.height)
        r_rad = bh / 2.0
        def rrect(x, y, rw, rh, rad):
            rad = min(rad, rw / 2.0, rh / 2.0)
            if rw <= 0.5: return
            cr.new_sub_path()
            cr.arc(x + rw - rad, y + rad, rad, -1.5708, 0)
            cr.arc(x + rw - rad, y + rh - rad, rad, 0, 1.5708)
            cr.arc(x + rad, y + rh - rad, rad, 1.5708, 3.1416)
            cr.arc(x + rad, y + rad, rad, 3.1416, 4.7124)
            cr.close_path()
        rrect(0, 0, bw, bh, r_rad)
        cr.set_source_rgba(1, 1, 1, 0.16)
        cr.fill()
        fw = bw * max(0.0, min(1.0, self._osd_cur_frac))
        if fw > 0.5:
            rrect(0, 0, fw, bh, r_rad)
            _, (ar, ag, ab) = self.theme["accent"], self.theme["accent_f"]
            cr.set_source_rgba(ar, ag, ab, 1.0)
            cr.fill()
        return False

    def _tick_osd_bar(self):
        diff = self._osd_target_frac - self._osd_cur_frac
        if abs(diff) < 0.003:
            self._osd_cur_frac = self._osd_target_frac
            self.osd_bar.queue_draw()
            self._osd_anim_id = None
            return False
        self._osd_cur_frac += diff * 0.34
        self.osd_bar.queue_draw()
        return True

    def show_osd(self, kind="vol", pct=0, muted=False):
        now = time.monotonic()
        last_sig = getattr(self, "_last_osd_sig_ts", 0.0)
        if now - last_sig < 0.04 and getattr(self, "_last_osd_val", None) == (kind, pct, muted):
            return
        self._last_osd_sig_ts = now
        self._last_osd_val = (kind, pct, muted)

        if kind == "bri":
            ic_path = f"{ICONS}/brightness.svg"
        else:
            if muted or pct == 0:
                ic_path = f"{ICONS}/vol-mute.svg"
            elif pct < 34:
                ic_path = f"{ICONS}/vol-low.svg"
            elif pct < 67:
                ic_path = f"{ICONS}/vol-mid.svg"
            else:
                ic_path = f"{ICONS}/vol-high.svg"
            vbtn = self.tray_pills.get("vol")
            if vbtn:
                vbtn.get_style_context().add_class("pill-dim")
        if getattr(self, "_last_osd_ic", None) != ic_path:
            self._last_osd_ic = ic_path
            self.osd_icon.set_from_pixbuf(load_pixbuf(ic_path, 16))
        self._osd_target_frac = max(0.0, min(1.0, pct / 100.0))
        if not self._osd_anim_id:
            self._osd_anim_id = GLib.timeout_add(12, self._tick_osd_bar)
        self.osd_val.set_text("MUTE" if muted else f"{pct}%")

        if self.c_stack.get_visible_child_name() != "osd":
            self.c_stack.set_visible_child_name("osd")

        if self._osd_timer:
            GLib.source_remove(self._osd_timer)
        self._osd_timer = GLib.timeout_add(1350, self._hide_osd)

    def _hide_osd(self):
        self._osd_timer = None
        if self._osd_anim_id:
            GLib.source_remove(self._osd_anim_id)
            self._osd_anim_id = None
        self._osd_cur_frac = self._osd_target_frac
        vbtn = self.tray_pills.get_visible_child() if False else self.tray_pills.get("vol")
        if vbtn:
            vbtn.get_style_context().remove_class("pill-dim")
        self.c_stack.set_visible_child_name("clock")
        return False

    def on_osd_signal(self):
        try:
            data = json.load(open("/tmp/spore-osd.json", encoding="utf-8"))
            kind = data.get("kind", "vol")
            pct = int(data.get("pct", 0))
            muted = bool(data.get("muted", False))
            self.show_osd(kind, pct, muted)
            if kind == "vol":
                if getattr(self, "_vol_fast_tid", None):
                    GLib.source_remove(self._vol_fast_tid)
                self._vol_fast_tid = GLib.timeout_add(140, lambda: (setattr(self, "_vol_fast_tid", None), self.update_fast(), False)[2])
        except Exception:
            pass

    def on_vol_scroll(self, w, ev):
        if ev.direction == Gdk.ScrollDirection.UP:
            subprocess.Popen(["/opt/spore/viget/scripts/osd-ctrl.sh", "vol-up"])
        elif ev.direction == Gdk.ScrollDirection.DOWN:
            subprocess.Popen(["/opt/spore/viget/scripts/osd-ctrl.sh", "vol-down"])

    def _record_bat_sample(self):
        try:
            import glob
            bdirs = sorted(glob.glob("/sys/class/power_supply/BAT*"))
            if not bdirs: return
            bd = bdirs[0]
            st = open(os.path.join(bd, "status")).read().strip()
            eco_f = os.path.expanduser("~/.config/spore/eco_mode")
            if st in ("Charging", "Full", "Not charging") and os.path.isfile(eco_f):
                subprocess.Popen([f"{SCRIPTS}/eco-mode.sh", "off"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            en_uwh = 0
            if os.path.isfile(os.path.join(bd, "energy_now")):
                en_uwh = int(open(os.path.join(bd, "energy_now")).read().strip())
            elif os.path.isfile(os.path.join(bd, "charge_now")) and os.path.isfile(os.path.join(bd, "voltage_now")):
                ch = float(open(os.path.join(bd, "charge_now")).read().strip())
                vt = float(open(os.path.join(bd, "voltage_now")).read().strip())
                en_uwh = int((ch * vt) / 1e6)
            if en_uwh <= 0: return
            now = time.time()
            hp = "/tmp/spore-bat-hist.json"
            hist = json.load(open(hp)) if os.path.exists(hp) else []
            if hist and hist[-1].get("st") != st:
                hist = []
            if not hist or (now - hist[-1]["t"] >= 10 and hist[-1]["en"] != en_uwh):
                hist.append({"t": now, "en": en_uwh, "st": st})
                hist = [x for x in hist if now - x["t"] <= 900][-30:]
                json.dump(hist, open(hp, "w"))
        except Exception:
            pass

    def _apply_bat_instant(self, st, cap_txt):
        try:
            from bar_core import _PB_CACHE
            for k in list(_PB_CACHE.keys()):
                if "spore-bat.svg" in str(k):
                    _PB_CACHE.pop(k, None)
        except Exception:
            pass
        b_eco = os.path.isfile(os.path.expanduser("~/.config/spore/eco_mode"))
        if st == "Charging":
            self.bat_lbl.set_markup(f'<span foreground="#30d158" weight="bold">{cap_txt}</span>')
        elif b_eco:
            self.bat_lbl.set_markup(f'<span foreground="#f59e0b" weight="bold">{cap_txt}</span>')
        else:
            self.bat_lbl.set_text(cap_txt)
        pb = load_pixbuf("/tmp/spore-bat.svg", 18)
        if pb:
            self.bat_img.set_from_pixbuf(pb)
        return False

    def _on_power_hw_event(self):
        try:
            ac_on = sh("cat /sys/class/power_supply/AC*/online /sys/class/power_supply/ADP*/online 2>/dev/null | head -n 1") == "1"
            st = sh("cat /sys/class/power_supply/BAT*/status 2>/dev/null | head -n 1")
            if ac_on and st == "Discharging":
                st = "Charging"
            elif not ac_on and st == "Charging":
                st = "Discharging"
            if not st:
                return
            prev_ac = getattr(self, "_last_ac_online", None)
            self._last_ac_online = ac_on
            cap_val = sh(f"{SCRIPTS}/sysinfo.sh bat") or "100"
            if prev_ac is not None and prev_ac != ac_on:
                title = tr("Зарядка подключена") if ac_on else tr("Питание от батареи")
                subprocess.Popen(["notify-send", "-a", "SPORE Power", "-i", "/tmp/spore-bat.svg", title, f"{cap_val}%"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            eco_f = os.path.expanduser("~/.config/spore/eco_mode")
            turned_off_eco = False
            if (ac_on or st in ("Charging", "Full", "Not charging")) and os.path.isfile(eco_f):
                try: os.remove(eco_f)
                except Exception: pass
                turned_off_eco = True
            sh(f"{SCRIPTS}/bat-svg.sh")
            cap_txt = (sh(f"{SCRIPTS}/sysinfo.sh bat") or "100") + "%"
            self.sys_cache["bat_ic"] = "/tmp/spore-bat.svg"
            self.sys_cache["bat"] = cap_txt
            GLib.idle_add(self._apply_bat_instant, st, cap_txt)
            if turned_off_eco:
                threading.Thread(
                    target=lambda: subprocess.run([f"{SCRIPTS}/eco-mode.sh", "off"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL),
                    daemon=True
                ).start()
        except Exception:
            pass

    def watch_power_events(self):
        try:
            proc = subprocess.Popen(
                ["udevadm", "monitor", "--udev", "--subsystem-match=power_supply"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True
            )
            __import__("atexit").register(proc.terminate)
            last_ev = 0.0
            for line in proc.stdout:
                if "power_supply" in line:
                    now = time.monotonic()
                    if now - last_ev < 0.15:
                        continue
                    last_ev = now
                    self._on_power_hw_event()
        except Exception:
            pass

    def bg_worker(self):
        tick = 0
        while True:
            if tick % 2 == 0:
                d = {"vol_ic": sh(f"{SCRIPTS}/vol-icon.sh"), "vol": sh(f"{SCRIPTS}/sysinfo.sh vol")}
                if tick % 6 == 0:
                    self._record_bat_sample()
                    d.update({"bt_ic": sh(f"{SCRIPTS}/bt-icon.sh"), "bt": sh(f"{SCRIPTS}/sysinfo.sh bt"), "wifi_ic": sh(f"{SCRIPTS}/wifi-icon.sh"), "wifi": sh(f"{SCRIPTS}/sysinfo.sh wifi"), "ram_ic": sh(f"{SCRIPTS}/ram-svg.sh"), "ram": sh(f"{SCRIPTS}/sysinfo.sh ram"), "bat_ic": sh(f"{SCRIPTS}/bat-svg.sh"), "bat": sh(f"{SCRIPTS}/sysinfo.sh bat") + "%"})
                self.sys_cache.update(d)
            tick += 1
            time.sleep(2.0 if os.path.exists(os.path.expanduser("~/.config/spore/eco_mode")) else 0.5)

    def apply_ui_cache(self):
        self.time_lbl.set_text(time.strftime("%H:%M")); self.date_lbl.set_text(time.strftime("%a, %d %b"))
        if hasattr(self, "kbd_lbl"): self.kbd_lbl.set_text(self._get_kbd_layout())
        c = self.sys_cache
        if "vol" in c: self.vol_lbl.set_text(c["vol"]); self.vol_img.set_from_pixbuf(load_pixbuf(c["vol_ic"], 18))
        if "bt" in c: self.bt_lbl.set_text(tr(c["bt"])); self.bt_img.set_from_pixbuf(load_pixbuf(c["bt_ic"], 17))
        if "wifi" in c: self.wifi_lbl.set_text(c["wifi"]); self.wifi_img.set_from_pixbuf(load_pixbuf(c["wifi_ic"], 17))
        if "ram" in c: self.ram_lbl.set_text(c["ram"]); self.ram_img.set_from_pixbuf(load_pixbuf(c["ram_ic"], 16))
        if "bat" in c:
            b_st = sh("cat /sys/class/power_supply/BAT*/status 2>/dev/null | head -n 1")
            b_eco = os.path.isfile(os.path.expanduser("~/.config/spore/eco_mode"))
            if b_st == "Charging":
                self.bat_lbl.set_markup(f'<span foreground="#30d158" weight="bold">{c["bat"]}</span>')
            elif b_eco:
                self.bat_lbl.set_markup(f'<span foreground="#f59e0b" weight="bold">{c["bat"]}</span>')
            else:
                self.bat_lbl.set_text(c["bat"])
            self.bat_img.set_from_pixbuf(load_pixbuf(c["bat_ic"], 18))
        self.sync_tray_layout(); return True

    def update_fast(self):
        self.sys_cache["vol_ic"] = sh(f"{SCRIPTS}/vol-icon.sh"); self.sys_cache["vol"] = sh(f"{SCRIPTS}/sysinfo.sh vol"); self.apply_ui_cache()

    def update_slow(self):
        threading.Thread(target=lambda: self.sys_cache.update({"wifi_ic": sh(f"{SCRIPTS}/wifi-icon.sh"), "wifi": sh(f"{SCRIPTS}/sysinfo.sh wifi"), "bt_ic": sh(f"{SCRIPTS}/bt-icon.sh"), "bt": sh(f"{SCRIPTS}/sysinfo.sh bt")}), daemon=True).start()


    def _send_clock_daemon_sig(self, sig):
        try:
            out = subprocess.check_output(["pgrep", "-f", "[c]lock_daemon.py"], text=True)
            for ln in out.strip().splitlines():
                os.kill(int(ln.strip()), sig)
        except Exception:
            pass

    def _on_clk_badge_click(self, _, ev):
        st = getattr(self, "_bar_clk_state", None)
        if not st:
            return False
        mode = st[0]
        if ev.button == 3 and mode == "timer":
            try:
                sys.path.insert(0, "/opt/spore/clock")
                from clock_backend import toggle_timer
                toggle_timer(st[4])
            except Exception:
                pass
            return True
        open_clock_island_popup(self.c_btn)
        return True

    def _paint_pb(self, cr, pb):
        if pb:
            Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
            cr.paint()

    def _make_anim_pixbuf(self, fname, reps):
        try:
            svg = open(f"/opt/spore/clock/icons/{fname}", "r", encoding="utf-8").read()
            for k, v in reps.items():
                svg = svg.replace(k, str(v))
            tmp = f"/tmp/spore-anim-{fname}"
            tmp_w = tmp + ".tmp"
            with open(tmp_w, "w", encoding="utf-8") as f:
                f.write(svg)
            os.replace(tmp_w, tmp)
            return GdkPixbuf.Pixbuf.new_from_file_at_scale(tmp, 16, 16, True)
        except Exception:
            return None

    def _draw_bar_timer(self, widget, cr):
        st = getattr(self, "_bar_clk_state", None)
        frac = st[1] if (st and st[0] == "timer") else 1.0
        r, g, b = self.theme.get("accent_f", (1.0, 0.62, 0.04))
        cx, cy, rad = 8.0, 8.0, 6.0
        cr.set_line_width(2.0); cr.set_line_cap(1)
        cr.set_source_rgba(r, g, b, 0.25)
        cr.arc(cx, cy, rad, 0, 2 * math.pi); cr.stroke()
        if frac > 0.01:
            cr.set_source_rgb(r, g, b)
            cr.arc(cx, cy, rad, -math.pi / 2.0, -math.pi / 2.0 + 2 * math.pi * frac)
            cr.stroke()
        return False

    def _draw_bar_stopwatch(self, widget, cr):
        st = getattr(self, "_bar_clk_state", None)
        el = 0.0
        if st and st[0] == "sw":
            el = st[5] + ((time.time() - st[6]) if st[3] else 0.0) if len(st) >= 7 else float(st[1])
        r, g, b = self.theme.get("accent_f", (1.0, 0.62, 0.04))
        cx, cy, rad = 8.0, 9.0, 5.6
        cr.set_line_cap(1)
        cr.set_source_rgb(r, g, b)
        cr.set_line_width(1.8)
        cr.move_to(6.2, 1.5); cr.line_to(9.8, 1.5); cr.stroke()
        cr.arc(cx, cy, rad, 0, 2 * math.pi); cr.stroke()
        ang_s = ((el % 60.0) / 60.0) * 2.0 * math.pi - math.pi / 2.0
        ang_m = (((el / 60.0) % 60.0) / 60.0) * 2.0 * math.pi - math.pi / 2.0
        cr.set_line_width(1.6)
        cr.move_to(cx, cy)
        cr.line_to(cx + math.cos(ang_m) * 2.4, cy + math.sin(ang_m) * 2.4)
        cr.stroke()
        cr.set_line_width(1.3)
        cr.move_to(cx, cy)
        cr.line_to(cx + math.cos(ang_s) * 4.1, cy + math.sin(ang_s) * 4.1)
        cr.stroke()
        cr.arc(cx, cy, 1.3, 0, 2 * math.pi); cr.fill()
        return False

    def _anim_live_dial(self):
        st = getattr(self, "_bar_clk_state", None)
        if not st:
            self._anim_dial_id = 0
            return False
        if st[0] == "sw" and st[3]:
            self.sw_dial.queue_draw()
        elif st[0] == "timer":
            self.tm_dial.queue_draw()
        return True

    def _tick_bar_clock(self):
        cfg_p = os.path.expanduser("~/.config/spore/clock.json")
        cfg = {}
        try:
            with open(cfg_p, "r", encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            pass



        now = time.time()
        timers = cfg.get("timers", [])
        sw = cfg.get("stopwatch", {})
        new_st = None

        if timers:
            best = None
            for t in timers:
                rem = max(0.0, t["end_ts"] - now) if t.get("running") else float(t.get("remaining", t.get("rem", 0.0)))
                if best is None or rem < best[0]:
                    best = (rem, t)
            rem, bt = best
            frac = max(0.0, min(1.0, rem / max(1.0, float(bt.get("total", 1)))))
            sec_i = int(math.ceil(rem))
            hh, r2 = divmod(sec_i, 3600)
            mm, ss = divmod(r2, 60)
            txt = f"{hh:02d}:{mm:02d}:{ss:02d}" if hh > 0 else f"{mm:02d}:{ss:02d}"
            if len(timers) > 1:
                txt += f" ×{len(timers)}"
            new_st = ("timer", frac, txt, bool(bt.get("running")), bt["id"])
        elif sw.get("running"):
            el = float(sw.get("elapsed", 0.0)) + ((now - float(sw.get("start_ts", now))) if sw.get("running") else 0.0)
            mm, ss = divmod(el, 60.0)
            txt = f"{int(mm):02d}:{int(ss):02d}"
            new_st = ("sw", el, txt, bool(sw.get("running")), "", float(sw.get("elapsed", 0.0)), float(sw.get("start_ts", now)))

        prev_mode = self._bar_clk_state[0] if self._bar_clk_state else None
        cur_mode = new_st[0] if new_st else None
        self._bar_clk_state = new_st

        if new_st:
            sub = "tm" if cur_mode == "timer" else "sw"
            if sub == "tm":
                self.tm_val.set_text(new_st[2])
                pb = self._make_anim_pixbuf("bar-timer.svg", {"#ACCENT": get_theme().get("accent") or "#ff9f0a", "OFFSET": round(53.4 * (1.0 - max(0.0, min(1.0, new_st[1]))), 2)})
                if pb:
                    self._tm_pb = pb
                    self.tm_dial.queue_draw()
            else:
                self.sw_val.set_text(new_st[2])
                pb = self._make_anim_pixbuf("bar-stopwatch.svg", {"#ACCENT": get_theme().get("accent") or "#ff9f0a", "ANGLE": round((time.time() * 360.0) % 360.0, 1)})
                if pb:
                    self._sw_pb = pb
                    self.sw_dial.queue_draw()
                if not getattr(self, "_anim_dial_id", 0):
                    self._anim_dial_id = GLib.timeout_add(65, self._anim_live_dial)

            if prev_mode != cur_mode:
                self.date_stack.set_visible_child_name("empty")
                def _fade_in(s_name=sub):
                    if self._bar_clk_state and (self._bar_clk_state[0] == ("timer" if s_name == "tm" else "sw")):
                        self.clk_eb.show_all()
                        self.live_stack.set_visible_child_name(s_name)
                        self.date_stack.set_visible_child_name("live")
                    return False
                GLib.timeout_add(360, _fade_in)
        elif prev_mode is not None:
            self.date_stack.set_visible_child_name("empty")
            def _back_date():
                if self._bar_clk_state is None:
                    self.date_stack.set_visible_child_name("date")
                return False
            GLib.timeout_add(360, _back_date)
        return True

win = SporeBar(); win.connect("destroy", Gtk.main_quit); win.show_all(); win.c_stack.set_visible_child_name("clock"); win.date_stack.set_visible_child_name("date"); win.sync_tray_layout(); GLib.timeout_add(150, win.set_struts); Gtk.main()


try:
    import json as _j, subprocess as _sp, os as _os
    _wc = _j.load(open(_os.path.expanduser("~/.config/spore/wallpaper_schedule.json"))) if _os.path.exists(_os.path.expanduser("~/.config/spore/wallpaper_schedule.json")) else {}
    _ac = _j.load(open(_os.path.expanduser("~/.config/spore/appearance.json"))) if _os.path.exists(_os.path.expanduser("~/.config/spore/appearance.json")) else {}
    if _sp.run(["pgrep", "-f", "[w]all_scheduler.py"], stdout=_sp.DEVNULL).returncode != 0:
        _sp.Popen(["python3", "/opt/spore/settings/wall_scheduler.py"], stdin=_sp.DEVNULL, stdout=_sp.DEVNULL, stderr=_sp.DEVNULL, start_new_session=True, close_fds=True)
except Exception:
    pass
