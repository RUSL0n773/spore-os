#!/usr/bin/env python3
import os, sys, fcntl, html, subprocess, gi
_LOCK = open("/tmp/spore-notifyd.lock", "w")
try: fcntl.flock(_LOCK, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError: sys.exit(0)

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, Gio, GLib, GdkPixbuf, Pango

sys.path.insert(0, "/opt/spore/viget")
from bar_core import get_theme, ICONS

XML = """<node><interface name="org.freedesktop.Notifications">
  <method name="GetCapabilities"><arg type="as" direction="out"/></method>
  <method name="Notify">
    <arg type="s" direction="in"/><arg type="u" direction="in"/><arg type="s" direction="in"/>
    <arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="as" direction="in"/>
    <arg type="a{sv}" direction="in"/><arg type="i" direction="in"/><arg type="u" direction="out"/>
  </method>
  <method name="CloseNotification"><arg type="u" direction="in"/></method>
  <method name="GetServerInformation">
    <arg type="s" direction="out"/><arg type="s" direction="out"/>
    <arg type="s" direction="out"/><arg type="s" direction="out"/>
  </method>
  <signal name="NotificationClosed"><arg type="u"/><arg type="u"/></signal>
  <signal name="ActionInvoked"><arg type="u"/><arg type="s"/></signal>
</interface></node>"""

def resolve_app_icon(app_name, app_icon, hints):
    theme = Gtk.IconTheme.get_default()
    candidates = []
    if app_icon:
        if os.path.exists(app_icon):
            try: return GdkPixbuf.Pixbuf.new_from_file_at_scale(app_icon, 26, 26, True)
            except Exception: pass
        candidates.append(app_icon)
    de = hints.get("desktop-entry") if isinstance(hints, dict) else None
    if de: candidates.append(str(de))
    low = (app_name or "").lower().strip()
    if low:
        candidates.append(low)
        if "firefox" in low: candidates.append("firefox")
        elif "chrom" in low: candidates.extend(["chromium", "google-chrome"])
        elif "telegram" in low: candidates.append("telegram")
        elif "earlyoom" in low or "system" in low or "memory" in low:
            candidates.extend(["utilities-system-monitor", "dialog-warning"])
    for name in candidates:
        try:
            pb = theme.load_icon(name, 26, Gtk.IconLookupFlags.FORCE_SIZE)
            if pb: return pb
        except Exception:
            pass
    fallback = f"{ICONS}/spore-logo.svg"
    if os.path.exists(fallback):
        try: return GdkPixbuf.Pixbuf.new_from_file_at_scale(fallback, 22, 22, True)
        except Exception: pass
    return None
def focus_app_window(app_name, hints):
    if isinstance(hints, dict) and hints.get('x-spore-exec'):
        subprocess.Popen(str(hints['x-spore-exec']).split(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)
        return
    if (app_name or '').strip() == 'SPORE Update':
        subprocess.Popen(['python3', '/opt/spore/update/spore-update-gui.py'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)
        return
    targets = []
    de = hints.get("desktop-entry") if isinstance(hints, dict) else None
    if de: targets.append(str(de).lower())
    low = (app_name or "").lower().strip()
    if low:
        targets.append(low)
        if "firefox" in low: targets.append("firefox")
        elif "chrom" in low: targets.extend(["chromium", "chrome"])
        elif "telegram" in low: targets.append("telegram")
        elif "terminal" in low or "xfce4-terminal" in low: targets.extend(["terminal", "xfce4-terminal"])
    try:
        out = subprocess.check_output(["wmctrl", "-lx"], stderr=subprocess.DEVNULL).decode("utf-8", errors="ignore")
        for line in out.splitlines():
            parts = line.split(None, 4)
            if len(parts) < 5: continue
            wid, _, wm_class, _, title = parts
            hay = (wm_class + " " + title).lower()
            if any(t and t in hay for t in targets):
                subprocess.Popen(["wmctrl", "-i", "-a", wid], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
    except Exception:
        pass

class SporeNotifyD:
    def __init__(self):
        self.nid = 0
        self.conn = None
        self.cards = []
        self.prov = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), self.prov, Gtk.STYLE_PROVIDER_PRIORITY_USER
        )
        Gio.bus_own_name(
            Gio.BusType.SESSION, "org.freedesktop.Notifications",
            Gio.BusNameOwnerFlags.REPLACE | Gio.BusNameOwnerFlags.ALLOW_REPLACEMENT,
            self.on_bus, None, None
        )

    def apply_css(self):
        th = get_theme()
        acc = th["accent"]
        r, g, b = [int(c * 255) for c in th["accent_f"]]
        css = f"""
        window.spore-toast {{ background-color: transparent; }}
        .spore-dock-toast {{
            background-image: none;
            background-color: rgba(12, 14, 18, 0.97);
            border: 1.5px solid rgba({r}, {g}, {b}, 0.65);
            border-right: none;
            border-radius: 12px 0px 0px 12px;
            padding: 9px 36px 9px 12px;
        }}
        .spore-dock-toast-hover {{
            background-color: rgba(20, 24, 31, 0.99);
            border: 1.5px solid {acc};
            border-right: none;
        }}
        .nt-hint {{
            color: {acc};
            font-size: 10.5px;
            font-weight: 700;
            margin-top: 2px;
        }}
        .nt-icon-box {{
            background-color: rgba({r}, {g}, {b}, 0.14);
            border: 1px solid rgba({r}, {g}, {b}, 0.35);
            border-radius: 8px;
            padding: 5px;
        }}
        .nt-app {{ color: {acc}; font-weight: 800; font-size: 10.5px; letter-spacing: 0.05em; }}
        .nt-sum {{ color: #ffffff; font-weight: 700; font-size: 13px; }}
        .nt-body {{ color: #cbd5d0; font-size: 12px; }}
        .nt-close-btn {{
            all: unset;
            color: #8a9992;
            font-weight: 800;
            font-size: 11px;
            padding: 1px 6px;
            border-radius: 5px;
        }}
        .nt-close-btn:hover {{
            color: #ff5f56;
            background-color: rgba(255, 95, 86, 0.18);
        }}
        """
        self.prov.load_from_data(css.encode("utf-8"))

    def on_bus(self, conn, name):
        self.conn = conn
        node = Gio.DBusNodeInfo.new_for_xml(XML)
        conn.register_object("/org/freedesktop/Notifications", node.interfaces[0], self.on_call, None, None)

    def on_call(self, conn, sender, path, iface, method, params, inv):
        if method == "GetCapabilities":
            inv.return_value(GLib.Variant("(as)", (["body", "body-markup"],)))
        elif method == "GetServerInformation":
            inv.return_value(GLib.Variant("(ssss)", ("spore-notifyd", "SPORE OS", "0.2", "1.2")))
        elif method == "CloseNotification":
            self.dismiss(params.unpack()[0], animate=False)
            inv.return_value(None)
        elif method == "Notify":
            app, rep_id, icon, summary, body, actions, hints, timeout = params.unpack()
            self.nid += 1
            nid = rep_id if rep_id > 0 else self.nid
            self.show_card(nid, app or "SPORE OS", icon, hints, summary, body, timeout)
            inv.return_value(GLib.Variant("(u)", (nid,)))

    def show_card(self, nid, app, icon, hints, summary, body, timeout):
        self.dismiss(nid, animate=False)
        self.apply_css()
        win = Gtk.Window(type=Gtk.WindowType.POPUP)
        win.set_decorated(False)
        win.set_app_paintable(True)
        win.set_resizable(False)
        vis = win.get_screen().get_rgba_visual()
        if vis: win.set_visual(vis)
        win.get_style_context().add_class("spore-toast")
        win.set_size_request(365, -1)

        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=11)
        root.set_valign(Gtk.Align.START)
        root.get_style_context().add_class("spore-dock-toast")

        pb = resolve_app_icon(app, icon, hints)
        if pb:
            ic_wrap = Gtk.Box()
            ic_wrap.set_valign(Gtk.Align.START)
            ic_wrap.get_style_context().add_class("nt-icon-box")
            ic_wrap.add(Gtk.Image.new_from_pixbuf(pb))
            root.pack_start(ic_wrap, False, False, 0)

        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        lbl_app = Gtk.Label(label=app.upper()); lbl_app.set_xalign(0)
        lbl_app.get_style_context().add_class("nt-app")

        btn_x = Gtk.Button(label="✕")
        btn_x.get_style_context().add_class("nt-close-btn")
        btn_x.connect("clicked", lambda *a: self.dismiss(nid, animate=True))

        top.pack_start(lbl_app, True, True, 0)
        top.pack_end(btn_x, False, False, 0)
        col.pack_start(top, False, False, 0)

        lbl_sum = Gtk.Label(label=summary); lbl_sum.set_xalign(0); lbl_sum.set_line_wrap(True)
        lbl_sum.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR); lbl_sum.set_max_width_chars(34)
        lbl_sum.get_style_context().add_class("nt-sum")
        col.pack_start(lbl_sum, False, False, 0)

        if body:
            lbl_body = Gtk.Label(); lbl_body.set_xalign(0); lbl_body.set_line_wrap(True)
            lbl_body.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR); lbl_body.set_max_width_chars(38)
            lbl_body.get_style_context().add_class("nt-body")
            try: lbl_body.set_markup(body)
            except Exception: lbl_body.set_text(html.unescape(body))
            col.pack_start(lbl_body, False, False, 0)

        root.pack_start(col, True, True, 0)
        eb = Gtk.EventBox(); eb.set_visible_window(False); eb.add(root)
        eb.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        def on_card_click(w, e):
            if e.button == 1:
                if self.conn:
                    try:
                        self.conn.emit_signal(None, "/org/freedesktop/Notifications", "org.freedesktop.Notifications", "ActionInvoked", GLib.Variant("(us)", (nid, "default")))
                    except Exception:
                        pass
                focus_app_window(app, hints)
                self.dismiss(nid, animate=True)
        eb.connect("button-press-event", on_card_click)
        win.add(eb)

        mon = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        geo = mon.get_geometry()
        win.move(geo.x + geo.width + 20, geo.y + 42)
        win.show_all()

        entry = {"nid": nid, "win": win, "offset": 360, "closing": False, "timer": None}
        self.cards.append(entry)

        def on_enter(w, ev):
            root.get_style_context().add_class("spore-dock-toast-hover")
            gdk_w = eb.get_window()
            if gdk_w:
                gdk_w.set_cursor(Gdk.Cursor.new_for_display(Gdk.Display.get_default(), Gdk.CursorType.HAND2))
            if entry["timer"]:
                GLib.source_remove(entry["timer"])
                entry["timer"] = None
            return False

        def on_leave(w, ev):
            if ev.detail == Gdk.NotifyType.INFERIOR or entry["closing"]:
                return False
            root.get_style_context().remove_class("spore-dock-toast-hover")
            gdk_w = eb.get_window()
            if gdk_w:
                gdk_w.set_cursor(None)
            if entry["timer"]:
                GLib.source_remove(entry["timer"])
            entry["timer"] = GLib.timeout_add(1800, lambda: (self.dismiss(nid, animate=True), False)[1])
            return False

        eb.connect("enter-notify-event", on_enter)
        eb.connect("leave-notify-event", on_leave)

        self.animate_slide(entry, opening=True)
        ms = 4500 if timeout <= 0 else min(max(timeout, 2200), 10000)
        entry["timer"] = GLib.timeout_add(ms, lambda: (self.dismiss(nid, animate=True), False)[1])

    def animate_slide(self, entry, opening=True):
        frames = [0]
        total = 14
        def step():
            if entry not in self.cards:
                return False
            frames[0] += 1
            t = min(1.0, frames[0] / total)
            ease = (1 - (1 - t) ** 3) if opening else (t ** 2)
            w_span = entry["win"].get_size()[0] + 25
            entry["offset"] = int(w_span * (1.0 - ease)) if opening else int(w_span * ease)
            self.relayout()
            if t >= 1.0:
                if not opening:
                    self._destroy_entry(entry)
                return False
            return True
        GLib.timeout_add(16, step)

    def _destroy_entry(self, entry):
        if entry.get("timer"):
            try: GLib.source_remove(entry["timer"])
            except Exception: pass
            entry["timer"] = None
        if entry in self.cards:
            self.cards.remove(entry)
        try:
            entry["win"].hide()
            entry["win"].destroy()
        except Exception:
            pass
        self.relayout()

    def relayout(self):
        mon = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        geo = mon.get_geometry()
        y = geo.y + 42
        for entry in list(self.cards):
            win = entry["win"]
            w = win.get_size()[0]
            h = win.get_allocated_height() or 70
            x = geo.x + geo.width - w + 24 + entry["offset"]
            win.move(x, y)
            y += h + 8

    def dismiss(self, nid, animate=True):
        for entry in list(self.cards):
            if entry["nid"] == nid:
                if entry["closing"] and animate:
                    continue
                entry["closing"] = True
                if entry.get("timer"):
                    try: GLib.source_remove(entry["timer"])
                    except Exception: pass
                    entry["timer"] = None
                if animate:
                    self.animate_slide(entry, opening=False)
                else:
                    self._destroy_entry(entry)

SporeNotifyD()
Gtk.main()
