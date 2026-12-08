#!/usr/bin/env python3
import os, json, subprocess, colorsys, gi
gi.require_version("Gtk", "3.0")
gi.require_version("Wnck", "3.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, Wnck, GLib
from bar_core import ICONS, PIN_FILE, get_accent, load_pixbuf, resolve_default_browser
from bar_preview import TaskPreviewManager

IGNORE = {"xfdesktop", "plank", "eww", "xfce4-panel", "wrapper-2.0", "xfce4-notifyd", "spore-bar.py"}

class SporeTaskButton(Gtk.EventBox):
    def __init__(self, taskbar, item):
        super().__init__()
        self.tb, self.item = taskbar, item
        self.hover_a, self.open_a, self.act_a, self.hovered = 0.0, 0.0, 0.0, False
        self.cur_x, self.target_x, self.drag_dx, self.is_dragging = 0.0, 0.0, 0.0, False
        self._spring_tid = None
        self.set_visible_window(True); self.set_app_paintable(True)

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        box.set_margin_start(11); box.set_margin_end(11); box.set_valign(Gtk.Align.CENTER)
        pb = load_pixbuf(item["icon"], 18) or item.get("wnck_icon") or load_pixbuf(f"{ICONS}/dock-apps.svg", 18)
        if pb and (pb.get_width() != 18 or pb.get_height() != 18):
            pb = pb.scale_simple(18, 18, GdkPixbuf.InterpType.BILINEAR)
        box.pack_start(Gtk.Image.new_from_pixbuf(pb) if pb else Gtk.Image(), False, False, 0)
        self.badge = Gtk.Label(); self.badge.get_style_context().add_class("task-badge")
        box.pack_start(self.badge, False, False, 0); self.add(box)

        self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK |
                        Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK)
        self.connect("draw", self.on_draw)
        def on_ent(w, e):
            self.hovered = True
            if w.get_window(): w.get_window().set_cursor(Gdk.Cursor.new_from_name(w.get_display(), "pointer"))
            self.tb.preview.schedule_show(self)
        def on_lve(w, e):
            self.hovered = False
            if w.get_window(): w.get_window().set_cursor(None)
            self.tb.preview.schedule_hide()
        self.connect("enter-notify-event", on_ent)
        self.connect("leave-notify-event", on_lve)
        targets = [
            Gtk.TargetEntry.new("text/uri-list", 0, 0),
            Gtk.TargetEntry.new("x-special/gnome-icon-list", 0, 1),
            Gtk.TargetEntry.new("UTF8_STRING", 0, 2),
            Gtk.TargetEntry.new("STRING", 0, 3),
        ]
        self.drag_dest_set(Gtk.DestDefaults.DROP, targets, Gdk.DragAction.COPY | Gdk.DragAction.MOVE | Gdk.DragAction.LINK)
        self.connect("drag-motion", self.on_drag_motion)
        self.connect("drag-leave", self.on_drag_leave)
        self.connect("drag-data-received", self.on_btn_drop)
        self.connect("button-press-event", self.on_press)
        self.connect("motion-notify-event", self.on_motion)
        self.connect("button-release-event", self.on_release)

    def _cancel_spring(self):
        if self._spring_tid is not None:
            GLib.source_remove(self._spring_tid)
            self._spring_tid = None

    def _on_spring_trigger(self):
        self._spring_tid = None
        wins = self.item.get("wins", [])
        if not wins:
            return False
        ts = Gtk.get_current_event_time()
        target = next((w for w in wins if not w.is_minimized()), wins[0])
        if target.is_minimized():
            target.unminimize(ts)
        target.activate(ts)
        if len(wins) > 1:
            self.tb.preview.schedule_show(self)
        return False

    def on_drag_motion(self, w, ctx, x, y, t):
        self.hovered = True
        Gdk.drag_status(ctx, Gdk.DragAction.COPY, t)
        if self.item.get("wins") and self._spring_tid is None:
            self._spring_tid = GLib.timeout_add(1800, self._on_spring_trigger)
        return True

    def on_drag_leave(self, w, ctx, t):
        self.hovered = False
        self._cancel_spring()

    def on_btn_drop(self, w, ctx, x, y, sel, info, t):
        self.hovered = False
        self._cancel_spring()
        from bar_core import parse_desktop_file
        raw = sel.get_text() or (sel.get_data().decode("utf-8", errors="ignore") if sel.get_data() else "")
        for u in (sel.get_uris() or [raw]):
            parsed = parse_desktop_file(u)
            if parsed:
                GLib.idle_add(self.tb.add_pin, parsed)

    def get_w(self):
        return 54 if len(self.item.get("wins", [])) > 1 else 42

    def on_draw(self, widget, cr):
        w, h = self.get_w(), 30
        _, (r, g, b) = self.tb.accent
        if self.act_a > 0.01: cr.set_source_rgba(r, g, b, 0.16 * self.act_a); cr.rectangle(0, 0, w, h); cr.fill()
        elif self.open_a > 0.01: cr.set_source_rgba(1, 1, 1, 0.04 * self.open_a); cr.rectangle(0, 0, w, h); cr.fill()
        if self.hover_a > 0.01 or self.is_dragging:
            cr.set_source_rgba(1, 1, 1, 0.16 if self.is_dragging else 0.10 * self.hover_a)
            cr.rectangle(0, 0, w, h); cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.08); cr.rectangle(w - 1, 0, 1, h); cr.fill()
        if self.open_a > 0.01 or self.act_a > 0.01:
            prog = max(self.open_a, self.act_a); lw = (w - 4) * prog
            cr.set_source_rgba(r, g, b, self.act_a) if self.act_a > 0.05 else cr.set_source_rgba(1, 1, 1, 0.35 * self.open_a)
            cr.rectangle((w - lw) / 2.0, h - 2, lw, 2); cr.fill()
        return False

    def on_press(self, w, ev):
        self.tb.preview.close()
        if ev.button == 1:
            self.press_x = ev.x_root
            self.start_btn_x = self.cur_x
            self.is_dragging = False
            self.tb.bring_to_front(self)
            seat = Gdk.Display.get_default().get_default_seat()
            if seat and self.get_window():
                seat.grab(self.get_window(), Gdk.SeatCapabilities.POINTER, False, None, ev, None, None)
        elif ev.button == 3:
            self.tb.show_context_menu(self.item, ev)

    def on_motion(self, w, ev):
        if not (ev.state & Gdk.ModifierType.BUTTON1_MASK): return
        ids = [p["id"] for p in self.tb.pins]
        if self.item["id"] not in ids:
            return
        dx = ev.x_root - getattr(self, "press_x", ev.x_root)
        if not self.is_dragging and abs(dx) > 5:
            self.is_dragging = True
            self.start_btn_x = self.cur_x
        if self.is_dragging:
            max_x = max(0.0, getattr(self.tb, "pinned_end_x", 300.0) - self.get_w() + 6.0)
            self.cur_x = max(-6.0, min(max_x, self.start_btn_x + dx))
            self.tb.move(self, int(max(0.0, self.cur_x)), 0)
            if hasattr(self.tb, "wake_anim"): self.tb.wake_anim()
            idx = ids.index(self.item["id"])
            if idx + 1 < len(ids):
                nxt = self.tb.buttons.get(ids[idx + 1])
                if nxt and (self.cur_x + self.get_w()) >= (nxt.target_x + nxt.get_w() * 0.45):
                    self.tb.step_move(self.item["id"], 1)
            if idx - 1 >= 0:
                prv = self.tb.buttons.get(ids[idx - 1])
                if prv and self.cur_x <= (prv.target_x + prv.get_w() * 0.55):
                    self.tb.step_move(self.item["id"], -1)

    def on_release(self, w, ev):
        self.tb.preview.close()
        if ev.button == 1:
            seat = Gdk.Display.get_default().get_default_seat()
            if seat: seat.ungrab()
            was_drag = self.is_dragging
            self.is_dragging = False
            if was_drag:
                self.tb.save_pins()
                self.tb.sync()
            else:
                self.tb.activate_item(self.item)

