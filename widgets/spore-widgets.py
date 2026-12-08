#!/usr/bin/env python3
import os, sys, json, signal, gi, cairo
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib

sys.path.insert(0, "/opt/spore/widgets")
from clock_render import draw_widget_card
import sys as _sys; _sys.path.insert(0, "/opt/spore") if "/opt/spore" not in _sys.path else None; from spore_i18n import tr, apply_system_locale; apply_system_locale()

CFG_PATH = os.path.expanduser("~/.config/spore/widgets.json")
PID_PATH = os.path.expanduser("~/.cache/spore/widgets.pid")

WIDGET_SPECS = {
    "clock_sq":   (tr("Часы"), "Классический циферблат в корпусе", 168, 168, "1×1"),
    "city_sq":    ("Город", "Местное время и часовой пояс", 168, 168, "1×1"),
    "world_wide": (tr("Мировые часы"), "Текущее время в 4 городах мира", 356, 168, "2×1"),
}

def load_widgets():
    if os.path.exists(CFG_PATH):
        try:
            data = json.load(open(CFG_PATH, encoding="utf-8"))
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return [{"id": "w1", "type": "clock_sq", "x": 1160, "y": 64}]

def save_widgets(items):
    os.makedirs(os.path.dirname(CFG_PATH), exist_ok=True)
    json.dump(items, open(CFG_PATH, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

class DesktopWidgetWin(Gtk.Window):
    def __init__(self, item, manager):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.item = item
        self.manager = manager
        self.drag = {"on": False, "ox": 0, "oy": 0}
        _, _, w, h, _ = WIDGET_SPECS.get(item["type"], WIDGET_SPECS["clock_sq"])
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_below(True)
        self.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
        self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_default_size(w, h)
        self.set_size_request(w, h)
        self.move(int(item.get("x", 100)), int(item.get("y", 64)))
        self.da = Gtk.DrawingArea()
        self.da.set_size_request(w, h)
        self.da.connect("draw", self._on_draw)
        self.add(self.da)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        self.connect("button-press-event", self._on_press)
        self.connect("motion-notify-event", self._on_motion)
        self.connect("button-release-event", self._on_release)
        self.show_all()

    def _on_draw(self, w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        alloc = w.get_allocation()
        draw_widget_card(cr, self.item["type"], alloc.width, alloc.height)
        return False

    def _on_press(self, w, ev):
        if ev.button == 1:
            wx, wy = self.get_position()
            self.drag = {"on": True, "ox": ev.x_root - wx, "oy": ev.y_root - wy}
            return True
        if ev.button == 3:
            self._popup_menu(ev)
            return True
        return False

    def _on_motion(self, w, ev):
        if self.drag["on"]:
            nx = max(0, int(ev.x_root - self.drag["ox"]))
            ny = max(34, int(ev.y_root - self.drag["oy"]))
            self.move(nx, ny)
            self.item["x"], self.item["y"] = nx, ny
            return True
        return False

    def _on_release(self, w, ev):
        if ev.button == 1 and self.drag["on"]:
            self.drag["on"] = False
            self.manager.persist()
            return True
        return False

    def _popup_menu(self, ev):
        menu = Gtk.Menu()
        m_add = Gtk.MenuItem(label="Добавить виджет...")
        m_add.connect("activate", lambda *a: self.manager.open_picker())
        menu.append(m_add)
        m_sz = Gtk.MenuItem(label="Размер и стиль")
        sub = Gtk.Menu()
        for k, (title, _, _, _, sz) in WIDGET_SPECS.items():
            it = Gtk.MenuItem(label=f"{title} ({sz})")
            it.connect("activate", lambda *a, tp=k: self.manager.change_type(self.item["id"], tp))
            sub.append(it)
        m_sz.set_submenu(sub)
        menu.append(m_sz)
        menu.append(Gtk.SeparatorMenuItem())
        m_del = Gtk.MenuItem(label="Убрать виджет")
        m_del.connect("activate", lambda *a: self.manager.remove_widget(self.item["id"]))
        menu.append(m_del)
        menu.show_all()
        menu.popup_at_pointer(ev)

class WidgetPickerWin(Gtk.Window):
    def __init__(self, manager):
        super().__init__(title="Виджеты SPORE OS")
        self.manager = manager
        self.set_default_size(640, 410)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_keep_above(True)
        prov = Gtk.CssProvider()
        prov.load_from_data(b"""
        window { background-color: #181a1e; color: #f3f4f6; font-family: "IBM Plex Sans", sans-serif; }
        .wp-title { font-size: 18px; font-weight: 700; color: #ffffff; }
        .wp-sub { font-size: 12px; color: #9ca3af; }
        .wp-seg { background-image: none; background-color: #2b2f38; border: 1px solid #3c424f; box-shadow: none; border-radius: 8px; padding: 6px 14px; color: #f3f4f6; font-weight: 600; }
        .wp-seg:hover { background-color: #363c48; border-color: #ff9500; color: #ffffff; }
        .wp-seg-on { background-color: #ff9500; border-color: #ff9500; color: #111317; font-weight: 700; }
        .wp-card { background-color: #22252b; border: 1px solid #2f343e; border-radius: 14px; padding: 14px; }
        """)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        root.set_margin_top(20); root.set_margin_bottom(20); root.set_margin_start(24); root.set_margin_end(24)
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        lbl = Gtk.Label(label="Часы и время"); lbl.set_xalign(0.0); lbl.get_style_context().add_class("wp-title")
        top.pack_start(lbl, True, True, 0)
        self.seg_btns = {}
        for sz, name in [("1×1", "Средний (1×1)"), ("2×1", "Большой (2×1)")]:
            b = Gtk.Button(label=name); b.get_style_context().add_class("wp-seg")
            b.connect("clicked", lambda *a, s=sz: self._set_size(s))
            self.seg_btns[sz] = b; top.pack_start(b, False, False, 0)
        root.pack_start(top, False, False, 0)
        self.grid = Gtk.FlowBox(); self.grid.set_selection_mode(Gtk.SelectionMode.NONE)
        self.grid.set_column_spacing(14); self.grid.set_row_spacing(14)
        root.pack_start(self.grid, True, True, 0)
        self.add(root); self._set_size("1×1"); self.show_all()

    def _set_size(self, sz):
        for k, b in self.seg_btns.items():
            sc = b.get_style_context()
            sc.add_class("wp-seg-on") if k == sz else sc.remove_class("wp-seg-on")
        for c in self.grid.get_children(): self.grid.remove(c)
        for k, (title, desc, w, h, s) in WIDGET_SPECS.items():
            if s != sz: continue
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); card.get_style_context().add_class("wp-card")
            da = Gtk.DrawingArea(); da.set_size_request(144 if s == "1×1" else 310, 144); da.set_halign(Gtk.Align.CENTER); da.set_valign(Gtk.Align.CENTER)
            da.connect("draw", lambda widget, cr, tp=k: draw_widget_card(cr, tp, widget.get_allocated_width(), widget.get_allocated_height()))
            card.pack_start(da, False, False, 0)
            t_lbl = Gtk.Label(label=title); t_lbl.get_style_context().add_class("wp-title")
            d_lbl = Gtk.Label(label=desc); d_lbl.get_style_context().add_class("wp-sub")
            add_b = Gtk.Button(label="+ Добавить"); add_b.get_style_context().add_class("wp-seg")
            add_b.connect("clicked", lambda *a, tp=k: (self.manager.add_widget(tp), self.destroy()))
            card.pack_start(t_lbl, False, False, 0); card.pack_start(d_lbl, False, False, 0); card.pack_start(add_b, False, False, 0)
            self.grid.add(card)
        self.grid.show_all()

class WidgetManager:
    def __init__(self, open_picker_now=False):
        self.items = load_widgets(); self.wins = {}; self.picker = None
        for it in self.items: self.wins[it["id"]] = DesktopWidgetWin(it, self)
        GLib.timeout_add(1000, self._tick)
        scr = Gdk.Screen.get_default()
        scr.connect("size-changed", lambda *a: GLib.idle_add(self._clamp_all))
        scr.connect("monitors-changed", lambda *a: GLib.idle_add(self._clamp_all))
        signal.signal(signal.SIGUSR1, lambda *a: GLib.idle_add(self.open_picker))
        if open_picker_now: GLib.idle_add(self.open_picker)

    def _clamp_all(self):
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        geo = mon.get_geometry()
        for it in self.items:
            win = self.wins.get(it["id"])
            if not win: continue
            _, _, ww, wh, _ = WIDGET_SPECS.get(it["type"], WIDGET_SPECS["clock_sq"])
            nx = max(geo.x + 8, min(int(it.get("x", 100)), geo.x + geo.width - ww - 16))
            ny = max(geo.y + 38, min(int(it.get("y", 64)), geo.y + geo.height - wh - 16))
            it["x"], it["y"] = nx, ny
            win.move(nx, ny)
        self.persist()
        return False

    def _tick(self):
        for w in self.wins.values(): w.da.queue_draw()
        return True

    def persist(self): save_widgets(self.items)

    def add_widget(self, wtype):
        nid = f"w{os.urandom(3).hex()}"; off = len(self.items) * 28
        it = {"id": nid, "type": wtype, "x": 920 + off, "y": 72 + off}
        self.items.append(it); self.wins[nid] = DesktopWidgetWin(it, self); self.persist()

    def change_type(self, wid, new_type):
        for it in self.items:
            if it["id"] == wid:
                it["type"] = new_type
                if wid in self.wins: self.wins[wid].destroy()
                self.wins[wid] = DesktopWidgetWin(it, self); self.persist(); break

    def remove_widget(self, wid):
        self.items = [x for x in self.items if x["id"] != wid]
        if wid in self.wins: self.wins.pop(wid).destroy()
        self.persist()

    def open_picker(self):
        if self.picker and self.picker.get_visible(): self.picker.present(); return
        self.picker = WidgetPickerWin(self)

if __name__ == "__main__":
    os.makedirs(os.path.dirname(PID_PATH), exist_ok=True)
    if "--pick" in sys.argv and os.path.exists(PID_PATH):
        try:
            os.kill(int(open(PID_PATH).read().strip()), signal.SIGUSR1); sys.exit(0)
        except Exception: pass
    open(PID_PATH, "w").write(str(os.getpid()))
    WidgetManager(open_picker_now=("--pick" in sys.argv))
    Gtk.main()
