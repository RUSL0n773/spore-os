#!/usr/bin/env python3
import re
import shlex
import subprocess
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib
import sys as _sys; _sys.path.insert(0, "/opt/spore") if "/opt/spore" not in _sys.path else None; from spore_i18n import tr, apply_system_locale; apply_system_locale()

MIN_W, MIN_H = 800, 600
EXTRA_PRESETS = ["1600x900", "1366x768", "1280x720", "1024x768", "800x600"]

def get_xrandr_info():
    out = subprocess.check_output(["xrandr", "--query"], text=True)
    output_name = None
    current_mode = None
    native_modes = {}
    for line in out.splitlines():
        m_conn = re.match(r"^(\S+)\s+connected", line)
        if m_conn and not output_name:
            output_name = m_conn.group(1)
            continue
        if output_name and line.startswith("   "):
            m_mode = re.match(r"^\s+(\S+)\s+(.*)$", line)
            if m_mode:
                raw_name, rest = m_mode.group(1), m_mode.group(2)
                m_wh = re.match(r"^(\d+x\d+)", raw_name)
                if m_wh:
                    res = m_wh.group(1)
                    w, h = map(int, res.split("x"))
                    if "*" in rest:
                        current_mode = res
                    if w >= MIN_W and h >= MIN_H and res not in native_modes:
                        native_modes[res] = raw_name
        elif output_name and not line.startswith(" "):
            break

    all_res = list(native_modes.keys())
    for p in EXTRA_PRESETS:
        if p not in all_res:
            all_res.append(p)
    all_res.sort(key=lambda r: tuple(map(int, r.split("x"))), reverse=True)
    return output_name, current_mode, all_res, native_modes

def ensure_and_set_mode(output_name, target_res, native_modes):
    if target_res in native_modes:
        subprocess.run(["xrandr", "--output", output_name, "--mode", native_modes[target_res]], check=False)
        return
    w, h = map(int, target_res.split("x"))
    cvt_out = subprocess.check_output(["cvt", str(w), str(h), "60"], text=True)
    for line in cvt_out.splitlines():
        if line.startswith("Modeline"):
            parts = shlex.split(line)[1:]
            mode_name = parts[0]
            subprocess.run(["xrandr", "--newmode"] + parts, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["xrandr", "--addmode", output_name, mode_name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["xrandr", "--output", output_name, "--mode", mode_name], check=False)
            return

class ConfirmDialog(Gtk.Window):
    def __init__(self, parent, output_name, old_mode, new_mode, native_modes, timeout_sec=12):
        super().__init__(title="Подтверждение разрешения")
        self.parent_win = parent
        self.output_name = output_name
        self.old_mode = old_mode
        self.native_modes = native_modes
        self.left = timeout_sec
        self.confirmed = False

        self.set_default_size(380, 160)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_keep_above(True)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(18); box.set_margin_bottom(18)
        box.set_margin_start(20); box.set_margin_end(20)

        title = Gtk.Label()
        title.set_markup(f"<b>Разрешение изменено на {new_mode}</b>")
        title.set_xalign(0.0)

        self.sub = Gtk.Label(label=f"Возврат к {old_mode} через {self.left} сек...")
        self.sub.set_xalign(0.0)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_revert = Gtk.Button(label=tr("Вернуть сейчас"))
        btn_keep = Gtk.Button(label=tr("Сохранить"))
        btn_keep.get_style_context().add_class("suggested-action")

        btn_revert.connect("clicked", lambda *_: self.revert())
        btn_keep.connect("clicked", lambda *_: self.keep())
        self.connect("key-press-event", lambda w, e: self.revert() if e.keyval == Gdk.KEY_Escape else None)
        self.connect("delete-event", lambda *_: (self.revert(), True)[1])

        btn_box.pack_end(btn_keep, False, False, 0)
        btn_box.pack_end(btn_revert, False, False, 0)

        box.pack_start(title, False, False, 0)
        box.pack_start(self.sub, False, False, 0)
        box.pack_end(btn_box, False, False, 0)
        self.add(box)

        self.timer_id = GLib.timeout_add(1000, self._tick)
        self.show_all()

    def _tick(self):
        if self.confirmed:
            return False
        self.left -= 1
        if self.left <= 0:
            self.revert()
            return False
        self.sub.set_text(f"Возврат к {self.old_mode} через {self.left} сек...")
        return True

    def keep(self):
        self.confirmed = True
        if self.timer_id:
            GLib.source_remove(self.timer_id)
        self.parent_win.refresh_state()
        self.destroy()

    def revert(self):
        if self.confirmed:
            return
        self.confirmed = True
        if self.timer_id:
            GLib.source_remove(self.timer_id)
        ensure_and_set_mode(self.output_name, self.old_mode, self.native_modes)
        self.parent_win.refresh_state()
        self.destroy()

class SporeDisplayWin(Gtk.Window):
    def __init__(self):
        super().__init__(title=tr("SPORE OS — Дисплей"))
        self.set_default_size(420, 230)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)

        css = Gtk.CssProvider()
        css.load_from_data(b"""
        window { background-color: #181a1e; color: #eef2f0; }
        button { background-image: none; background-color: #242830; color: #eef2f0; border: 1px solid #323742; border-radius: 8px; padding: 6px 14px; }
        button:hover { background-color: #2f343f; }
        button.suggested-action { background-color: #478061; color: #ffffff; border-color: #569974; }
        combobox button { background-color: #22252b; }
        """)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        root.set_margin_top(20); root.set_margin_bottom(20)
        root.set_margin_start(22); root.set_margin_end(22)

        self.hdr = Gtk.Label()
        self.hdr.set_xalign(0.0)

        hint = Gtk.Label(label=f"Поддерживаются разрешения от {MIN_W}×{MIN_H} (включая 1366×768).\nПосле применения включится таймер отката на 12 сек.")
        hint.set_xalign(0.0)
        hint.set_opacity(0.75)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.combo = Gtk.ComboBoxText()
        btn_apply = Gtk.Button(label=tr("Применить"))
        btn_apply.get_style_context().add_class("suggested-action")
        btn_apply.connect("clicked", self.on_apply)

        row.pack_start(self.combo, True, True, 0)
        row.pack_end(btn_apply, False, False, 0)

        root.pack_start(self.hdr, False, False, 0)
        root.pack_start(hint, False, False, 0)
        root.pack_start(row, False, False, 0)
        self.add(root)

        self.refresh_state()
        self.connect("destroy", Gtk.main_quit)

    def refresh_state(self):
        self.out_name, self.cur_mode, self.modes, self.native_modes = get_xrandr_info()
        self.hdr.set_markup(f"<b>Экран ({self.out_name}):</b> текущее {self.cur_mode}")
        self.combo.remove_all()
        active_idx = 0
        for idx, m in enumerate(self.modes):
            tag = " (текущее)" if m == self.cur_mode else (" (ноутбук 16:9)" if m == "1366x768" else "")
            self.combo.append_text(f"{m}{tag}")
            if m == self.cur_mode:
                active_idx = idx
        if self.modes:
            self.combo.set_active(active_idx)

    def on_apply(self, _):
        idx = self.combo.get_active()
        if idx < 0 or not self.out_name:
            return
        target = self.modes[idx]
        if target == self.cur_mode:
            return
        old = self.cur_mode
        ensure_and_set_mode(self.out_name, target, self.native_modes)
        ConfirmDialog(self, self.out_name, old, target, self.native_modes, timeout_sec=12)

if __name__ == "__main__":
    win = SporeDisplayWin()
    win.show_all()
    Gtk.main()