class SporeTaskbar(Gtk.Fixed):
    def __init__(self):
        super().__init__()
        self.accent = get_accent()
        self.preview = TaskPreviewManager()
        self.pins = json.load(open(PIN_FILE)) if os.path.exists(PIN_FILE) else []
        br = resolve_default_browser()
        if br:
            for p in self.pins:
                if p.get("id") in ("firefox", "browser"):
                    p.update(br)
        self.buttons, self.order, self.cycle_idx = {}, [], {}
        self.sep_x = None
        self.pinned_end_x = 0.0
        self.set_app_paintable(True)
        self.connect("draw", self.on_bar_draw)
        self.screen = Wnck.Screen.get_default()
        self.screen.force_update()
        for sig in ("window-opened", "window-closed", "active-window-changed", "active-workspace-changed"):
            self.screen.connect(sig, lambda *a: self.sync())
        self.sync()
        GLib.timeout_add(16, self.tick_anim)

    def bring_to_front(self, btn):
        x = int(round(btn.cur_x))
        self.remove(btn)
        self.put(btn, x, 0)
        if btn.get_window(): btn.get_window().raise_()

    def save_pins(self):
        json.dump(self.pins, open(PIN_FILE, "w"), indent=2, ensure_ascii=False)

    def add_pin(self, item):
        if not any(p["id"] == item["id"] for p in self.pins):
            self.pins.append(item); self.save_pins(); self.sync(); self.queue_resize(); self.queue_draw()
        return False

    def ensure_pinned(self, item):
        if not any(p["id"] == item["id"] for p in self.pins):
            self.pins.append({"id": item["id"], "name": item["name"], "classes": item.get("classes", [item["id"]]), "cmd": item["cmd"], "icon": item["icon"]})
            self.sync()

    def step_move(self, app_id, direction):
        ids = [p["id"] for p in self.pins]
        if app_id not in ids: return False
        i = ids.index(app_id); j = i + direction
        if 0 <= j < len(self.pins):
            self.pins[i], self.pins[j] = self.pins[j], self.pins[i]
            self.sync(); return True
        return False

    def activate_item(self, item):
        wins = item.get("wins", [])
        if not wins: subprocess.Popen(item["cmd"], shell=True, start_new_session=True)
        elif len(wins) == 1:
            if wins[0].is_active(): self.preview.capture_window(wins[0]); wins[0].minimize()
            else: wins[0].activate(Gtk.get_current_event_time())
        else:
            idx = (self.cycle_idx.get(item["id"], -1) + 1) % len(wins)
            self.cycle_idx[item["id"]] = idx; wins[idx].activate(Gtk.get_current_event_time())

    def show_context_menu(self, item, ev):
        menu = Gtk.Menu()
        mi_open = Gtk.MenuItem(label="Открыть окно")
        mi_open.connect("activate", lambda *a: subprocess.Popen(item["cmd"], shell=True, start_new_session=True))
        menu.append(mi_open)
        menu.append(Gtk.SeparatorMenuItem())
        is_pin = any(p["id"] == item["id"] for p in self.pins)
        mi_pin = Gtk.MenuItem(label="Открепить от панели" if is_pin else "Закрепить на панели")
        mi_pin.connect("activate", lambda *a: self.toggle_pin(item, is_pin))
        menu.append(mi_pin)
        if item.get("wins"):
            mi_cls = Gtk.MenuItem(label="Закрыть все окна")
            mi_cls.connect("activate", lambda *a: [w.close(Gtk.get_current_event_time()) for w in item["wins"]])
            menu.append(mi_cls)
        menu.show_all(); menu.popup_at_pointer(ev)

    def toggle_pin(self, item, is_pin):
        if is_pin: self.pins = [p for p in self.pins if p["id"] != item["id"]]
        else: self.pins.append({"id": item["id"], "name": item["name"], "classes": [item["id"]], "cmd": item["cmd"], "icon": item["icon"]})
        self.save_pins(); self.sync()

    def sync(self):
        act_w = self.screen.get_active_window()
        if act_w and not act_w.is_skip_tasklist(): self.preview.capture_window(act_w)
        all_wins = [w for w in self.screen.get_windows() if not w.is_skip_tasklist()]
        self.preview.cleanup_cache({w.get_xid() for w in all_wins})
        used, items = set(), []
        for p in self.pins:
            m = [w for w in all_wins if any(c in (w.get_class_group_name() or "").lower() or c in (w.get_class_instance_name() or "").lower() for c in p["classes"])]
            for w in m: used.add(w.get_xid())
            items.append({**p, "wins": m, "active": any(w == act_w for w in m)})
        extra = {}
        for w in all_wins:
            if w.get_xid() in used: continue
            cls = (w.get_class_instance_name() or w.get_class_group_name() or "app").lower()
            if cls in IGNORE or cls.startswith("wrapper"): continue
            if cls not in extra:
                extra[cls] = {"id": cls, "name": cls.capitalize(), "classes": [cls], "cmd": f"{cls} &", "icon": cls, "wnck_icon": w.get_mini_icon(), "wins": [], "active": False}
            extra[cls]["wins"].append(w)
            if w == act_w: extra[cls]["active"] = True
        items.extend(extra.values())
        self.order = [it["id"] for it in items]
        for old_id in list(self.buttons.keys()):
            if old_id not in self.order:
                btn = self.buttons.pop(old_id)
                btn._cancel_spring()
                self.remove(btn)
        pin_count = len(self.pins)
        has_extra = len(items) > pin_count
        self.sep_x = None
        x_acc = 0
        for idx, it in enumerate(items):
            if idx == pin_count and pin_count > 0 and has_extra:
                self.sep_x = x_acc + 6
                x_acc += 12
            btn = self.buttons.get(it["id"])
            if not btn:
                btn = SporeTaskButton(self, it); btn.cur_x = float(x_acc)
                self.buttons[it["id"]] = btn; self.put(btn, x_acc, 0)
            btn.item = it; btn.target_x = float(x_acc)
            wb = btn.get_w(); btn.set_size_request(wb, 30)
            cnt = len(it["wins"]); btn.badge.set_text(str(cnt) if cnt > 1 else "")
            x_acc += wb
            if idx < pin_count:
                self.pinned_end_x = float(x_acc)
        if pin_count == 0:
            self.pinned_end_x = 0.0
        self.set_size_request(max(x_acc, 40), 30)
        self.show_all()
        for btn in self.buttons.values(): btn.badge.set_visible(len(btn.item["wins"]) > 1)

    def on_bar_draw(self, widget, cr):
        if self.sep_x is not None:
            _, (r, g, b) = self.accent
            h, l, sat = colorsys.rgb_to_hls(r, g, b)
            cr_r, cr_g, cr_b = colorsys.hls_to_rgb((h + 0.5) % 1.0, max(0.58, min(0.76, l)), max(0.65, sat))
            cr.set_source_rgba(cr_r, cr_g, cr_b, 0.85)
            cr.rectangle(self.sep_x - 1, 7, 2, 16)
            cr.fill()
        return False

    def tick_anim(self):
        any_moved = False
        for btn in self.buttons.values():
            t_open = 1.0 if btn.item["wins"] else 0.0
            t_act = 1.0 if btn.item["active"] else 0.0
            t_hov = 1.0 if getattr(btn, "hovered", False) else 0.0
            d_open = t_open - btn.open_a
            d_act = t_act - btn.act_a
            d_hov = t_hov - btn.hover_a
            d_x = 0.0 if btn.is_dragging else (btn.target_x - btn.cur_x)

            dirty = btn.is_dragging
            if abs(d_open) > 0.005: btn.open_a += d_open * 0.22; dirty = True
            elif btn.open_a != t_open: btn.open_a = t_open; dirty = True

            if abs(d_act) > 0.005: btn.act_a += d_act * 0.22; dirty = True
            elif btn.act_a != t_act: btn.act_a = t_act; dirty = True

            if abs(d_hov) > 0.005: btn.hover_a += d_hov * 0.28; dirty = True
            elif btn.hover_a != t_hov: btn.hover_a = t_hov; dirty = True

            if abs(d_x) > 0.3:
                btn.cur_x += d_x * 0.25
                self.move(btn, int(round(btn.cur_x)), 0)
                dirty = True
            elif not btn.is_dragging and btn.cur_x != btn.target_x:
                btn.cur_x = btn.target_x
                self.move(btn, int(round(btn.cur_x)), 0)
                dirty = True

            if dirty:
                btn.queue_draw()
                any_moved = True
        if any_moved:
            self.queue_draw()
        return True
