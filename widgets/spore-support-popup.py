#!/usr/bin/env python3
import os, sys, json, time, subprocess, hashlib, gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf

CFG_DIR = os.path.expanduser("~/.config/spore")
HIDE_FLAG = os.path.join(CFG_DIR, "hide_donate.flag")
LANG_FILE = os.path.join(CFG_DIR, "lang.json")
CUSTOM_QR_PATH = "/opt/spore/widgets/donate-qr.png"

TEXTS = {
    "ru": {
        "badge": "SPORE OS ALPHA",
        "title": "Поддержать разработку",
        "desc": "SPORE OS развивается как независимый проект. Сканируйте QR-код, чтобы поддержать выход новых версий и запуск облака Fern.",
        "stub": "ЗАГЛУШКА QR-КОДА (v0.0.2 Alpha)",
        "dont_show": "Больше не показывать при включении",
        "close": "Не сейчас",
        "thanks": "Всё равно спасибо за установку :)",
        "sign": "— rusl0n • Fern"
    },
    "en": {
        "badge": "SPORE OS ALPHA",
        "title": "Support Development",
        "desc": "SPORE OS is an independent project. Scan the QR code to support upcoming releases and the Fern cloud ecosystem.",
        "stub": "QR CODE PLACEHOLDER (v0.0.2 Alpha)",
        "dont_show": "Don't show again on startup",
        "close": "Not now",
        "thanks": "Thanks for installing anyway :)",
        "sign": "— rusl0n • Fern"
    }
}

def get_lang():
    try:
        if os.path.exists(LANG_FILE):
            with open(LANG_FILE, "r", encoding="utf-8") as f:
                l = json.load(f).get("lang", "ru")
                return l if l in ("ru", "en") else "en"
    except Exception:
        pass
    return "ru"

def is_lock_running():
    try:
        out = subprocess.check_output(["pgrep", "-af", "spore-lock|spore-first-run"], text=True)
        return bool(out.strip())
    except Exception:
        return False

