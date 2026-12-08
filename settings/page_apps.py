import os, sys, shutil, subprocess
if '/opt/spore' not in sys.path: sys.path.insert(0, '/opt/spore')
from spore_i18n import tr
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, Pango
from kbd_core import get_installed_role_apps, load_default_apps, apply_default_apps, get_xbps_pkg_details, load_fixed_icon

ROLES = [
    ("screenshot", "camera-photo-symbolic", "Снимки экрана", "Программа для клавиш Print, Alt+Print и меню скриншотов"),
    ("browser", "web-browser-symbolic", "Веб-браузер", "Открывает ссылки и запускается с верхней панели"),
    ("files", "system-file-manager-symbolic", "Файловый менеджер", "Открывает папки и запускается по Super + E"),
    ("terminal", "utilities-terminal-symbolic", "Терминал", "Командная строка по Ctrl + Alt + T"),
]

DANGER_CSS = b"""
.danger-card { border: 1px solid rgba(229, 62, 62, 0.45); }
.danger-title { color: #e53e3e; font-weight: 600; }
.btn-danger { background-color: rgba(229, 62, 62, 0.14); color: #e53e3e; border: 1px solid rgba(229, 62, 62, 0.45); border-radius: 7px; padding: 4px 12px; font-weight: 600; }
.btn-danger:hover { background-color: #e53e3e; color: #ffffff; }
"""

def _init_danger_css():
    prov = Gtk.CssProvider()
    prov.load_from_data(DANGER_CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

def fill_app_details(box, app_item, on_removed=None):
    _init_danger_css()
    for ch in box.get_children(): box.remove(ch)
    if not app_item: return
    if app_item.get("pkg"):
        det = get_xbps_pkg_details(app_item["pkg"])
        app_item.update({k: v for k, v in det.items() if v})

    top = Gtk.Box(spacing=14)
    ico = load_fixed_icon(app_item.get("icon", "application-x-executable"), 48)
    top.pack_start(ico, False, False, 0)
    vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    t = Gtk.Label(label=app_item["name"], xalign=0); t.get_style_context().add_class("page-title")
    d = Gtk.Label(label=app_item.get("desc", ""), xalign=0); d.set_line_wrap(True); d.get_style_context().add_class("row-desc")
    vb.pack_start(t, False, False, 0); vb.pack_start(d, False, False, 0)
    top.pack_start(vb, True, True, 0); box.pack_start(top, False, False, 0)

    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0); card.get_style_context().add_class("grp-card")
    meta = [
        ("Источник", app_item.get("source", "—")),
        ("Версия", app_item.get("ver", "—")),
        ("Размер на диске", app_item.get("size", "—")),
        ("Когда скачано", app_item.get("installed", "—")),
        ("Последнее обновление", app_item.get("updated", "—")),
        ("Последний запуск", app_item.get("last_played", "—")),
        ("Расположение", app_item.get("path", "—")),
    ]
    for i, (k, v) in enumerate(meta):
        if i > 0:
            s = Gtk.Box(); s.get_style_context().add_class("grp-sep"); card.pack_start(s, False, False, 0)
        r = Gtk.Box(spacing=10); r.get_style_context().add_class("grp-row")
        kl = Gtk.Label(label=tr(k), xalign=0); kl.get_style_context().add_class("row-desc")
        vl = Gtk.Label(label=tr(v), xalign=1); vl.get_style_context().add_class("row-title"); vl.set_ellipsize(Pango.EllipsizeMode.MIDDLE); vl.set_max_width_chars(36)
        r.pack_start(kl, True, True, 0); r.pack_end(vl, False, False, 0); card.pack_start(r, False, False, 0)
    raw_path = app_item.get("path", "")
    target_dir = raw_path if os.path.isdir(raw_path) else os.path.dirname(raw_path)
    if target_dir and os.path.exists(target_dir):
        sep_d = Gtk.Box(); sep_d.get_style_context().add_class("grp-sep"); card.pack_start(sep_d, False, False, 0)
        r_dir = Gtk.Box(spacing=10); r_dir.get_style_context().add_class("grp-row")
        dl = Gtk.Label(label=tr("Папка с содержимым файла"), xalign=0); dl.get_style_context().add_class("row-desc")
        open_b = Gtk.Button(label=tr("Открыть папку с содержимым  ↗")); open_b.get_style_context().add_class("seg-btn")
        def do_open_dir(_, d=target_dir):
            fm = load_default_apps().get("files", "thunar")
            cmd = [fm, d] if shutil.which(fm) else ["xdg-open", d]
            subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)
        open_b.connect("clicked", do_open_dir)
        r_dir.pack_start(dl, True, True, 0); r_dir.pack_end(open_b, False, False, 0); card.pack_start(r_dir, False, False, 0)

    box.pack_start(card, False, False, 0)

    if app_item.get("removable") and (app_item.get("pkg") or app_item.get("steam_id")):
        d_card = Gtk.Box(spacing=12); d_card.get_style_context().add_class("grp-card"); d_card.get_style_context().add_class("danger-card")
        d_row = Gtk.Box(spacing=12); d_row.get_style_context().add_class("grp-row")
        d_vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        dt = Gtk.Label(label=tr("Удаление приложения"), xalign=0); dt.get_style_context().add_class("danger-title")
        dd = Gtk.Label(label=tr("Приложение и его файлы будут удалены с компьютера"), xalign=0); dd.get_style_context().add_class("row-desc")
        d_vb.pack_start(dt, False, False, 0); d_vb.pack_start(dd, False, False, 0)
        rm_b = Gtk.Button(label=tr("Удалить")); rm_b.get_style_context().add_class("btn-danger")
        def do_rm(_):
            c = Gtk.MessageDialog(transient_for=box.get_toplevel(), flags=0, message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.YES_NO, text=f"Удалить «{app_item['name']}»?")
            c.format_secondary_text("Это действие удалит приложение из системы.")
            if c.run() == Gtk.ResponseType.YES:
                c.destroy()
                if app_item.get("steam_id"):
                    subprocess.Popen(["steam", f"steam://uninstall/{app_item['steam_id']}"])
                elif app_item.get("pkg"):
                    subprocess.Popen(["pkexec", "xbps-remove", "-Ry", app_item["pkg"]])
                if on_removed: on_removed()
            else:
                c.destroy()
        rm_b.connect("clicked", do_rm)
        d_row.pack_start(d_vb, True, True, 0); d_row.pack_end(rm_b, False, False, 0)
        d_card.pack_start(d_row, True, True, 0); box.pack_start(d_card, False, False, 0)
    box.show_all()

