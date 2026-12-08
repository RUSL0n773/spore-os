import os, math, cairo, gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk
import sys
sys.path.insert(0, '/opt/spore')
from spore_i18n import tr
from shot_capture import get_live_accent as get_accent, copy_to_clipboard, save_to_file, svg_img, is_light_theme

ICONS = {
    "pen": '<path d="M17 3a2.8 2.8 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/>',
    "arrow": '<line x1="5" y1="19" x2="19" y2="5"/><polyline points="9 5 19 5 19 15"/>',
    "rect": '<rect x="4" y="4" width="16" height="16" rx="2.5"/>',
    "blur": '<rect x="4" y="4" width="16" height="16" rx="2.5"/><line x1="4" y1="10" x2="20" y2="10"/><line x1="4" y1="15" x2="20" y2="15"/><line x1="10" y1="4" x2="10" y2="20"/>',
    "undo": '<path d="M3 7v6h6"/><path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13"/>',
    "copy": '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
    "save": '<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/>',
    "close": '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>'
}

def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4))

def sep_line():
    s = Gtk.Box(); s.set_size_request(1, 18)
    s.get_style_context().add_class("shot-sep")
    return s

class OverlayEditor(Gtk.Window):
    def __init__(self, base_pb, cfg, direct_edit=False, initial_sel=None):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.base_pb, self.cfg, self.accent = base_pb, cfg, get_accent()
        self.W, self.H = base_pb.get_width(), base_pb.get_height()
        self.set_decorated(False); self.set_keep_above(True)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.move(0, 0); self.resize(self.W, self.H); self.fullscreen()
        self.sel = initial_sel if initial_sel else ((0, 0, self.W, self.H) if direct_edit else None)
        self.selecting, self.drag_start = False, (0, 0)
        self.tool = "pen" if direct_edit else "select"
        self.color, self.strokes, self.cur = self.accent, [], None
        self.layout = Gtk.Fixed(); self.da = Gtk.DrawingArea()
        self.da.set_size_request(self.W, self.H)
        self.da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        self.da.connect("draw", self.on_draw)
        self.da.connect("button-press-event", self.on_press)
        self.da.connect("motion-notify-event", self.on_motion)
        self.da.connect("button-release-event", self.on_release)
        self.layout.put(self.da, 0, 0)
        self.toolbar = self._build_toolbar()
        self.layout.put(self.toolbar, 20, 20)
        self.add(self.layout); self.connect("key-press-event", self.on_key)
        self.show_all(); self.present()
        self.toolbar.hide() if not direct_edit else self._pos_bar()

    def _build_toolbar(self):
        box = Gtk.Box(spacing=4); box.set_size_request(520, 40); box.get_style_context().add_class("shot-bar")
        self.tbtns, self.cbtns = {}, {}
        for tid, tip in [("pen", tr("Карандаш")), ("arrow", tr("Стрелка")), ("rect", tr("Рамка")), ("blur", tr("Скрыть"))]:
            b = Gtk.Button(); b.set_size_request(28, 28); b.set_tooltip_text(tip)
            b.get_style_context().add_class("shot-tool")
            b.connect("clicked", self._set_tool, tid)
            box.pack_start(b, False, False, 0); self.tbtns[tid] = b
        box.pack_start(sep_line(), False, False, 3)
        for c in [self.accent, "#ffffff", "#ff453a", "#ffd60a", "#30d158", "#0a84ff", "#111111"]:
            cb = Gtk.Button(); cb.set_size_request(28, 28); cb.get_style_context().add_class("shot-col")
            cb.connect("clicked", self._set_color, c)
            box.pack_start(cb, False, False, 0); self.cbtns[c] = cb
        self._refresh_styles()
        box.pack_start(sep_line(), False, False, 3)
        for ico, txt, cls, fn in [
            ("undo", "", "shot-tool", lambda *_: self.undo()),
            ("copy", tr("Копировать"), "shot-accent", lambda *_: self.finish("copy")),
            ("save", tr("Сохранить"), "shot-btn", lambda *_: self.finish("save")),
            ("close", "", "shot-close", lambda *_: self.quit_now())
        ]:
            b = Gtk.Button(label=txt) if txt else Gtk.Button()
            b.set_image(svg_img(ICONS[ico], 15, "#ffffff" if cls == "shot-accent" else ("#1b1b1f" if is_light_theme() else "#e2e8f0")))
            b.set_always_show_image(True); b.get_style_context().add_class(cls)
            b.connect("clicked", fn); box.pack_start(b, False, False, 0)
        return box

    def _refresh_styles(self):
        lt = is_light_theme()
        idle_ic = "#1b1b1f" if lt else "#e2e8f0"
        for k, b in self.tbtns.items():
            act = (k == self.tool)
            b.set_image(svg_img(ICONS[k], 16, "#ffffff" if act else idle_ic))
            ctx = b.get_style_context()
            ctx.add_class("shot-active") if act else ctx.remove_class("shot-active")
        for c, cb in self.cbtns.items():
            ring_act = "#111827" if lt else "#ffffff"
            ring_idle = "rgba(0,0,0,0.28)" if lt else "rgba(255,255,255,0.28)"
            ring = f' stroke="{ring_act}" stroke-width="2.2"' if c == self.color else f' stroke="{ring_idle}" stroke-width="1.2"'
            cb.set_image(svg_img(f'<circle cx="12" cy="12" r="7.5" fill="{c}"{ring}/>', 18, c))

    def _set_tool(self, _, tid):
        self.tool = tid; self._refresh_styles()

    def _set_color(self, _, c):
        self.color = c
        if self.tool == "select": self.tool = "pen"
        self._refresh_styles()

    def _pos_bar(self):
        x, y, w, h = self.sel; self.toolbar.show_all()
        _, nat = self.toolbar.get_preferred_size()
        tx = max(12, min(x + w - nat.width, self.W - nat.width - 12))
        ty = y + h + 10 if y + h + 10 + nat.height < self.H else max(12, y - nat.height - 10)
        self.layout.move(self.toolbar, tx, ty)

    def on_press(self, _, ev):
        if ev.button == 3: self.quit_now(); return
        if ev.button != 1: return
        if self.sel is None:
            self.selecting, self.drag_start, self.sel = True, (ev.x, ev.y), (int(ev.x), int(ev.y), 1, 1)
        else:
            if self.tool == "select": self._set_tool(None, "pen")
            self.cur = {"tool": self.tool, "color": self.color, "pts": [(ev.x, ev.y)]}
        self.da.queue_draw()

    def on_motion(self, _, ev):
        if self.selecting:
            x0, y0 = self.drag_start
            self.sel = (int(min(x0, ev.x)), int(min(y0, ev.y)), max(4, int(abs(ev.x - x0))), max(4, int(abs(ev.y - y0))))
            self.da.queue_draw()
        elif self.cur:
            self.cur["pts"].append((ev.x, ev.y)) if self.cur["tool"] == "pen" else self.cur["pts"].__setitem__(slice(None), [self.cur["pts"][0], (ev.x, ev.y)])
            self.da.queue_draw()

    def on_release(self, _, ev):
        if self.selecting:
            self.selecting = False; self._set_tool(None, "pen"); self._pos_bar()
        elif self.cur:
            if len(self.cur["pts"]) >= 2: self.strokes.append(self.cur)
            self.cur = None; self.da.queue_draw()

    def _draw_strokes(self, cr, ox=0, oy=0):
        for s in self.strokes + ([self.cur] if self.cur else []):
            pts = [(px - ox, py - oy) for px, py in s["pts"]]
            if len(pts) < 2: continue
            r, g, b = hex_rgb(s["color"])
            cr.set_source_rgba(r, g, b, 0.94); cr.set_line_width(3.2)
            cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_join(cairo.LINE_JOIN_ROUND)
            if s["tool"] == "pen":
                cr.move_to(*pts[0]); [cr.line_to(*p) for p in pts[1:]]; cr.stroke()
            elif s["tool"] == "rect":
                x0, y0 = pts[0]; x1, y1 = pts[-1]
                cr.rectangle(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)); cr.stroke()
            elif s["tool"] == "arrow":
                x0, y0 = pts[0]; x1, y1 = pts[-1]; cr.move_to(x0, y0); cr.line_to(x1, y1); cr.stroke()
                ang = math.atan2(y1 - y0, x1 - x0)
                for d in (-0.45, 0.45):
                    cr.move_to(x1, y1); cr.line_to(x1 - 15 * math.cos(ang + d), y1 - 15 * math.sin(ang + d)); cr.stroke()
            elif s["tool"] == "blur":
                x0, y0 = pts[0]; x1, y1 = pts[-1]; cr.set_source_rgba(0.09, 0.10, 0.12, 0.90)
                cr.rectangle(min(x0, x1), min(y0, y1), max(8, abs(x1 - x0)), max(8, abs(y1 - y0))); cr.fill()

    def on_draw(self, _, cr):
        Gdk.cairo_set_source_pixbuf(cr, self.base_pb, 0, 0); cr.paint()
        cr.set_source_rgba(0.05, 0.06, 0.08, 0.52); cr.paint()
        if self.sel:
            x, y, w, h = self.sel
            cr.save(); cr.rectangle(x, y, w, h); cr.clip()
            Gdk.cairo_set_source_pixbuf(cr, self.base_pb, 0, 0); cr.paint()
            self._draw_strokes(cr); cr.restore()
            r, g, b = hex_rgb(self.accent); cr.set_source_rgba(r, g, b, 0.95); cr.set_line_width(1.8)
            cr.rectangle(x + 0.5, y + 0.5, w - 1, h - 1); cr.stroke()

    def undo(self):
        if self.strokes: self.strokes.pop(); self.da.queue_draw()

    def finish(self, mode):
        x, y, w, h = self.sel or (0, 0, self.W, self.H)
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        cr = cairo.Context(surf); Gdk.cairo_set_source_pixbuf(cr, self.base_pb, -x, -y); cr.paint()
        self._draw_strokes(cr, x, y)
        pb = Gdk.pixbuf_get_from_surface(surf, 0, 0, w, h)
        if mode == "save": save_to_file(pb, self.cfg)
        copy_to_clipboard(pb); self.quit_now()

    def quit_now(self):
        self.destroy(); Gtk.main_quit(); os._exit(0)

    def on_key(self, _, ev):
        ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
        if ev.keyval == Gdk.KEY_Escape: self.quit_now()
        elif ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) or (ctrl and ev.keyval == Gdk.KEY_c): self.finish("copy")
        elif ctrl and ev.keyval == Gdk.KEY_s: self.finish("save")
        elif ctrl and ev.keyval == Gdk.KEY_z: self.undo()
