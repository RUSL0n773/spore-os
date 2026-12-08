#!/usr/bin/env python3
import os
import sys
import fcntl
import getpass
import subprocess
from datetime import datetime

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib
import cairo
import sys as _sys; _sys.path.insert(0, "/opt/spore") if "/opt/spore" not in _sys.path else None; from spore_i18n import tr, get_lang, apply_system_locale; apply_system_locale()

sys.path.insert(0, "/opt/spore/lock")
from lock_ui import draw_avatar_circle, apply_lock_css, make_lock_pwr_icon
from lock_backend import (
    check_password_pam, get_current_wallpaper, get_lock_cfg,
    get_spore_bar_theme, load_cover_pixbuf, make_blurred_pixbuf, get_battery_status
)

LOCK_FLAG = "/tmp/spore-lock.active"
DAYS_RU = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
MONTHS_RU = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
DAYS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

def set_lock_state(active: bool):
    try:
        if active:
            open(LOCK_FLAG, "w").close()
            subprocess.run(["pkill", "-STOP", "-f", "[s]pore-notifyd.py"], stderr=subprocess.DEVNULL)
        else:
            if os.path.exists(LOCK_FLAG):
                os.remove(LOCK_FLAG)
            subprocess.run(["pkill", "-CONT", "-f", "[s]pore-notifyd.py"], stderr=subprocess.DEVNULL)
    except Exception:
        pass

