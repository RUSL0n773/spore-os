#!/usr/bin/env python3
import os
import time
import subprocess
from Xlib import X, display, protocol

class ThemeApplyGuard:
    def __init__(self):
        self.dpy = None
        self.root = None
        self.locked = False

    def lock(self):
        try:
            self.dpy = display.Display()
            self.root = self.dpy.screen().root
            # Блокируем только клики и клавиатуру; курсор продолжает свободно двигаться
            res_p = self.root.grab_pointer(
                True, 0, X.GrabModeAsync, X.GrabModeAsync,
                X.NONE, X.NONE, X.CurrentTime
            )
            res_k = self.root.grab_keyboard(
                True, X.GrabModeAsync, X.GrabModeAsync, X.CurrentTime
            )
            self.dpy.sync()
            self.locked = (res_p == X.GrabSuccess or res_k == X.GrabSuccess)
        except Exception:
            self.locked = False

    def _find_visible_top_window(self):
        if not self.dpy or not self.root:
            return None
        try:
            net_client_list = self.dpy.intern_atom("_NET_CLIENT_LIST_STACKING")
            net_wm_state = self.dpy.intern_atom("_NET_WM_STATE")
            skip_taskbar = self.dpy.intern_atom("_NET_WM_STATE_SKIP_TASKBAR")
            hidden_state = self.dpy.intern_atom("_NET_WM_STATE_HIDDEN")
            wm_type = self.dpy.intern_atom("_NET_WM_WINDOW_TYPE")
            type_normal = self.dpy.intern_atom("_NET_WM_WINDOW_TYPE_NORMAL")

            prop = self.root.get_full_property(net_client_list, X.AnyPropertyType)
            if not prop:
                return None

            scr_w = self.dpy.screen().width_in_pixels
            scr_h = self.dpy.screen().height_in_pixels

            for wid in reversed(prop.value):
                win = self.dpy.create_resource_object("window", wid)
                attrs = win.get_attributes()
                if attrs.map_state != X.IsViewable:
                    continue

                st = win.get_full_property(net_wm_state, X.AnyPropertyType)
                st_vals = set(st.value) if st else set()
                if skip_taskbar in st_vals or hidden_state in st_vals:
                    continue

                wt = win.get_full_property(wm_type, X.AnyPropertyType)
                if wt and type_normal not in wt.value:
                    continue

                geom = win.get_geometry()
                coords = self.root.translate_coords(win, 0, 0)
                wx, wy = coords.x, coords.y
                # Проверяем, что окно реально в пределах виртуального экрана (учитывая 2-й монитор)
                if geom.width >= 80 and geom.height >= 60:
                    if 0 <= wx < scr_w and 0 <= wy < scr_h:
                        return win, wx, wy, geom.width, geom.height
        except Exception:
            pass
        return None

    def touch_top_window(self):
        """Синтетический клик/активация верхней части окна для принудительного рефреша рамки и GTK."""
        if not self.dpy or not self.root:
            return
        found = self._find_visible_top_window()
        if not found:
            return
        win, wx, wy, ww, wh = found
        try:
            # 1. Активируем окно через EWMH
            atom_act = self.dpy.intern_atom("_NET_ACTIVE_WINDOW")
            ev_act = protocol.event.ClientMessage(
                window=win,
                client_type=atom_act,
                data=(32, [2, X.CurrentTime, 0, 0, 0])
            )
            self.root.send_event(ev_act, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)

            # 2. Отправляем синтетический клик в верхнюю полосу окна (10px от верха) без сдвига курсора
            rel_x = max(20, min(ww // 2, ww - 20))
            rel_y = 10
            abs_x = wx + rel_x
            abs_y = max(32, wy + rel_y)

            for ev_cls in (protocol.event.ButtonPress, protocol.event.ButtonRelease):
                ev = ev_cls(
                    time=X.CurrentTime,
                    root=self.root,
                    window=win,
                    child=X.NONE,
                    root_x=abs_x,
                    root_y=abs_y,
                    event_x=rel_x,
                    event_y=rel_y,
                    state=0,
                    detail=1,
                    same_screen=1
                )
                win.send_event(ev, propagate=True)

            # 3. Принудительная перерисовка Expose
            exp = protocol.event.Expose(
                window=win, x=0, y=0, width=ww, height=wh, count=0
            )
            win.send_event(exp, propagate=False)
            self.dpy.flush()
        except Exception:
            pass

    def verify_applied(self, expected_accent=None, timeout=2.5):
        """Ждём подтверждения записи CSS и живого xfdesktop перед возвратом ввода."""
        gtk_css = os.path.expanduser("~/.config/gtk-3.0/gtk.css")
        deadline = time.monotonic() + timeout
        acc_low = expected_accent.lower() if expected_accent else None

        while time.monotonic() < deadline:
            css_ok = True
            if acc_low and os.path.exists(gtk_css):
                try:
                    txt = open(gtk_css, "r", encoding="utf-8", errors="ignore").read().lower()
                    css_ok = (acc_low in txt)
                except Exception:
                    css_ok = False

            xfd_ok = (subprocess.run(["pgrep", "-x", "xfdesktop"], stdout=subprocess.DEVNULL).returncode == 0)
            if css_ok and xfd_ok:
                break
            time.sleep(0.05)

    def unlock(self):
        if not self.dpy:
            return
        try:
            self.dpy.ungrab_pointer(X.CurrentTime)
            self.dpy.ungrab_keyboard(X.CurrentTime)
            self.dpy.sync()
            self.dpy.close()
        except Exception:
            pass
        finally:
            self.dpy = None
            self.locked = False
