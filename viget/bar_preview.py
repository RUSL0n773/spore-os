#!/usr/bin/env python3
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
gi.require_version("Wnck", "3.0")
from gi.repository import Gtk, Gdk, GdkX11, GdkPixbuf, GLib, Wnck
try:
    from Xlib import display as xdisplay
    from Xlib.ext import composite
except Exception:
    xdisplay = None
from bar_core import ICONS, load_pixbuf
import sys as _sys; _sys.path.insert(0, "/opt/spore") if "/opt/spore" not in _sys.path else None; from spore_i18n import tr, apply_system_locale; apply_system_locale()

class TaskPreviewManager:
    def __init__(self):
        self.win = None
        self.cur_id = None
        self.show_timer = None
        self.hide_timer = None
        self.hovered_card = False
        self.cache = {}
        try:
            if xdisplay:
                self._comp_dpy = xdisplay.Display()
                composite.redirect_subwindows(self._comp_dpy.screen().root, composite.RedirectAutomatic)
                self._comp_dpy.sync()
        except Exception:
            pass
        try:
            self._wnck = Wnck.Screen.get_default()
            self._wnck.connect("active-window-changed", self._on_win_focus)
            self._wnck.connect("window-opened", lambda s, w: GLib.timeout_add(300, lambda: (self.capture_window(w, 188, 108), False)[1]))
        except Exception:
            pass

    def _on_win_focus(self, scr, prev_win):
        if prev_win:
            self.capture_window(prev_win, 188, 108)
        act = scr.get_active_window()
        if act:
            self.capture_window(act, 188, 108)
            GLib.timeout_add(220, lambda w=act: (self.capture_window(w, 188, 108), False)[1])

    def _bg_snap(self):
        try:
            for w in self._wnck.get_windows():
                if not w.is_skip_tasklist() and not w.is_minimized():
                    self.capture_window(w, 188, 108)
        except Exception:
            pass
        return True

    def cancel_timers(self):
        if self.show_timer:
            GLib.source_remove(self.show_timer); self.show_timer = None
        if self.hide_timer:
            GLib.source_remove(self.hide_timer); self.hide_timer = None

    def schedule_show(self, btn):
        self.cancel_timers()
        if self.win and self.cur_id == btn.item["id"]: return
        self._open(btn)

    def schedule_hide(self):
        if self.show_timer:
            GLib.source_remove(self.show_timer); self.show_timer = None
        if self.hide_timer:
            GLib.source_remove(self.hide_timer)
        self.hide_timer = GLib.timeout_add(45, self._check_hide)

    def _is_mouse_inside(self):
        if not self.win or not self.win.get_visible(): return False
        try:
            seat = Gdk.Display.get_default().get_default_seat()
            _, px, py = seat.get_pointer().get_position()
            wx, wy = self.win.get_position()
            ww, wh = self.win.get_size()
            return (wx - 6 <= px <= wx + ww + 6) and (wy - 34 <= py <= wy + wh + 6)
        except Exception:
            return False

    def _check_hide(self):
        if self._is_mouse_inside():
            return True
        self.hide_timer = None
        self.close()
        return False

    def close(self):
        self.cancel_timers()
        self.hovered_card = False
        self.cur_id = None
        if self.win:
            try: self.win.destroy()
            except Exception: pass
            self.win = None

    def capture_window(self, wn, tw=192, th=114):
        if not wn: return None
        xid = wn.get_xid()
        if not wn.is_minimized():
            try:
                disp = GdkX11.X11Display.get_default()
                disp.error_trap_push()
                gdk_win = GdkX11.X11Window.foreign_new_for_display(disp, xid)
                pb = None
                if gdk_win:
                    w, h = gdk_win.get_width(), gdk_win.get_height()
                    if w >= 20 and h >= 20:
                        pb = Gdk.pixbuf_get_from_window(gdk_win, 0, 0, w, h)
                if disp.error_trap_pop() != 0:
                    pb = None
                if pb:
                            sc = min(tw / float(w), th / float(h))
                            res = pb.scale_simple(max(1, int(w * sc)), max(1, int(h * sc)), GdkPixbuf.InterpType.TILES)
                            if res:
                                px = res.get_pixels()
                                if px and max(px[::max(4, len(px)//160)]) > 0:
                                    self.cache[xid] = res
                                    return res
            except Exception:
                pass
        return self.cache.get(xid)

    def cleanup_cache(self, active_xids):
        for k in list(self.cache.keys()):
            if k not in active_xids: self.cache.pop(k, None)

    def _open(self, btn):
        self.show_timer = None
        if not getattr(btn, "hovered", False): return False
        self.close()
        item, wins = btn.item, btn.item.get("wins", [])
        self.cur_id = item["id"]

        w = Gtk.Window(type=Gtk.WindowType.POPUP)
        w.set_decorated(False); w.set_resizable(False)
        w.set_skip_taskbar_hint(True); w.set_skip_pager_hint(True)
        w.set_keep_above(True); w.stick()

        w.get_style_context().add_class("spore-card")
        outer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        inner.set_margin_top(7); inner.set_margin_bottom(7)
        inner.set_margin_start(8); inner.set_margin_end(8)
        outer.add(inner)

        app_pb = load_pixbuf(item["icon"], 16) or item.get("wnck_icon") or load_pixbuf(f"{ICONS}/dock-apps.svg", 16)
        if app_pb and (app_pb.get_width() != 16 or app_pb.get_height() != 16):
            app_pb = app_pb.scale_simple(16, 16, GdkPixbuf.InterpType.TILES)

        if not wins:
            lbl = Gtk.Label(label=item.get("name", item["id"]))
            lbl.get_style_context().add_class("prev-title"); lbl.set_margin_start(4); lbl.set_margin_end(4)
            inner.pack_start(lbl, False, False, 0)
        else:
            for wn in wins[:5]:
                shot = self.capture_window(wn, 188, 108)
                card_eb = Gtk.EventBox()
                card_eb.set_visible_window(False)
                card_eb.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)

                card_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
                card_box.get_style_context().add_class("prev-win-active" if wn.is_active() else "prev-win-card")

                hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                hdr.set_margin_top(6); hdr.set_margin_start(8); hdr.set_margin_end(6)
                if app_pb:
                    hdr.pack_start(Gtk.Image.new_from_pixbuf(app_pb), False, False, 0)
                t_lbl = Gtk.Label(label=wn.get_name() or item.get("name", tr("Окно")))
                t_lbl.get_style_context().add_class("prev-title"); t_lbl.set_xalign(0.0); t_lbl.set_ellipsize(3); t_lbl.set_max_width_chars(22)
                hdr.pack_start(t_lbl, True, True, 0)

                cls_b = Gtk.Button(label="✕")
                cls_b.get_style_context().add_class("prev-cls-btn")
                cls_b.connect("clicked", lambda b, win_obj=wn: (win_obj.close(Gtk.get_current_event_time()), self.close()))
                hdr.pack_end(cls_b, False, False, 0)
                card_box.pack_start(hdr, False, False, 0)

                tf = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
                tf.set_margin_start(6); tf.set_margin_end(6); tf.set_margin_bottom(6)
                tf.get_style_context().add_class("prev-thumb-bg")

                if shot:
                    tf.set_size_request(max(120, shot.get_width()), shot.get_height())
                    img = Gtk.Image.new_from_pixbuf(shot)
                    img.set_halign(Gtk.Align.CENTER); img.set_valign(Gtk.Align.CENTER)
                    tf.pack_start(img, True, True, 0)
                else:
                    tf.set_size_request(176, 98)
                    big_pb = load_pixbuf(item["icon"], 38) or item.get("wnck_icon") or load_pixbuf(f"{ICONS}/dock-apps.svg", 38)
                    if big_pb and (big_pb.get_width() != 38 or big_pb.get_height() != 38):
                        big_pb = big_pb.scale_simple(38, 38, GdkPixbuf.InterpType.TILES)
                    if big_pb:
                        ic_img = Gtk.Image.new_from_pixbuf(big_pb)
                        ic_img.set_halign(Gtk.Align.CENTER); ic_img.set_valign(Gtk.Align.CENTER)
                        tf.pack_start(ic_img, True, True, 0)

                card_box.pack_start(tf, False, False, 0)
                card_eb.add(card_box)
                def on_c_enter(eb, ev, cb=card_box):
                    cb.get_style_context().add_class("prev-win-card-hover")
                    gw = eb.get_window()
                    if gw: gw.set_cursor(Gdk.Cursor.new_for_display(Gdk.Display.get_default(), Gdk.CursorType.HAND2))
                def on_c_leave(eb, ev, cb=card_box):
                    if ev.detail == Gdk.NotifyType.INFERIOR: return
                    cb.get_style_context().remove_class("prev-win-card-hover")
                    gw = eb.get_window()
                    if gw: gw.set_cursor(None)
                card_eb.connect("enter-notify-event", on_c_enter)
                card_eb.connect("leave-notify-event", on_c_leave)
                card_eb.connect("button-press-event", lambda eb, ev, win_obj=wn: (win_obj.activate(Gtk.get_current_event_time()), self.close()) if ev.button == 1 else None)
                inner.pack_start(card_eb, False, False, 0)

        w.add(outer); w.show_all()
        top = btn.get_toplevel(); gw = top.get_window()
        _, win_x, win_y = gw.get_origin() if gw else (0, *top.get_position())
        pref_w = w.get_preferred_width()[1]
        x = max(6, min(top.get_allocated_width() - pref_w - 6, win_x + int(round(btn.cur_x)) + 44))
        w.move(x, win_y + 33); self.win = w
        return False
