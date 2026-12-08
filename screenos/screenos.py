#!/usr/bin/env python3
import sys, os, signal, fcntl
sys.path.insert(0, '/opt/spore')
from spore_i18n import tr, get_lang, apply_system_locale
apply_system_locale()
from pathlib import Path
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib, GLibUnix
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shot_capture import load_cfg, save_cfg, get_live_accent as get_accent, grab_full_screen, grab_active_window, svg_img, is_light_theme
from shot_overlay import OverlayEditor

def apply_css(acc):
    light = is_light_theme()
    bg = "#f3f4f6" if light else "#181a1e"
    card = "#ffffff" if light else "#22252b"
    fg = "#111827" if light else "#f1f5f9"
    btn_bg = "#e5e7eb" if light else "#2a2e36"
    knob = "#ffffff" if light else "#181a1e"
    css = f"""
    window {{ background-color: {bg}; color: {fg}; font-family: "IBM Plex Sans", sans-serif; }}
    .shot-card {{ background-color: {card}; border-radius: 12px; padding: 14px; border: 1px solid rgba(128,128,128,0.16); }}
    .mode-btn {{ background-image: none; background-color: {btn_bg}; color: {fg}; border-radius: 10px; padding: 12px 8px; border: 1px solid rgba(128,128,128,0.16); font-weight: 500; }}
    .mode-btn:hover {{ border-color: {acc}; }}
    .shot-bar {{ background-color: {"rgba(248, 250, 252, 0.96)" if light else "rgba(20, 22, 26, 0.95)"}; border-radius: 12px; padding: 5px 8px; border: 1px solid {"rgba(0,0,0,0.14)" if light else "rgba(255,255,255,0.14)"}; }}
    .shot-sep {{ background-color: {"rgba(0,0,0,0.12)" if light else "rgba(255,255,255,0.12)"}; min-width: 1px; }}
    .shot-tool {{ background-image: none; background-color: transparent; border-radius: 8px; min-width: 28px; min-height: 28px; padding: 0; border: 1px solid transparent; box-shadow: none; }}
    .shot-tool:hover {{ background-color: {"rgba(0,0,0,0.07)" if light else "rgba(255,255,255,0.10)"}; }}
    .shot-btn {{ background-image: none; background-color: {btn_bg}; color: {fg}; border-radius: 8px; min-height: 28px; padding: 0 11px; border: 1px solid rgba(128,128,128,0.18); font-size: 12px; font-weight: 500; box-shadow: none; }}
    .shot-active {{ background-image: none; background-color: {acc}; color: #ffffff; border-radius: 8px; min-width: 28px; min-height: 28px; padding: 0; border: 1px solid {acc}; box-shadow: none; }}
    .shot-accent, .shot-accent label {{ background-image: none; background-color: {acc}; color: #ffffff; border-radius: 8px; min-height: 28px; padding: 0 12px; border: 1px solid {acc}; font-weight: 600; font-size: 12px; box-shadow: none; }}
    .shot-close {{ background-image: none; background-color: transparent; border-radius: 8px; min-width: 28px; min-height: 28px; padding: 0; border: none; opacity: 0.78; box-shadow: none; }}
    .shot-close:hover {{ background-color: rgba(255, 69, 58, 0.24); opacity: 1.0; }}
    .shot-col {{ background-image: none; background-color: transparent; border: 1px solid transparent; min-width: 28px; min-height: 28px; padding: 0; border-radius: 8px; box-shadow: none; }}
    .shot-col:hover {{ background-color: rgba(255,255,255,0.10); }}
    switch {{ background-image: none; background-color: rgba(255,255,255,0.14); border: none; border-radius: 999px; color: transparent; min-width: 40px; min-height: 22px; outline: none; box-shadow: none; }}
    switch:focus {{ outline: none; box-shadow: none; border: none; }}
    switch:checked {{ background-image: none; background-color: {acc}; }}
    switch slider {{ background-image: none; background-color: #ffffff; border-radius: 999px; min-width: 18px; min-height: 18px; margin: 2px; border: none; outline: none; box-shadow: none; }}
    """
    p = Gtk.CssProvider(); p.load_from_data(css.encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

MODE_SVG = {
    "area": '<path d="M4 8V6a2 2 0 0 1 2-2h2"/><path d="M4 16v2a2 2 0 0 0 2 2h2"/><path d="M16 4h2a2 2 0 0 1 2 2v2"/><path d="M16 20h2a2 2 0 0 0 2-2v-2"/>',
    "window": '<rect x="3" y="4" width="18" height="16" rx="2"/><line x1="3" y1="9" x2="21" y2="9"/>',
    "full": '<rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/>'
}

class LauncherWin(Gtk.Window):
    def __init__(self, cfg):
        super().__init__(title="screenos")
        try: self.set_icon_from_file("/opt/spore/icons/screenos.svg")
        except Exception: pass
        self.cfg = cfg; self.set_default_size(400, -1); self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(14); root.set_margin_bottom(14); root.set_margin_start(14); root.set_margin_end(14)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.get_style_context().add_class("shot-card")
        modes = Gtk.Box(spacing=10, homogeneous=True)
        for m, title in [("area", tr("Область")), ("window", tr("Окно")), ("full", tr("Весь экран"))]:
            b = Gtk.Button(); vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            vb.pack_start(svg_img(MODE_SVG[m], 22, get_accent()), False, False, 0)
            vb.pack_start(Gtk.Label(label=title), False, False, 0)
            b.add(vb); b.get_style_context().add_class("mode-btn")
            b.connect("clicked", lambda *_, mode=m: self.start_capture(mode))
            modes.pack_start(b, True, True, 0)
        card.pack_start(modes, False, False, 0)
        r1 = Gtk.Box(spacing=8); r1.pack_start(Gtk.Label(label=tr("Задержка (сек):"), xalign=0), True, True, 0)
        self.dcb = Gtk.ComboBoxText(); [self.dcb.append(d, f"{d}s" if get_lang() == "en" else f"{d} с") for d in ("0", "3", "5")]
        self.dcb.set_active_id(str(cfg.get("delay", 0))); self.dcb.connect("changed", self._on_delay)
        r1.pack_end(self.dcb, False, False, 0); card.pack_start(r1, False, False, 0)
        r2 = Gtk.Box(spacing=8); r2.pack_start(Gtk.Label(label=tr("Сразу выделять область"), xalign=0), True, True, 0)
        self.sw = Gtk.Switch(); self.sw.set_active(bool(cfg.get("instant_area", False)))
        self.sw.connect("state-set", self._on_sw); r2.pack_end(self.sw, False, False, 0)
        card.pack_start(r2, False, False, 0)
        r3 = Gtk.Box(spacing=6); r3.pack_start(Gtk.Label(label=tr("Папка сохранения:"), xalign=0), True, True, 0)
        cur_d = os.path.basename(cfg["save_dir"]) if cfg.get("save_dir") else tr("Спрашивать")
        self.dir_btn = Gtk.Button(label=cur_d); self.dir_btn.get_style_context().add_class("shot-btn")
        self.dir_btn.connect("clicked", self._pick_dir); r3.pack_end(self.dir_btn, False, False, 0)
        card.pack_start(r3, False, False, 0); root.pack_start(card, True, True, 0)
        self.add(root); self.connect("destroy", lambda *_: os._exit(0)); self.show_all()

    def _on_delay(self, cb):
        self.cfg["delay"] = int(cb.get_active_id() or 0); save_cfg(self.cfg)

    def _pick_dir(self, _):
        d = Gtk.FileChooserDialog(title=tr("Папка для скриншотов"), parent=self, action=Gtk.FileChooserAction.SELECT_FOLDER)
        d.add_buttons(tr("Спрашивать каждый раз"), Gtk.ResponseType.REJECT, tr("Выбрать"), Gtk.ResponseType.OK)
        if d.run() == Gtk.ResponseType.OK:
            self.cfg["save_dir"] = d.get_filename(); self.dir_btn.set_label(os.path.basename(self.cfg["save_dir"]))
        else:
            self.cfg["save_dir"] = ""; self.dir_btn.set_label(tr("Спрашивать"))
        d.destroy(); save_cfg(self.cfg)

    def _on_sw(self, sw, state):
        self.cfg["instant_area"] = bool(state); save_cfg(self.cfg); return False

    def start_capture(self, mode):
        d = int(self.dcb.get_active_id() or 0); self.hide()
        while Gtk.events_pending(): Gtk.main_iteration()
        GLib.timeout_add(max(180, d * 1000), self._grab, mode)

    def _grab(self, mode):
        if mode == "window":
            pb, rect = grab_active_window()
            OverlayEditor(pb, self.cfg, direct_edit=True, initial_sel=rect)
        else:
            OverlayEditor(grab_full_screen(), self.cfg, direct_edit=(mode == "full"))
        return False

if __name__ == "__main__":
    _lock_fd = open("/tmp/spore-screenos.instance.lock", "w")
    try:
        fcntl.flock(_lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os._exit(0)
    Gtk.Settings.get_default().set_property("gtk-button-images", True)
    cfg = load_cfg(); apply_css(get_accent())
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, lambda: (apply_css(get_accent()), True)[1])
    if arg == "--gui": LauncherWin(cfg)
    elif arg == "--area" or (not arg and cfg.get("instant_area")): OverlayEditor(grab_full_screen(), cfg, False)
    elif arg == "--window": pb, rect = grab_active_window(); OverlayEditor(pb, cfg, True, rect)
    elif arg == "--full": OverlayEditor(grab_full_screen(), cfg, True)
    else: LauncherWin(cfg)
    signal.signal(signal.SIGINT, lambda *_: os._exit(0))
    Gtk.main()
