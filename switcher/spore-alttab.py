#!/usr/bin/env python3
import os, sys, math, signal, signal, threading, gi, cairo
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
gi.require_version("Wnck", "3.0")
from gi.repository import Gtk, Gdk, GdkX11, GdkPixbuf, Wnck, GLib, Pango
from Xlib import X, XK, display as xdisplay
from Xlib.ext import composite

sys.path.insert(0, "/opt/spore/viget")
from bar_core import get_theme

CARD_W, CARD_H = 260, 188
THUMB_W, THUMB_H = 240, 140

def _rrect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x+w-r, y+r, r, -math.pi/2, 0); cr.arc(x+w-r, y+h-r, r, 0, math.pi/2)
    cr.arc(x+r, y+h-r, r, math.pi/2, math.pi); cr.arc(x+r, y+r, r, math.pi, 3*math.pi/2)
    cr.close_path()

def _is_blank_pixbuf(pb):
    try:
        data = pb.get_pixels()
        if not data:
            return True
        step = max(4, len(data) // 160)
        sample = data[::step]
        return max(sample) == 0
    except Exception:
        return False

def capture_window_thumb(xid, gdk_disp):
    try:
        gdk_disp.error_trap_push()
        foreign = GdkX11.X11Window.foreign_new_for_display(gdk_disp, xid)
        if not foreign:
            gdk_disp.error_trap_pop_ignored()
            return None
        w, h = foreign.get_width(), foreign.get_height()
        if w <= 2 or h <= 2:
            gdk_disp.error_trap_pop_ignored()
            return None
        pb = Gdk.pixbuf_get_from_window(foreign, 0, 0, w, h)
        if gdk_disp.error_trap_pop() != 0 or not pb:
            return None
        sc = min(THUMB_W / float(w), THUMB_H / float(h))
        nw, nh = max(1, int(round(w * sc))), max(1, int(round(h * sc)))
        scaled = pb.scale_simple(nw, nh, GdkPixbuf.InterpType.TILES)
        if not scaled or _is_blank_pixbuf(scaled):
            return None
        return scaled
    except Exception:
        return None

class SporeAltTab(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)

        self.wnck_scr = Wnck.Screen.get_default()
        self.wnck_scr.force_update()
        self.mru_xids = []
        self.wnck_scr.connect("active-window-changed", self._on_active_win_changed)
        self.wnck_scr.connect("window-opened", self._on_win_opened)
        self._record_active_win()
        self.items = []
        self.sel = 0
        self.active = False

        self.root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.root_box.set_margin_top(14); self.root_box.set_margin_bottom(14)
        self.root_box.set_margin_start(14); self.root_box.set_margin_end(14)

        self.grid = Gtk.Grid()
        self.grid.set_column_spacing(10)
        self.grid.set_row_spacing(10)
        self.root_box.pack_start(self.grid, True, True, 0)
        self.add(self.root_box)

        self.add_events(Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.KEY_RELEASE_MASK)
        self.connect("key-press-event", self._on_gtk_key_press)
        self.connect("key-release-event", self._on_gtk_key_release)
        self.thumb_cache = {}
        self.app_thumb_cache = {}
        self.connect("draw", self._draw_bg)
        self._apply_css()
        self._ensure_composite()
        GLib.timeout_add(3500, self._bg_refresh_thumbs)

    def _on_gtk_key_press(self, w, ev):
        if not self.active:
            return False
        kv = ev.keyval
        if kv in (Gdk.KEY_Tab, Gdk.KEY_Right, Gdk.KEY_Down):
            self.step(1)
            return True
        if kv in (Gdk.KEY_ISO_Left_Tab, Gdk.KEY_Left, Gdk.KEY_Up):
            self.step(-1)
            return True
        if kv in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.commit()
            return True
        if kv == Gdk.KEY_Escape:
            self.cancel()
            return True
        return True

    def _on_gtk_key_release(self, w, ev):
        if not self.active:
            return False
        if ev.keyval in (Gdk.KEY_Alt_L, Gdk.KEY_Alt_R, Gdk.KEY_Super_L, Gdk.KEY_Super_R):
            self.commit()
            return True
        return False

    def _apply_css(self):
        th = get_theme()
        acc = th["accent"]
        bg_r, bg_g, bg_b = th.get("bg_rgb", (16, 18, 22))
        self.bg_rgba = (bg_r / 255.0, bg_g / 255.0, bg_b / 255.0, 0.90)
        self.acc_f = th.get("accent_f", (0.38, 0.69, 0.52))
        css = f"""
        .at-card {{ background-color: rgba(255,255,255,0.06); border: 2px solid transparent; border-radius: 11px; padding: 6px 8px 8px 8px; }}
        .at-card:hover {{ background-color: rgba(255,255,255,0.10); }}
        .at-card-sel {{ background-color: rgba(255,255,255,0.13); border: 2px solid {acc}; }}
        .at-title {{ font-family: "IBM Plex Sans", sans-serif; font-size: 12px; font-weight: 600; color: #f3f4f6; }}
        .at-close {{ background-image: none; background: transparent; border: none; box-shadow: none; color: rgba(255,255,255,0.55); font-size: 11px; padding: 0 4px; min-width: 18px; min-height: 18px; border-radius: 5px; }}
        .at-close:hover {{ background-color: rgba(239,68,68,0.85); color: #ffffff; }}
        """
        if getattr(self, "_prov", None):
            Gtk.StyleContext.remove_provider_for_screen(Gdk.Screen.get_default(), self._prov)
        self._prov = Gtk.CssProvider()
        self._prov.load_from_data(css.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self._prov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 5)

    def _draw_bg(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.set_antialias(cairo.ANTIALIAS_BEST)
        _rrect(cr, 0, 0, W, H, 16)
        cr.set_source_rgba(*self.bg_rgba)
        cr.fill()
        _rrect(cr, 0.75, 0.75, W - 1.5, H - 1.5, 16)
        cr.set_source_rgba(1, 1, 1, 0.14)
        cr.set_line_width(1.2)
        cr.stroke()
        return False

    def _ensure_composite(self):
        try:
            if not hasattr(self, "_comp_dpy"):
                self._comp_dpy = xdisplay.Display()
            root = self._comp_dpy.screen().root
            composite.redirect_subwindows(root, composite.RedirectAutomatic)
            self._comp_dpy.sync()
        except Exception:
            pass

    def _bg_refresh_thumbs(self):
        if self.active:
            return True
        try:
            self.wnck_scr.force_update()
            gdk_disp = Gdk.Display.get_default()
            wins = [w for w in self.wnck_scr.get_windows_stacked() if not w.is_skip_tasklist()]
            alive = {w.get_xid() for w in wins}
            alive_keys = {self._win_app_key(w) for w in wins if self._win_app_key(w)}
            aw = self.wnck_scr.get_active_window()
            if aw and not aw.is_skip_tasklist() and not aw.is_minimized():
                xid = aw.get_xid()
                pb = capture_window_thumb(xid, gdk_disp)
                if pb:
                    self.thumb_cache[xid] = pb
                    akey = self._win_app_key(aw)
                    if akey:
                        self.app_thumb_cache[akey] = pb
            for k in list(self.thumb_cache.keys()):
                if k not in alive:
                    del self.thumb_cache[k]
            for ak in list(self.app_thumb_cache.keys()):
                if ak not in alive_keys:
                    del self.app_thumb_cache[ak]
        except Exception:
            pass
        return True

    def _record_active_win(self):
        aw = self.wnck_scr.get_active_window()
        if aw and not aw.is_skip_tasklist():
            xid = aw.get_xid()
            if xid in self.mru_xids:
                self.mru_xids.remove(xid)
            self.mru_xids.insert(0, xid)

    def _win_app_key(self, wn):
        try:
            cg = wn.get_class_group_name()
            if cg: return cg.lower()
            app = wn.get_application()
            if app and app.get_name(): return app.get_name().lower()
        except Exception:
            pass
        return None

    def _grab_win_now(self, wn):
        if not wn or wn.is_minimized() or wn.is_skip_tasklist():
            return
        xid = wn.get_xid()
        pb = capture_window_thumb(xid, Gdk.Display.get_default())
        if pb:
            self.thumb_cache[xid] = pb
            akey = self._win_app_key(wn)
            if akey:
                self.app_thumb_cache[akey] = pb

    def _on_win_opened(self, scr, wn):
        GLib.timeout_add(350, lambda w=wn: (self._grab_win_now(w), False)[1])
        GLib.timeout_add(850, lambda w=wn: (self._grab_win_now(w), False)[1])

    def _on_active_win_changed(self, scr, prev_win):
        if not self.active:
            self._record_active_win()
            if prev_win:
                self._grab_win_now(prev_win)
            act = scr.get_active_window()
            if act:
                self._grab_win_now(act)
                GLib.timeout_add(180, lambda w=act: (self._grab_win_now(w), False)[1])

    def _get_ordered_windows(self):
        self.wnck_scr.force_update()
        self._record_active_win()
        ws = self.wnck_scr.get_active_workspace()
        raw = [w for w in self.wnck_scr.get_windows_stacked()[::-1]
               if not w.is_skip_tasklist() and (ws is None or w.is_on_workspace(ws))]
        by_xid = {w.get_xid(): w for w in raw}
        ordered = []
        for xid in self.mru_xids:
            if xid in by_xid:
                ordered.append(by_xid.pop(xid))
        ordered.extend(by_xid.values())
        return ordered

    def open_switcher(self, reverse=False):
        if self.active:
            self.step(-1 if reverse else 1)
            return
        wins = self._get_ordered_windows()
        if not wins:
            return
        gdk_disp = Gdk.Display.get_default()
        self.items = []
        for w in wins:
            xid = w.get_xid()
            pb = self.thumb_cache.get(xid) or self.app_thumb_cache.get(self._win_app_key(w))
            if pb is None and not w.is_minimized():
                pb = capture_window_thumb(xid, gdk_disp)
                if pb:
                    self.thumb_cache[xid] = pb
            self.items.append({"win": w, "thumb": pb, "card": None})

        self.sel = (len(self.items) - 1 if reverse else 1) % len(self.items) if len(self.items) > 1 else 0
        self._rebuild_grid()
        self.active = True
        self.resize(1, 1)
        self.show_all()

        mon = gdk_disp.get_primary_monitor() or gdk_disp.get_monitor(0)
        geo = mon.get_geometry()
        _, nat = self.get_preferred_size()
        self.move(geo.x + (geo.width - nat.width) // 2, geo.y + (geo.height - nat.height) // 2)
        self.present()
        GLib.timeout_add(40, self._poll_alt_release)

    def _rebuild_grid(self):
        for c in self.grid.get_children():
            self.grid.remove(c)
        n = len(self.items)
        cols = n if n <= 4 else (math.ceil(n / 2) if n <= 8 else 5)
        for idx, it in enumerate(self.items):
            w = it["win"]
            eb = Gtk.EventBox()
            eb.set_size_request(CARD_W, CARD_H)
            eb.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK)
            eb.connect("button-press-event", lambda widget, ev, i=idx: (self._set_sel(i), self.commit()) if ev.button == 1 else None)

            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            box.get_style_context().add_class("at-card")
            if idx == self.sel:
                box.get_style_context().add_class("at-card-sel")

            hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            ico = Gtk.Image.new_from_pixbuf(w.get_mini_icon())
            lbl = Gtk.Label(label=w.get_name() or "Окно")
            lbl.set_xalign(0.0); lbl.set_ellipsize(Pango.EllipsizeMode.END); lbl.set_max_width_chars(20); lbl.set_max_width_chars(20)
            lbl.get_style_context().add_class("at-title")
            cls_b = Gtk.Button(label="✕"); cls_b.get_style_context().add_class("at-close")
            cls_b.connect("clicked", lambda *a, i=idx: self.close_item(i))
            hdr.pack_start(ico, False, False, 0); hdr.pack_start(lbl, True, True, 0); hdr.pack_start(cls_b, False, False, 0)
            box.pack_start(hdr, False, False, 0)

            da = Gtk.DrawingArea(); da.set_size_request(THUMB_W, THUMB_H)
            da.connect("draw", lambda widget, cr, item=it: self._draw_thumb(widget, cr, item))
            box.pack_start(da, True, True, 0)

            eb.add(box)
            it["card"] = box
            self.grid.attach(eb, idx % cols, idx // cols, 1, 1)
        self.grid.show_all()

    def _draw_thumb(self, widget, cr, item):
        W, H = widget.get_allocated_width(), widget.get_allocated_height()
        cr.set_antialias(cairo.ANTIALIAS_BEST)
        _rrect(cr, 0, 0, W, H, 7); cr.clip()
        cr.set_source_rgba(0.05, 0.06, 0.08, 0.85); cr.paint()
        pb = item["thumb"]
        if pb:
            pw, ph = pb.get_width(), pb.get_height()
            Gdk.cairo_set_source_pixbuf(cr, pb, (W - pw) // 2, (H - ph) // 2)
            cr.paint()
        else:
            ipb = item["win"].get_icon()
            if ipb:
                iw, ih = ipb.get_width(), ipb.get_height()
                Gdk.cairo_set_source_pixbuf(cr, ipb, (W - iw) // 2, (H - ih) // 2)
                cr.paint()
        cr.reset_clip()
        return False

    def _set_sel(self, idx):
        if not self.items:
            return
        self.sel = idx % len(self.items)
        for i, it in enumerate(self.items):
            if it["card"]:
                sc = it["card"].get_style_context()
                sc.add_class("at-card-sel") if i == self.sel else sc.remove_class("at-card-sel")

    def step(self, delta):
        if self.active and self.items:
            self._set_sel(self.sel + delta)

    def close_item(self, idx):
        if 0 <= idx < len(self.items):
            w = self.items.pop(idx)["win"]
            w.close(GdkX11.x11_get_server_time(self.get_window()))
            if not self.items:
                self.cancel()
            else:
                self.sel = min(self.sel, len(self.items) - 1)
                self._rebuild_grid()

    def _activate_x11_window(self, win, ts):
        try:
            if win.is_minimized():
                win.unminimize(ts)
            win.activate(ts)
            dpy = xdisplay.Display()
            root = dpy.screen().root
            xwin = dpy.create_resource_object("window", win.get_xid())
            atom = dpy.intern_atom("_NET_ACTIVE_WINDOW")
            from Xlib import protocol
            ev = protocol.event.ClientMessage(
                window=xwin,
                client_type=atom,
                data=(32, [2, ts, 0, 0, 0])
            )
            root.send_event(ev, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
            dpy.flush()
        except Exception:
            pass

    def commit(self):
        if not self.active:
            return
        self.active = False
        target = self.items[self.sel]["win"] if (self.items and 0 <= self.sel < len(self.items)) else None
        ts = int(GLib.get_monotonic_time() // 1000) & 0xFFFFFFFF
        self.hide()
        if target:
            xid = target.get_xid()
            if xid in self.mru_xids:
                self.mru_xids.remove(xid)
            self.mru_xids.insert(0, xid)
            GLib.idle_add(self._activate_x11_window, target, ts)

    def cancel(self):
        self.active = False
        self.hide()

def start_x11_grabber(app):
    dpy = xdisplay.Display()
    root = dpy.screen().root
    try:
        composite.redirect_subwindows(root, composite.RedirectAutomatic)
    except Exception:
        pass
    tab_code = dpy.keysym_to_keycode(XK.XK_Tab)
    iso_left = dpy.keysym_to_keycode(XK.string_to_keysym("ISO_Left_Tab"))
    esc_code = dpy.keysym_to_keycode(XK.XK_Escape)
    left_code = dpy.keysym_to_keycode(XK.XK_Left)
    right_code = dpy.keysym_to_keycode(XK.XK_Right)
    ret_code = dpy.keysym_to_keycode(XK.XK_Return)
    alt_codes = {
        kc for kc in (
            dpy.keysym_to_keycode(XK.XK_Alt_L),
            dpy.keysym_to_keycode(XK.XK_Alt_R),
            dpy.keysym_to_keycode(XK.XK_Meta_L),
            dpy.keysym_to_keycode(XK.XK_Meta_R),
            64, 108
        ) if kc > 0
    }

    for mod in (0, X.Mod2Mask, X.LockMask, X.Mod2Mask | X.LockMask):
        for sh in (0, X.ShiftMask):
            m = X.Mod1Mask | mod | sh
            root.grab_key(tab_code, m, True, X.GrabModeAsync, X.GrabModeAsync)
            if iso_left:
                root.grab_key(iso_left, m, True, X.GrabModeAsync, X.GrabModeAsync)
    dpy.sync()

    grabbed = False
    while True:
        ev = dpy.next_event()
        if ev.type == X.KeyPress:
            kc = ev.detail
            rev = bool(ev.state & X.ShiftMask) or (kc == iso_left)
            if kc in (tab_code, iso_left):
                if not grabbed:
                    root.grab_keyboard(True, X.GrabModeAsync, X.GrabModeAsync, X.CurrentTime)
                    dpy.sync()
                    grabbed = True
                GLib.idle_add(app.open_switcher, rev)
            elif grabbed and kc == right_code:
                GLib.idle_add(app.step, 1)
            elif grabbed and kc == left_code:
                GLib.idle_add(app.step, -1)
            elif grabbed and kc == ret_code:
                if grabbed:
                    dpy.ungrab_keyboard(X.CurrentTime); dpy.sync(); grabbed = False
                GLib.idle_add(app.commit)
            elif grabbed and kc == esc_code:
                if grabbed:
                    dpy.ungrab_keyboard(X.CurrentTime); dpy.sync(); grabbed = False
                GLib.idle_add(app.cancel)
        elif ev.type == X.KeyRelease and ev.detail in alt_codes:
            if grabbed:
                dpy.ungrab_keyboard(X.CurrentTime)
                dpy.sync()
                grabbed = False
            GLib.idle_add(app.commit)

if __name__ == "__main__":
    app = SporeAltTab()
    def _on_theme_reload(*a):
        app._apply_css()
        GLib.timeout_add(450, lambda: (app._bg_refresh_thumbs(), False)[1])
    signal.signal(signal.SIGUSR1, lambda *a: GLib.idle_add(_on_theme_reload))
    threading.Thread(target=start_x11_grabber, args=(app,), daemon=True).start()
    Gtk.main()