class SporeLockScreen:
    def __init__(self, test_seconds: int = 0):
        self.username = getpass.getuser()
        self.lock_cfg = get_lock_cfg()
        self.wp_path = get_current_wallpaper()
        self.bar_theme = get_spore_bar_theme(self.wp_path)
        self.mode = "ambient"
        self.idle_timer_id = None
        self.checking = False
        self.confirm_btn = None
        self.confirm_timer = None
        self.test_mode = test_seconds > 0

        self.display = Gdk.Display.get_default()
        self.windows = []
        self._build_monitors()
        apply_lock_css(self.bar_theme)

        for win in self.windows:
            win.show_all()

        self.stack.set_visible_child_name("ambient")
        self._update_clock()
        self._update_battery()
        self._update_submit_arrow()
        self._on_layout_changed()
        GLib.timeout_add(1000, self._update_clock)
        GLib.timeout_add_seconds(15, self._update_battery)

        if self.test_mode:
            GLib.timeout_add_seconds(test_seconds, self._force_quit)
        else:
            GLib.idle_add(self._grab_input)

    def _force_quit(self):
        try:
            self.display.get_default_seat().ungrab()
        except Exception:
            pass
        Gtk.main_quit()
        return False

    def _build_monitors(self):
        n_mon = self.display.get_n_monitors()
        primary_mon = self.display.get_primary_monitor() or self.display.get_monitor(0)
        for i in range(n_mon):
            mon = self.display.get_monitor(i)
            geom = mon.get_geometry()
            is_primary = (mon == primary_mon) or (i == 0 and primary_mon is None)
            win = Gtk.Window(type=Gtk.WindowType.TOPLEVEL if self.test_mode else Gtk.WindowType.POPUP)
            win.set_decorated(False)
            win.set_keep_above(True)
            win.set_app_paintable(True)
            win.move(geom.x, geom.y)
            win.set_default_size(geom.width, geom.height)
            win.fullscreen()
            if is_primary:
                self.primary_win = win
                self.w, self.h = geom.width, geom.height
                self.pb_clear = load_cover_pixbuf(self.wp_path, self.w, self.h)
                self.pb_blur = make_blurred_pixbuf(self.pb_clear, self.w, self.h)
                self._build_primary_ui(win)
            else:
                win.connect("draw", self._draw_secondary_bg)
            win.add_events(Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.KEY_RELEASE_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
            win.connect("key-press-event", self._on_key_press)
            win.connect("key-release-event", self._on_key_release)
            win.connect("button-press-event", self._on_pointer_wake)
            self.windows.append(win)

    def _draw_secondary_bg(self, widget, cr):
        cr.set_source_rgb(0.0235, 0.0275, 0.0353)
        cr.paint()
        return False

    def _build_primary_ui(self, win: Gtk.Window):
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(240)
        self.stack.set_hhomogeneous(True)
        self.stack.set_vhomogeneous(True)

        # Вариация 1: Часы и дата в левом нижнем углу (64x56 px)
        page_ambient = Gtk.Overlay()
        bg_ambient = Gtk.DrawingArea()
        bg_ambient.connect("draw", self._draw_ambient_bg)
        page_ambient.add(bg_ambient)

        amb_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        amb_col.set_valign(Gtk.Align.END)
        amb_col.set_halign(Gtk.Align.START)
        amb_col.set_margin_start(84)
        amb_col.set_margin_bottom(60)

        self.amb_time_lbl = Gtk.Label(label="12:00")
        self.amb_time_lbl.set_xalign(0.0)
        self.amb_time_lbl.get_style_context().add_class("lock-amb-time")

        self.amb_date_lbl = Gtk.Label(label="")
        self.amb_date_lbl.set_xalign(0.0)
        self.amb_date_lbl.get_style_context().add_class("lock-amb-date")

        amb_col.pack_start(self.amb_time_lbl, False, False, 0)
        amb_col.pack_start(self.amb_date_lbl, False, False, 0)

        page_ambient.add_overlay(amb_col)

        # Вариация 2: Размытые обои, урезанная панель под цвет обоев и центр macOS
        page_auth = Gtk.Overlay()
        bg_auth = Gtk.DrawingArea()
        bg_auth.connect("draw", self._draw_auth_bg)
        page_auth.add(bg_auth)

        top_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        top_bar.set_app_paintable(True)
        top_bar.get_style_context().add_class("lock-minibar")
        top_bar.set_size_request(-1, 30)
        top_bar.set_valign(Gtk.Align.START)
        top_bar.set_halign(Gtk.Align.FILL)
        def _draw_minibar(w, cr):
            th = self.bar_theme
            is_lt = (th.get("mode") == "light")
            bg = (242/255.0, 244/255.0, 248/255.0) if is_lt else tuple(c/255.0 for c in th.get("bg_rgb", (10, 12, 16)))
            op = 0.58 if is_lt else float(th.get("opacity", 0.85))
            r, g, b = th.get("accent_f", (0.48, 0.78, 0.55))
            alloc = w.get_allocation()
            cr.set_source_rgba(bg[0], bg[1], bg[2], op)
            cr.rectangle(0, 0, alloc.width, alloc.height)
            cr.fill()
            cr.set_source_rgba(r, g, b, 0.65)
            cr.rectangle(0, alloc.height - 1.5, alloc.width, 1.5)
            cr.fill()
            return False
        top_bar.connect("draw", _draw_minibar)

        left_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        left_box.set_valign(Gtk.Align.CENTER)

        lang_ev = Gtk.EventBox()
        lang_ev.set_visible_window(False)
        self.layout_badge = Gtk.Label(label="EN")
        self.layout_badge.get_style_context().add_class("lock-lang-text")
        lang_ev.add(self.layout_badge)
        lang_ev.connect("button-press-event", self._on_toggle_layout)
        left_box.pack_start(lang_ev, False, False, 0)

        self.bat_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        bat_sep = Gtk.Label(label="•")
        bat_sep.get_style_context().add_class("lock-mini-sep")
        self.bat_img = Gtk.Image()
        self.bat_lbl = Gtk.Label(label="")
        self.bat_lbl.get_style_context().add_class("lock-mini-date")
        self.bat_box.pack_start(bat_sep, False, False, 0)
        self.bat_box.pack_start(self.bat_img, False, False, 0)
        self.bat_box.pack_start(self.bat_lbl, False, False, 0)
        left_box.pack_start(self.bat_box, False, False, 0)

        top_bar.pack_start(left_box, False, False, 14)

        center_clock = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        center_clock.set_valign(Gtk.Align.CENTER)
        self.mini_date_lbl = Gtk.Label(label="")
        self.mini_date_lbl.get_style_context().add_class("lock-mini-date")
        sep_dot = Gtk.Label(label="•")
        sep_dot.get_style_context().add_class("lock-mini-sep")
        self.mini_time_lbl = Gtk.Label(label="")
        self.mini_time_lbl.get_style_context().add_class("lock-mini-time")
        center_clock.pack_start(self.mini_date_lbl, False, False, 0)
        center_clock.pack_start(sep_dot, False, False, 0)
        center_clock.pack_start(self.mini_time_lbl, False, False, 0)
        top_bar.set_center_widget(center_clock)

        pwr_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        pwr_box.set_valign(Gtk.Align.CENTER)
        is_lt_bar = (self.bar_theme.get("mode") == "light")
        for kind, label, cmd, need_confirm in [
            ("sleep", tr("Сон"), ["sh", "-c", "loginctl suspend || zzz"], False),
            ("reboot", tr("Рестарт"), ["sh", "-c", "loginctl reboot || sudo reboot"], True),
            ("off", tr("Выкл"), ["sh", "-c", "loginctl poweroff || sudo poweroff"], True),
        ]:
            is_danger = (kind == "off")
            btn = Gtk.Button()
            hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
            ico_da = make_lock_pwr_icon(kind, 13, is_lt_bar)
            hb.pack_start(ico_da, False, False, 0)
            if is_danger:
                btn.connect("enter-notify-event", lambda w, e, d=ico_da: (setattr(d, "is_danger_hov", True), d.queue_draw(), False)[-1])
                btn.connect("leave-notify-event", lambda w, e, d=ico_da: (setattr(d, "is_danger_hov", False), d.queue_draw(), False)[-1])
            lbl_w = Gtk.Label(label=label)
            hb.pack_start(lbl_w, False, False, 0)
            btn.add(hb)
            btn.lbl_w = lbl_w
            btn.get_style_context().add_class("lock-pwr-btn")
            if is_danger:
                btn.get_style_context().add_class("lock-pwr-danger")
            btn.set_can_focus(False)
            btn.connect("clicked", self._on_power_clicked, label, cmd, need_confirm)
            pwr_box.pack_start(btn, False, False, 0)
        top_bar.pack_end(pwr_box, False, False, 8)
        page_auth.add_overlay(top_bar)

        auth_center = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        auth_center.set_valign(Gtk.Align.CENTER)
        auth_center.set_halign(Gtk.Align.CENTER)

        self.avatar_area = Gtk.DrawingArea()
        self.avatar_area.set_size_request(104, 104)
        self.avatar_area.set_halign(Gtk.Align.CENTER)
        self.avatar_area.connect("draw", lambda w, cr: draw_avatar_circle(w, cr, self.username))

        user_lbl = Gtk.Label(label=self.username)
        user_lbl.get_style_context().add_class("lock-username")

        pass_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        pass_row.set_halign(Gtk.Align.CENTER)
        pass_row.set_margin_start(24)

        self.entry_wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.entry_wrap.get_style_context().add_class("lock-mac-box")
        self.entry_wrap.set_size_request(246, 36)

        self.pass_entry = Gtk.Entry()
        self.pass_entry.set_visibility(False)
        self.pass_entry.set_invisible_char("•")
        self.pass_entry.set_placeholder_text(tr("Введите пароль"))
        self.pass_entry.set_has_frame(False)
        self.pass_entry.set_property("caps-lock-warning", False)
        self.pass_entry.get_style_context().add_class("lock-entry")
        self.pass_entry.connect("activate", self._on_submit_password)
        self.pass_entry.connect("changed", self._on_entry_changed)
        self.pass_entry.set_margin_start(12)
        self.pass_entry.set_margin_end(6)
        self.entry_wrap.pack_start(self.pass_entry, True, True, 0)


        self.submit_btn = Gtk.Button()
        self.submit_img = Gtk.Image()
        self.submit_btn.add(self.submit_img)
        self.submit_btn.get_style_context().add_class("lock-arrow-btn")
        self.submit_btn.set_can_focus(False)
        self.submit_btn.connect("clicked", lambda *_: self._on_submit_password(self.pass_entry))
        self.submit_btn.connect("enter-notify-event", lambda *_: (self._update_submit_arrow(hov=True), False)[-1])
        self.submit_btn.connect("leave-notify-event", lambda *_: (self._update_submit_arrow(hov=False), False)[-1])

        pass_row.pack_start(self.entry_wrap, False, False, 0)
        pass_row.pack_start(self.submit_btn, False, False, 0)

        self.status_lbl = Gtk.Label(label="")
        self.status_lbl.get_style_context().add_class("lock-status")

        auth_center.pack_start(self.avatar_area, False, False, 0)
        auth_center.pack_start(user_lbl, False, False, 0)
        auth_center.pack_start(pass_row, False, False, 4)
        auth_center.pack_start(self.status_lbl, False, False, 0)
        page_auth.add_overlay(auth_center)

        self.stack.add_named(page_ambient, "ambient")
        self.stack.add_named(page_auth, "auth")
        win.add(self.stack)

    def _draw_ambient_bg(self, widget, cr):
        if self.pb_clear:
            Gdk.cairo_set_source_pixbuf(cr, self.pb_clear, 0, 0)
            cr.paint()
        else:
            cr.set_source_rgb(0.04, 0.05, 0.06)
            cr.paint()
        grad = cairo.LinearGradient(0, self.h, self.w * 0.42, self.h * 0.55)
        grad.add_color_stop_rgba(0.0, 0.02, 0.03, 0.04, 0.65)
        grad.add_color_stop_rgba(1.0, 0.02, 0.03, 0.04, 0.0)
        cr.set_source(grad)
        cr.paint()
        return False

    def _draw_auth_bg(self, widget, cr):
        if self.pb_blur:
            Gdk.cairo_set_source_pixbuf(cr, self.pb_blur, 0, 0)
            cr.paint()
            cr.set_source_rgba(0.02, 0.03, 0.04, 0.24)
            cr.paint()
        else:
            cr.set_source_rgb(0.0235, 0.0275, 0.0353)
            cr.paint()
        return False

    def _on_power_clicked(self, btn, orig_label, cmd, need_confirm):
        if not need_confirm or self.confirm_btn == btn:
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        if self.confirm_btn:
            self.confirm_btn.get_style_context().remove_class("lock-pwr-confirm")
            if hasattr(self.confirm_btn, "lbl_w"): self.confirm_btn.lbl_w.set_text(self.confirm_orig)
        self.confirm_btn, self.confirm_orig = btn, orig_label
        btn.get_style_context().add_class("lock-pwr-confirm")
        q_txt = tr("Точно выключить?") if orig_label == tr("Выкл") else tr("Точно перезагрузить?")
        if hasattr(btn, "lbl_w"): btn.lbl_w.set_text(q_txt)
        if self.confirm_timer:
            GLib.source_remove(self.confirm_timer)
        self.confirm_timer = GLib.timeout_add_seconds(3, self._reset_pwr_confirm)

    def _reset_pwr_confirm(self):
        if self.confirm_btn:
            self.confirm_btn.get_style_context().remove_class("lock-pwr-confirm")
            if hasattr(self.confirm_btn, "lbl_w"): self.confirm_btn.lbl_w.set_text(self.confirm_orig)
            self.confirm_btn = None
        self.confirm_timer = None
        return False

    def _update_submit_arrow(self, hov=False):
        from gi.repository import GdkPixbuf
        has_txt = bool(getattr(self, "pass_entry", None) and self.pass_entry.get_text())
        acc = self.bar_theme.get("accent") or "#7cc88c"
        if hov or has_txt:
            reps = {"#BG": acc, "#BGOP": "0.92", "#COLOR": acc, "#STROP": "1.0", "#FG": acc, "#FGOP": "0.96"}
        else:
            reps = {"#BG": "#ffffff", "#BGOP": "0.12", "#COLOR": "#ffffff", "#STROP": "0.24", "#FG": "#ffffff", "#FGOP": "0.65"}
        txt = open("/opt/spore/lock/submit-arrow.svg", "r", encoding="utf-8").read()
        for k, v in reps.items():
            txt = txt.replace(k, v)
        ld = GdkPixbuf.PixbufLoader.new_with_type("svg")
        ld.set_size(17, 17)
        ld.write(txt.encode("utf-8"))
        ld.close()
        if hasattr(self, "submit_img"):
            self.submit_img.set_from_pixbuf(ld.get_pixbuf())

    def _on_entry_changed(self, entry):
        ctx = self.submit_btn.get_style_context()
        ctx.add_class("lock-arrow-active") if entry.get_text() else ctx.remove_class("lock-arrow-active")
        self._update_submit_arrow()
        self._reset_idle_timer()

    def _switch_to_auth(self):
        if self.mode == "auth":
            self._reset_idle_timer()
            return
        self.mode = "auth"
        self.stack.set_visible_child_name("auth")
        self.pass_entry.grab_focus()
        self._reset_idle_timer()

    def _switch_to_ambient(self):
        if self.checking:
            return
        self.mode = "ambient"
        self.pass_entry.set_text("")
        self.status_lbl.set_text("")
        self.entry_wrap.get_style_context().remove_class("lock-mac-box-error")
        self.stack.set_visible_child_name("ambient")
        if self.idle_timer_id:
            GLib.source_remove(self.idle_timer_id)
            self.idle_timer_id = None

    def _reset_idle_timer(self, *args):
        if self.idle_timer_id:
            GLib.source_remove(self.idle_timer_id)
        self.idle_timer_id = GLib.timeout_add_seconds(15, self._on_idle_timeout)

    def _on_idle_timeout(self):
        self.idle_timer_id = None
        if self.mode == "auth" and not self.checking:
            self._switch_to_ambient()
        return False

    def _on_pointer_wake(self, widget, event):
        self._switch_to_auth() if self.mode == "ambient" else self._reset_idle_timer()
        return False

    def _get_shift_arrow_pb(self):
        if not hasattr(self, "_shift_pb"):
            from gi.repository import GdkPixbuf
            is_lt = (self.bar_theme.get("mode") == "light")
            col = "#1b1b1f" if is_lt else "#ffffff"
            raw = open("/opt/spore/lock/caps-shift.svg", "r", encoding="utf-8").read().replace("#COLOR", col).encode("utf-8")
            ld = GdkPixbuf.PixbufLoader.new_with_type("svg")
            ld.set_size(22, 16)
            ld.write(raw)
            ld.close()
            self._shift_pb = ld.get_pixbuf()
        return self._shift_pb

    def _sync_upper_indicator(self, shift_held=False):
        try:
            km = Gdk.Keymap.get_for_display(self.display)
            caps_on = bool(km and km.get_caps_lock_state())
        except Exception:
            caps_on = False
        if hasattr(self, "pass_entry"):
            if caps_on or shift_held:
                self.pass_entry.set_icon_from_pixbuf(Gtk.EntryIconPosition.SECONDARY, self._get_shift_arrow_pb())
            else:
                self.pass_entry.set_icon_from_pixbuf(Gtk.EntryIconPosition.SECONDARY, None)

    def _on_key_release(self, widget, event):
        is_sh = event.keyval in (Gdk.KEY_Shift_L, Gdk.KEY_Shift_R)
        st_sh = bool(event.state & Gdk.ModifierType.SHIFT_MASK) and not is_sh
        GLib.idle_add(self._sync_upper_indicator, st_sh)
        return False

    def _on_key_press(self, widget, event):
        is_sh = event.keyval in (Gdk.KEY_Shift_L, Gdk.KEY_Shift_R) or bool(event.state & Gdk.ModifierType.SHIFT_MASK)
        GLib.idle_add(self._sync_upper_indicator, is_sh)
        if event.keyval == Gdk.KEY_Escape:
            if self.mode == "auth":
                self._switch_to_ambient()
            return True
        if self.mode == "ambient":
            self._switch_to_auth()
            return True
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self._on_submit_password(self.pass_entry)
            return True
        GLib.idle_add(self._on_layout_changed)
        self._reset_idle_timer()
        return False

    def _on_submit_password(self, entry):
        pwd = entry.get_text()
        if self.checking or not pwd:
            return
        self.checking = True
        self.pass_entry.set_sensitive(False)
        self.status_lbl.set_text("")
        GLib.timeout_add(15, self._verify_worker, pwd)

    def _verify_worker(self, pwd: str):
        import threading
        def job():
            ok = check_password_pam(self.username, pwd)
            GLib.idle_add(self._on_verify_result, ok)
        threading.Thread(target=job, daemon=True).start()
        return False

    def _on_verify_result(self, ok: bool):
        if ok:
            self._force_quit()
        else:
            self.checking = False
            self.pass_entry.set_sensitive(True)
            self.pass_entry.set_text("")
            self.pass_entry.grab_focus()
            self.status_lbl.set_text(tr("Неверный пароль"))
            self.entry_wrap.get_style_context().add_class("lock-mac-box-error")
            self._reset_idle_timer()
        return False

    def _update_battery(self):
        pct, pb = get_battery_status()
        if pct is None:
            self.bat_box.hide()
        else:
            if pb:
                self.bat_img.set_from_pixbuf(pb)
                self.bat_img.set_visible(True)
            else:
                self.bat_img.set_visible(False)
            self.bat_lbl.set_text(f"{pct}%")
            self.bat_box.show_all()
        return True

    def _update_clock(self):
        now = datetime.now()
        t_str = now.strftime("%H:%M")
        self.amb_time_lbl.set_text(t_str)
        is_en = (get_lang() == "en")
        days = DAYS_EN if is_en else DAYS_RU
        months = MONTHS_EN if is_en else MONTHS_RU
        if is_en:
            self.amb_date_lbl.set_text(f"{days[now.weekday()]}, {months[now.month - 1]} {now.day}")
        else:
            self.amb_date_lbl.set_text(f"{days[now.weekday()]}, {now.day} {months[now.month - 1]}")
        self.mini_time_lbl.set_text(t_str)
        self.mini_date_lbl.set_text(f"{now.day} {months[now.month - 1][:3]}")
        return True

    def _on_toggle_layout(self, *args):
        subprocess.Popen(["sh", "-c", "xkblayout-state set +1 2>/dev/null || xdotool key ISO_Next_Group 2>/dev/null"])
        GLib.timeout_add(60, self._on_layout_changed)
        return True

    def _on_layout_changed(self, *args):
        try:
            from Xlib import display as xdisplay
            d = xdisplay.Display()
            grp = d.xkb_get_state(0x0100).group
            d.close()
            out = subprocess.check_output(["setxkbmap", "-query"], stderr=subprocess.DEVNULL, text=True)
            layouts = [ln.split(":", 1)[1].strip().split(",") for ln in out.splitlines() if ln.startswith("layout:")]
            if layouts and grp < len(layouts[0]):
                self.layout_badge.set_text(layouts[0][grp].upper()[:2])
                return
        except Exception:
            pass
        self.layout_badge.set_text("EN")

    def _grab_input(self):
        gdk_win = self.primary_win.get_window()
        if not gdk_win:
            return True
        self.primary_win.present()
        st = self.display.get_default_seat().grab(gdk_win, Gdk.SeatCapabilities.ALL, True, None, None, None)
        if st != Gdk.GrabStatus.SUCCESS:
            GLib.timeout_add(30, self._grab_input)
        return False

if __name__ == "__main__":
    test_sec = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[1] == "--test" else 0
    _lock_fd = open("/tmp/spore-lock.instance.lock", "w")
    try:
        fcntl.flock(_lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit(0)
    set_lock_state(True)
    try:
        SporeLockScreen(test_seconds=test_sec)
        Gtk.main()
    finally:
        set_lock_state(False)
