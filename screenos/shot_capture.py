import sys
sys.path.insert(0, '/opt/spore')
from spore_i18n import tr
import os, json, time, subprocess
from pathlib import Path
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Wnck", "3.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, Wnck, Gio, GLib

CFG_PATH = Path.home() / ".config" / "spore" / "screenos.json"

def load_cfg():
    d = {"instant_area": False, "delay": 0, "save_dir": ""}
    try:
        if CFG_PATH.exists():
            d.update(json.loads(CFG_PATH.read_text(encoding="utf-8")))
    except Exception:
        pass
    return d

def save_cfg(cfg):
    CFG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CFG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False))

def get_accent():
    try:
        return json.loads((Path.home() / ".config/spore/theme.json").read_text()).get("accent", "#3584e4")
    except Exception:
        return "#3584e4"

def svg_img(body, size=18, color="#f1f5f9"):
    ns = "http://" + "www.w3.org/2000/svg"
    raw = f'<svg xmlns="{ns}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    st = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(raw.encode()))
    pb = GdkPixbuf.Pixbuf.new_from_stream_at_scale(st, size, size, True, None)
    return Gtk.Image.new_from_pixbuf(pb)

def default_pictures_dir():
    for n in ("Изображения", "Pictures"):
        if (Path.home() / n).is_dir():
            return str(Path.home() / n)
    return str(Path.home())

def grab_full_screen():
    r = Gdk.get_default_root_window()
    return Gdk.pixbuf_get_from_window(r, 0, 0, r.get_width(), r.get_height())

def grab_active_window():
    scr = Wnck.Screen.get_default(); scr.force_update()
    w = scr.get_active_window(); r = Gdk.get_default_root_window()
    pb = Gdk.pixbuf_get_from_window(r, 0, 0, r.get_width(), r.get_height())
    if w and w.get_window_type() != Wnck.WindowType.DESKTOP:
        x, y, ww, wh = w.get_geometry()
        x, y = max(0, x), max(0, y)
        ww, wh = min(ww, r.get_width() - x), min(wh, r.get_height() - y)
        if ww > 10 and wh > 10:
            return pb, (x, y, ww, wh)
    return pb, (0, 0, r.get_width(), r.get_height())

def copy_to_clipboard(pb):
    ok, buf = pb.save_to_bufferv("png", [], [])
    if ok:
        p = subprocess.Popen(["xclip", "-selection", "clipboard", "-t", "image/png"],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        p.stdin.write(buf); p.stdin.close()

def save_to_file(pb, cfg, parent=None):
    fname = f"SPORE_{time.strftime('%Y-%m-%d_%H-%M-%S')}.png"
    sdir = cfg.get("save_dir", "")
    if sdir and os.path.isdir(sdir):
        path = str(Path(sdir) / fname)
        pb.savev(path, "png", [], [])
        return path
    dlg = Gtk.FileChooserDialog(title=tr("Сохранить снимок экрана"), parent=parent, action=Gtk.FileChooserAction.SAVE)
    dlg.add_buttons(tr("Отмена"), Gtk.ResponseType.CANCEL, tr("Сохранить"), Gtk.ResponseType.OK)
    dlg.set_do_overwrite_confirmation(True)
    dlg.set_current_folder(default_pictures_dir())
    dlg.set_current_name(fname)
    res = dlg.run()
    path = dlg.get_filename() if res == Gtk.ResponseType.OK else None
    dlg.destroy()
    if path:
        if not path.lower().endswith(".png"): path += ".png"
        pb.savev(path, "png", [], [])
        cfg["save_dir"] = os.path.dirname(path)
        save_cfg(cfg)
    return path

def get_live_accent():
    try:
        import sys
        p = str(Path(__file__).resolve().parent.parent / "viget")
        if p not in sys.path: sys.path.insert(0, p)
        import bar_core
        t = bar_core.get_theme()
        if isinstance(t, dict) and t.get("accent"): return t["accent"]
    except Exception:
        pass
    return get_accent()

def notify_spore(title, body, icon_path="applets-screenshooter"):
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        bus.call_sync("org.freedesktop.Notifications", "/org/freedesktop/Notifications",
            "org.freedesktop.Notifications", "Notify",
            GLib.Variant("(susssasa{sv}i)", ("screenos", 0, icon_path, title, body, [], {}, 3200)),
            None, Gio.DBusCallFlags.NONE, 500, None)
    except Exception:
        pass

def is_light_theme():
    try:
        import sys
        p = str(Path(__file__).resolve().parent.parent / "settings")
        if p not in sys.path: sys.path.insert(0, p)
        import settings_core
        return settings_core.resolve_effective_ui_theme() == "light"
    except Exception:
        return False