def show_app_info_dialog(parent_win, app_item, on_removed=None):
    dlg = Gtk.Dialog(title=app_item["name"], transient_for=parent_win, flags=Gtk.DialogFlags.MODAL)
    dlg.set_default_size(450, -1); dlg.add_buttons("Закрыть", Gtk.ResponseType.CLOSE)
    box = dlg.get_content_area(); box.set_spacing(12); box.set_margin_top(16); box.set_margin_bottom(14); box.set_margin_start(18); box.set_margin_end(18)
    fill_app_details(box, app_item, lambda: (dlg.destroy(), on_removed() if on_removed else None))
    dlg.run(); dlg.destroy()

def build_apps_default_page():
    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    root.set_margin_top(20); root.set_margin_bottom(20); root.set_margin_start(24); root.set_margin_end(24)
    ttl = Gtk.Label(label=tr("Используемые приложения"), xalign=0); ttl.get_style_context().add_class("page-title")
    root.pack_start(ttl, False, False, 0)
    sub = Gtk.Label(label=tr("Выберите программы, которые система использует по умолчанию — горячие клавиши и действия подстроятся автоматически."), xalign=0)
    sub.set_line_wrap(True); sub.get_style_context().add_class("row-desc"); root.pack_start(sub, False, False, 0)
    cfg = load_default_apps()
    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0); card.get_style_context().add_class("grp-card")
    for idx, (role, icon_name, title, desc) in enumerate(ROLES):
        if idx > 0:
            s = Gtk.Box(); s.get_style_context().add_class("grp-sep"); card.pack_start(s, False, False, 0)
        r = Gtk.Box(spacing=12); r.get_style_context().add_class("grp-row")
        ico = Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.DND); ico.set_opacity(0.85); r.pack_start(ico, False, False, 2)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        t = Gtk.Label(label=tr(title), xalign=0); t.get_style_context().add_class("row-title")
        d = Gtk.Label(label=tr(desc), xalign=0); d.get_style_context().add_class("row-desc")
        vb.pack_start(t, False, False, 0); vb.pack_start(d, False, False, 0); r.pack_start(vb, True, True, 0)
        cb = Gtk.ComboBoxText()
        for aid, atitle, _, _ in get_installed_role_apps(role): cb.append(aid, atitle)
        cb.set_active_id(cfg.get(role))
        cb.connect("changed", lambda w, rl=role: (cfg.update({rl: w.get_active_id()}), apply_default_apps(cfg)) if w.get_active_id() else None)
        r.pack_end(cb, False, False, 0); card.pack_start(r, False, False, 0)
    root.pack_start(card, False, False, 0)
    return root