class SupportPopup(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.t = TEXTS[get_lang()]
        self.set_title("SPORE Support")
        self.set_decorated(False); self.set_resizable(False); self.set_keep_above(True)
        self.set_skip_taskbar_hint(True); self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_position(Gtk.WindowPosition.CENTER); self.set_default_size(360, -1)

        css = Gtk.CssProvider()
        css.load_from_data(b"""
        window { background: #14171d; color: #eef2f0; border: 1px solid #2b313e; border-radius: 14px; font-family: "IBM Plex Sans", sans-serif; }
        .badge { background: rgba(126, 195, 11, 0.16); color: #a3ff12; border-radius: 6px; padding: 3px 8px; font-size: 10px; font-weight: 800; }
        .qr-frame { background: #ffffff; border-radius: 12px; padding: 12px; }
        .stub-lbl { color: #7c8594; font-size: 11px; font-family: "IBM Plex Mono", monospace; }
        .sign-lbl { color: #a3ff12; font-family: "IBM Plex Mono", monospace; font-size: 14px; font-weight: 700; }
        button.close-btn { background: #222731; color: #eef2f0; border: 1px solid #323946; border-radius: 8px; padding: 7px 16px; font-weight: 600; }
        button.close-btn:hover { background: #2b313e; }
        checkbutton { color: #9aa3b2; font-size: 12px; }
        """)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=220)
        self.add(self.stack)

        # Страница 1: QR-код
        p1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        p1.set_margin_top(18); p1.set_margin_bottom(16); p1.set_margin_start(20); p1.set_margin_end(20)
        badge = Gtk.Label(label=self.t["badge"]); badge.set_halign(Gtk.Align.START); badge.get_style_context().add_class("badge")
        p1.pack_start(badge, False, False, 0)

        title_lbl = Gtk.Label(xalign=0); title_lbl.set_markup(f"<span size='large' weight='bold'>{self.t['title']}</span>")
        p1.pack_start(title_lbl, False, False, 0)
        desc_lbl = Gtk.Label(label=self.t["desc"], xalign=0); desc_lbl.set_line_wrap(True); desc_lbl.set_max_width_chars(40)
        p1.pack_start(desc_lbl, False, False, 0)

        qr_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); qr_box.set_halign(Gtk.Align.CENTER)
        qr_wrap = Gtk.Box(); qr_wrap.get_style_context().add_class("qr-frame"); qr_wrap.set_halign(Gtk.Align.CENTER)
        if os.path.exists(CUSTOM_QR_PATH):
            qr_wrap.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(CUSTOM_QR_PATH, 168, 168, True)))
        else:
            da = Gtk.DrawingArea(); da.set_size_request(168, 168); da.connect("draw", self._draw_stub_qr); qr_wrap.add(da)
        qr_box.pack_start(qr_wrap, False, False, 0)
        stub_lbl = Gtk.Label(label=self.t["stub"]); stub_lbl.get_style_context().add_class("stub-lbl")
        qr_box.pack_start(stub_lbl, False, False, 0)
        p1.pack_start(qr_box, False, False, 4)

        self.chk_hide = Gtk.CheckButton(label=self.t["dont_show"]); p1.pack_start(self.chk_hide, False, False, 0)
        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        btn_close = Gtk.Button(label=self.t["close"]); btn_close.get_style_context().add_class("close-btn")
        btn_close.connect("clicked", self._on_decline); btn_row.pack_end(btn_close, False, False, 0)
        p1.pack_start(btn_row, False, False, 0)
        self.stack.add_named(p1, "donate")

        # Страница 2: Благодарность при отказе
        p2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        p2.set_valign(Gtk.Align.CENTER); p2.set_halign(Gtk.Align.CENTER)
        p2.set_margin_top(32); p2.set_margin_bottom(32); p2.set_margin_start(24); p2.set_margin_end(24)
        thx = Gtk.Label(xalign=0.5); thx.set_justify(Gtk.Justification.CENTER); thx.set_line_wrap(True)
        thx.set_markup(f"<span size='x-large' weight='bold'>{self.t['thanks']}</span>")
        sign = Gtk.Label(label=self.t["sign"]); sign.get_style_context().add_class("sign-lbl")
        p2.pack_start(thx, False, False, 0); p2.pack_start(sign, False, False, 4)
        self.stack.add_named(p2, "thanks")

        self.connect("realize", self._place_center)
        self.connect("destroy", Gtk.main_quit)

    def _draw_stub_qr(self, _w, cr):
        size, cell = 21, 168.0 / 21
        digest = hashlib.sha256(b"SPORE-OS-DONATE-STUB-0.0.2").digest()
        def finder(ox, oy):
            for s, c in ((7, (0.06, 0.08, 0.1)), (5, (1, 1, 1)), (3, (0.06, 0.08, 0.1))):
                off = (7 - s) // 2; cr.set_source_rgb(*c); cr.rectangle((ox + off) * cell, (oy + off) * cell, s * cell, s * cell); cr.fill()
        for y in range(size):
            for x in range(size):
                if (x < 8 and y < 8) or (x >= size - 8 and y < 8) or (x < 8 and y >= size - 8): continue
                if (digest[(x * 7 + y * 13) % len(digest)] >> ((x + y) % 8)) & 1:
                    cr.set_source_rgb(0.08, 0.1, 0.12); cr.rectangle(x * cell, y * cell, cell - 0.4, cell - 0.4); cr.fill()
        finder(0, 0); finder(size - 7, 0); finder(0, size - 7)
        cr.set_source_rgb(1, 1, 1); cr.rectangle(8 * cell, 8 * cell, 5 * cell, 5 * cell); cr.fill()
        cr.set_source_rgb(0.494, 0.765, 0.043); cr.arc(10.5 * cell, 10.5 * cell, 1.7 * cell, 0, 6.283); cr.fill()

    def _place_center(self, _w):
        mon = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        if mon:
            geo = mon.get_workarea(); _, nat = self.get_preferred_size()
            self.move(geo.x + (geo.width - max(360, nat.width)) // 2, geo.y + (geo.height - max(380, nat.height)) // 2)

    def _on_decline(self, _btn):
        if self.chk_hide.get_active():
            os.makedirs(CFG_DIR, exist_ok=True); open(HIDE_FLAG, "w").write("1\n")
        self.stack.set_visible_child_name("thanks")
        GLib.timeout_add(2200, lambda: (self.destroy(), False)[1])

if __name__ == "__main__":
    if "--force" not in sys.argv and os.path.exists(HIDE_FLAG): sys.exit(0)
    time.sleep(3.5)
    while is_lock_running(): time.sleep(1.5)
    w = SupportPopup(); w.show_all(); Gtk.main()
