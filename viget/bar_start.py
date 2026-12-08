#!/usr/bin/env python3
import os, json, getpass, subprocess, ast, operator, math, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, Gio, GdkPixbuf, GLib
from bar_core import BASE, ICONS, PIN_FILE, get_accent, load_pixbuf, _gicon_to_str, resolve_default_browser
import sys as _sys
_SPORE_ROOT = os.path.dirname(BASE)
if _SPORE_ROOT not in _sys.path:
    _sys.path.insert(0, _SPORE_ROOT)
from spore_i18n import tr, get_lang, apply_system_locale
_sys.path.insert(0, os.path.join(_SPORE_ROOT, 'settings'))
from kbd_core import smart_match_app
apply_system_locale()

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.USub: operator.neg}

def safe_calc(expr):
    try:
        if not any(c in expr for c in "+-*/"):
            return None
        def _ev(n):
            if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return n.value
            if isinstance(n, ast.UnaryOp) and type(n.op) in OPS: return OPS[type(n.op)](_ev(n.operand))
            if isinstance(n, ast.BinOp) and type(n.op) in OPS: return OPS[type(n.op)](_ev(n.left), _ev(n.right))
            raise ValueError()
        res = _ev(ast.parse(expr.strip(), mode="eval").body)
        return str(int(res)) if isinstance(res, float) and res.is_integer() else str(round(res, 6))
    except Exception:
        return None

_RU_TO_LAT_PHON = str.maketrans({
    "а":"a","б":"b","в":"v","г":"g","д":"d","е":"e","ё":"e","ж":"zh","з":"z","и":"i","й":"y",
    "к":"k","л":"l","м":"m","н":"n","о":"o","п":"p","р":"r","с":"s","т":"t","у":"u","ф":"f",
    "х":"h","ц":"ts","ч":"ch","ш":"sh","щ":"sch","ъ":"","ы":"y","ь":"","э":"e","ю":"yu","я":"ya"
})
_LAT_TO_RU_PHON = {
    "sh":"ш","ch":"ч","zh":"ж","ya":"я","yu":"ю","yo":"ё","ts":"ц",
    "a":"а","b":"б","c":"к","d":"д","e":"е","f":"ф","g":"г","h":"х","i":"и","j":"дж",
    "k":"к","l":"л","m":"м","n":"н","o":"о","p":"п","q":"к","r":"р","s":"с","t":"т",
    "u":"у","v":"в","w":"в","x":"кс","y":"й","z":"з"
}
_RU_KBD = "йцукенгшщзхъфывапролджэячсмитьбю.ЙЦУКЕНГШЩЗХЪФЫВАПРОЛДЖЭЯЧСМИТЬБЮ,"
_EN_KBD = "qwertyuiop[]asdfghjkl;'zxcvbnm,./QWERTYUIOP{}ASDFGHJKL:\"ZXCVBNM<>?"
_TO_EN_KBD = str.maketrans(_RU_KBD, _EN_KBD)
_TO_RU_KBD = str.maketrans(_EN_KBD, _RU_KBD)

def alt_queries(q):
    ql = q.lower().strip()
    if not ql:
        return []
    alts = []
    has_ru = any("а" <= ch <= "я" or ch == "ё" for ch in ql)
    has_en = any("a" <= ch <= "z" for ch in ql)
    if has_ru:
        alts.append(ql.translate(_RU_TO_LAT_PHON))
        alts.append(ql.translate(_TO_EN_KBD))
    if has_en:
        s = ql
        for k, v in _LAT_TO_RU_PHON.items():
            s = s.replace(k, v)
        alts.append(s)
        alts.append(ql.translate(_TO_RU_KBD))
    out = []
    for a in alts:
        if a and a != ql and a not in out:
            out.append(a)
    return out


def get_recent_files(limit=4):
    xbel = os.path.expanduser("~/.local/share/recently-used.xbel")
    if not os.path.isfile(xbel): return []
    try:
        import xml.etree.ElementTree as ET
        from urllib.parse import unquote
        tree = ET.parse(xbel)
        items = []
        for bm in tree.getroot().findall(".//bookmark"):
            href = bm.get("href", "")
            if not href.startswith("file://"): continue
            path = unquote(href[7:])
            if not os.path.exists(path): continue
            mod = bm.get("modified") or bm.get("visited") or ""
            mime = ""
            for el in bm.iter():
                if el.tag.endswith("mime-type"):
                    mime = el.get("type", ""); break
            items.append((mod, path, mime))
        items.sort(key=lambda x: x[0], reverse=True)
        out, seen = [], set()
        for _, p, mime in items:
            if p in seen: continue
            seen.add(p)
            ico = "folder" if os.path.isdir(p) else "text-x-generic"
            if mime:
                try: ico = _gicon_to_str(Gio.content_type_get_icon(mime)) or ico
                except Exception: pass
            out.append({"name": os.path.basename(p), "path": p, "ico": ico})
            if len(out) >= limit: break
        return out
    except Exception:
        return []

def get_all_apps():
    apps = []
    for a in Gio.AppInfo.get_all():
        if not a.should_show():
            continue
        name = a.get_display_name() or a.get_name()
        if not name:
            continue
        raw_name = a.get_name() or ""
        apps.append({
            "id": a.get_id() or name.lower(),
            "name": name,
            "raw": raw_name,
            "ico": _gicon_to_str(a.get_icon()),
            "app": a,
        })
    def _app_sort_key(x):
        ch = x["name"].lstrip()[:1].lower()
        grp = 0 if ("a" <= ch <= "z") else (1 if ("а" <= ch <= "я" or ch == "ё") else 2)
        return (grp, x["name"].lower())
    apps.sort(key=_app_sort_key)
    return apps

def get_quick_actions():
    sp = os.path.join(_SPORE_ROOT, "settings", "spore-settings.py")
    return [
        {"id": "act-wall", "name": tr("Обои и тема"), "kw": "wallpaper theme обои тема", "kind": "pics", "cmd": f"python3 '{sp}' wall &"},
        {"id": "act-bar", "name": tr("Настройки панели"), "kw": "panel bar панель островок", "kind": "bar", "cmd": f"python3 '{sp}' bar &"},
        {"id": "act-disp", "name": tr("Дисплей и разрешение"), "kw": "display resolution монитор экран разрешение", "kind": "sys", "cmd": f"python3 '{os.path.join(_SPORE_ROOT, 'settings', 'spore-display.py')}' &"},
        {"id": "act-lock", "name": tr("Заблокировать"), "kw": "lock screen блокировка пароль", "kind": "lock", "cmd": "xflock4 || loginctl lock-session"},
    ]

def get_icon_img(ico_str, size=24):
    pb = load_pixbuf(ico_str, size) or load_pixbuf(f"{ICONS}/dock-apps.svg", size)
    if pb and (pb.get_width() != size or pb.get_height() != size):
        pb = pb.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)
    return Gtk.Image.new_from_pixbuf(pb) if pb else Gtk.Image()

def make_avatar_widget(size=20):
    da = Gtk.DrawingArea()
    da.set_size_request(size, size)
    home = os.path.expanduser("~")
    av_path = next((p for p in [os.path.join(home, ".config/spore/avatar.png"), os.path.join(home, ".face")] if os.path.isfile(p)), None)
    pb = None
    if av_path:
        try:
            raw = GdkPixbuf.Pixbuf.new_from_file_at_scale(av_path, size, size, False)
            pb = raw
        except Exception:
            pb = None
    initial = (getpass.getuser()[:1] or "S").upper()
    def on_draw(w, cr):
        r = size / 2.0
        cr.arc(r, r, r - 0.5, 0, 2 * math.pi)
        cr.clip()
        if pb:
            Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
            cr.paint()
        else:
            acc = get_accent()[1]
            cr.set_source_rgba(acc[0], acc[1], acc[2], 0.28)
            cr.paint()
            cr.set_source_rgba(1, 1, 1, 0.92)
            cr.select_font_face("IBM Plex Sans", 0, 1)
            cr.set_font_size(size * 0.54)
            ext = cr.text_extents(initial)
            cr.move_to(r - ext.width / 2 - ext.x_bearing, r - ext.height / 2 - ext.y_bearing)
            cr.show_text(initial)
        cr.reset_clip()
        cr.arc(r, r, r - 0.6, 0, 2 * math.pi)
        cr.set_source_rgba(1, 1, 1, 0.25)
        cr.set_line_width(1.1)
        cr.stroke()
        return False
    da.connect("draw", on_draw)
    return da

def make_ui_icon(kind, size=16, col=None, hov_col=None):
    from bar_core import get_theme
    is_lt = (get_theme().get("mode") == "light")
    if col is None:
        col = (0.16, 0.17, 0.20) if is_lt else (0.80, 0.84, 0.82)
    if hov_col is None:
        hov_col = (0.04, 0.05, 0.07) if is_lt else (1.0, 1.0, 1.0)
    svg_p = os.path.join(_SPORE_ROOT, "icons", "start", f"{kind}.svg")
    if os.path.isfile(svg_p):
        pb = load_pixbuf(svg_p, size)
        if pb:
            if pb.get_width() != size or pb.get_height() != size:
                pb = pb.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)
            return Gtk.Image.new_from_pixbuf(pb)
    da = Gtk.DrawingArea()
    da.set_size_request(size, size)
    da.hov = False
    def on_draw(w, cr):
        r, g, b = hov_col if w.hov else col
        cr.set_source_rgb(r, g, b)
        cr.set_line_width(1.9); cr.set_line_cap(1); cr.set_line_join(1)
        s = size / 24.0; cr.scale(s, s)
        if kind == "sleep":
            cr.arc(12.2, 12.0, 8.0, 0.06 * math.pi, 1.46 * math.pi)
            cr.arc_negative(17.0, 7.0, 5.8, 0.96 * math.pi, 0.56 * math.pi); cr.close_path(); cr.stroke()
        elif kind == "lock":
            cr.rectangle(5.8, 11.2, 12.4, 9.2); cr.stroke()
            cr.move_to(8.4, 11.2); cr.line_to(8.4, 7.8)
            cr.arc(12.0, 7.8, 3.6, math.pi, 2 * math.pi); cr.line_to(15.6, 11.2); cr.stroke()
            cr.arc(12.0, 15.2, 1.2, 0, 2 * math.pi); cr.fill()
            cr.move_to(12.0, 15.8); cr.line_to(12.0, 17.8); cr.stroke()
        elif kind == "reboot":
            r_arc = 7.5
            cr.arc(12.0, 12.0, r_arc, -0.82 * math.pi, -0.06 * math.pi); cr.stroke()
            ex1, ey1 = 12.0 + r_arc * math.cos(-0.06 * math.pi), 12.0 + r_arc * math.sin(-0.06 * math.pi)
            cr.move_to(ex1 - 2.7, ey1 - 2.3); cr.line_to(ex1, ey1); cr.line_to(ex1 + 2.3, ey1 - 2.7); cr.stroke()
            cr.arc(12.0, 12.0, r_arc, 0.18 * math.pi, 0.94 * math.pi); cr.stroke()
            ex2, ey2 = 12.0 + r_arc * math.cos(0.94 * math.pi), 12.0 + r_arc * math.sin(0.94 * math.pi)
            cr.move_to(ex2 + 2.7, ey2 + 2.3); cr.line_to(ex2, ey2); cr.line_to(ex2 - 2.3, ey2 + 2.7); cr.stroke()
        elif kind == "off":
            cr.move_to(12.0, 3.6); cr.line_to(12.0, 11.2); cr.stroke()
            cr.arc(12.0, 12.5, 7.3, -0.25 * math.pi, 1.25 * math.pi); cr.stroke()
        elif kind == "logout":
            cr.move_to(13.5, 4.5); cr.line_to(6.0, 4.5); cr.line_to(6.0, 19.5); cr.line_to(13.5, 19.5); cr.stroke()
            cr.move_to(10.5, 12.0); cr.line_to(19.5, 12.0); cr.stroke()
            cr.move_to(16.2, 8.6); cr.line_to(19.5, 12.0); cr.line_to(16.2, 15.4); cr.stroke()
        return False
    da.connect("draw", on_draw)
    return da

class StartMenuContent(Gtk.Box):
    def __init__(self, close_cb):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.close_cb = close_cb
        self.show_all_mode = False
        self.first_action = None
        self.all_apps = get_all_apps()
        self.quick_actions = get_quick_actions()
        self.set_size_request(470, -1)
        self.set_margin_top(12); self.set_margin_bottom(12); self.set_margin_start(14); self.set_margin_end(14)

        s_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        s_box.get_style_context().add_class("st-search-box")
        s_box.pack_start(make_ui_icon("search", 15), False, False, 0)
        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text(tr("Приложения, файлы, команды…"))
        self.entry.get_style_context().add_class("st-entry")
        self.entry.connect("changed", lambda *a: self.render_left())
        self.entry.connect("activate", lambda *a: self.first_action() if self.first_action else None)
        s_box.pack_start(self.entry, True, True, 0)
        self.pack_start(s_box, False, False, 0)

        mid = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        self.left_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.left_col.set_size_request(255, 240)
        mid.pack_start(self.left_col, True, True, 0)

        vsep = Gtk.Box(); vsep.get_style_context().add_class("st-vsep")
        mid.pack_start(vsep, False, False, 0)

        right_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        right_col.set_size_request(175, -1)
        rlbl = Gtk.Label(label=tr("МЕСТА И СИСТЕМА")); rlbl.get_style_context().add_class("st-sec"); rlbl.set_xalign(0.0)
        right_col.pack_start(rlbl, False, False, 4)

        home = os.path.expanduser("~")
        def pick_dir(*names):
            for n in names:
                d = os.path.join(home, n)
                if os.path.isdir(d): return d
            return home
        for ik, t, cmd in [
            ("home", tr("Домашняя папка"), f"thunar '{home}' &"),
            ("docs", tr("Документы"), f"thunar '{pick_dir('Документы', 'Documents')}' &"),
            ("dl", tr("Загрузки"), f"thunar '{pick_dir('Загрузки', 'Downloads')}' &"),
            ("pics", tr("Изображения"), f"thunar '{pick_dir('Изображения', 'Pictures')}' &"),
        ]:
            right_col.pack_start(self._mk_side_btn(ik, t, cmd, False), False, False, 0)

        hsep = Gtk.Box(); hsep.get_style_context().add_class("pop-sep")
        right_col.pack_start(hsep, False, False, 4)

        sp_py = os.path.join(_SPORE_ROOT, "settings", "spore-settings.py")
        for ik, t, cmd in [
            ("sys", tr("Параметры системы"), f"python3 '{sp_py}' &"),
            ("bar", tr("Настройки панели"), f"python3 '{sp_py}' bar &"),
        ]:
            right_col.pack_start(self._mk_side_btn(ik, t, cmd, False), False, False, 0)
        mid.pack_start(right_col, False, False, 0)
        self.pack_start(mid, False, False, 0)

        fsep = Gtk.Box(); fsep.get_style_context().add_class("pop-sep")
        self.pack_start(fsep, False, False, 0)

        foot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        usr_btn = Gtk.Button()
        usr_btn.get_style_context().add_class("st-user-btn")
        ub = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        av = make_avatar_widget(20); av.set_valign(Gtk.Align.CENTER)
        ub.pack_start(av, False, False, 0)
        ul = Gtk.Label(label=f"{getpass.getuser()}  ▴"); ul.get_style_context().add_class("st-user-lbl")
        ub.pack_start(ul, False, False, 0); usr_btn.add(ub)
        usr_btn.connect("clicked", self._show_user_menu)
        foot.pack_start(usr_btn, False, False, 0)

        pwr_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        for kind, tip, cmd, cls, ic_col, ic_hov in [
            ("lock", tr("Заблокировать"), "xflock4 || loginctl lock-session", "st-pwr", None, None),
            ("sleep", tr("Сон"), "loginctl suspend", "st-pwr-sleep", (0.23, 0.51, 0.96), (0.38, 0.65, 0.98)),
            ("reboot", tr("Перезагрузка"), "loginctl reboot", "st-pwr-reboot", (0.96, 0.62, 0.04), (0.98, 0.75, 0.14)),
        ]:
            b = Gtk.Button(); b.get_style_context().add_class(cls)
            b.set_tooltip_text(tip); b.set_size_request(34, 34)
            da = make_ui_icon(kind, 15, ic_col, ic_hov)
            da.set_halign(Gtk.Align.CENTER); da.set_valign(Gtk.Align.CENTER)
            b.add(da)
            if isinstance(da, Gtk.DrawingArea):
                b.connect("enter-notify-event", lambda w, e, d=da: (setattr(d, "hov", True), d.queue_draw()))
                b.connect("leave-notify-event", lambda w, e, d=da: (setattr(d, "hov", False), d.queue_draw()))
            b.connect("clicked", lambda w, c=cmd: (self.close_cb(), subprocess.Popen(c, shell=True)))
            pwr_box.pack_start(b, False, False, 0)

        self.off_step = 0
        self.off_btn = Gtk.Button(); self.off_btn.get_style_context().add_class("st-pwr-danger")
        self.off_btn.set_tooltip_text(tr("Выключение")); self.off_btn.set_size_request(34, 34)
        ob = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        ob.set_halign(Gtk.Align.CENTER); ob.set_valign(Gtk.Align.CENTER)
        o_da = make_ui_icon("off", 15, (0.86, 0.15, 0.15), (0.98, 0.25, 0.25))
        o_da.set_halign(Gtk.Align.CENTER); o_da.set_valign(Gtk.Align.CENTER)
        ob.pack_start(o_da, False, False, 0)
        self.off_lbl = Gtk.Label(label=""); self.off_lbl.set_no_show_all(True); self.off_lbl.hide(); ob.pack_start(self.off_lbl, False, False, 0)
        self.off_btn.add(ob)
        if isinstance(o_da, Gtk.DrawingArea):
            self.off_btn.connect("enter-notify-event", lambda w, e, d=o_da: (setattr(d, "hov", True), d.queue_draw()))
            self.off_btn.connect("leave-notify-event", lambda w, e, d=o_da: (setattr(d, "hov", False), d.queue_draw()))
        self.off_btn.connect("clicked", self._on_poweroff)
        pwr_box.pack_start(self.off_btn, False, False, 0)
        foot.pack_end(pwr_box, False, False, 0)
        self.pack_start(foot, False, False, 0)

        self.render_left()
        GLib.idle_add(self.entry.grab_focus)

    def _mk_side_btn(self, kind, title, cmd, accent=False):
        b = Gtk.Button()
        b.get_style_context().add_class("st-side-acc" if accent else "st-side-btn")
        hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=9)
        da = make_ui_icon(kind, 16)
        hb.pack_start(da, False, False, 0)
        lb = Gtk.Label(label=title); lb.set_xalign(0.0)
        hb.pack_start(lb, True, True, 0)
        b.add(hb)
        b.connect("clicked", lambda *a: (self.close_cb(), subprocess.Popen(cmd, shell=True)))
        return b

    def _show_user_menu(self, btn):
        top = self.get_toplevel()
        setattr(top, "_hold_open", True)
        pop = Gtk.Popover()
        pop.set_relative_to(btn); pop.set_position(Gtk.PositionType.TOP)
        pop.get_style_context().add_class("spore-card")
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        vb.set_margin_top(6); vb.set_margin_bottom(6); vb.set_margin_start(6); vb.set_margin_end(6)
        for kind, t, cmd in [
            ("lock", tr("Заблокировать"), "xflock4 || loginctl lock-session"),
            ("logout", tr("Выйти из сеанса"), "xfce4-session-logout --logout"),
        ]:
            b = Gtk.Button(); b.get_style_context().add_class("st-side-btn")
            hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            hb.pack_start(make_ui_icon(kind, 14), False, False, 0)
            lb = Gtk.Label(label=t); lb.set_xalign(0.0)
            hb.pack_start(lb, True, True, 0); b.add(hb)
            b.connect("clicked", lambda w, c=cmd: (pop.popdown(), self.close_cb(), subprocess.Popen(c, shell=True)))
            vb.pack_start(b, False, False, 0)
        pop.add(vb)
        def on_closed(p):
            setattr(top, "_hold_open", False)
            GLib.idle_add(lambda: top.present_with_time(Gdk.CURRENT_TIME) if top.get_visible() else None)
        pop.connect("closed", on_closed)
        pop.show_all(); pop.popup()

    def _on_poweroff(self, btn):
        if self.off_step == 0:
            self.off_step = 1; self.off_lbl.set_text("  " + tr("Точно?")); btn.get_style_context().add_class("st-pwr-confirm")
            GLib.timeout_add(3000, self._reset_off)
        else:
            self.close_cb(); subprocess.Popen("loginctl poweroff", shell=True)

    def _reset_off(self):
        if self.off_step == 1:
            self.off_step = 0
            try:
                self.off_lbl.set_text(""); self.off_btn.get_style_context().remove_class("st-pwr-confirm")
            except Exception: pass
        return False

    def _load_pins(self):
        pins = json.load(open(PIN_FILE)) if os.path.exists(PIN_FILE) else []
        br = resolve_default_browser()
        if br:
            for p in pins:
                if p.get("id") in ("firefox", "browser"): p.update(br)
        return pins

    def _save_pins(self, pins):
        json.dump(pins, open(PIN_FILE, "w"), indent=2, ensure_ascii=False)

    def _popup_hold_menu(self, menu, ev):
        top = self.get_toplevel()
        setattr(top, "_hold_open", True)
        def _on_done(*a):
            setattr(top, "_hold_open", False)
            GLib.idle_add(lambda: top.present_with_time(Gdk.CURRENT_TIME) if top.get_visible() else None)
        menu.connect("deactivate", _on_done)
        menu.show_all(); menu.popup_at_pointer(ev)

    def _toggle_pin_app(self, app_dict):
        pins = self._load_pins()
        aid = app_dict["id"]
        idx = next((i for i, p in enumerate(pins) if p.get("id") == aid or p.get("name") == app_dict["name"]), -1)
        if idx >= 0: pins.pop(idx)
        else:
            cmd = f"gtk-launch '{aid}'" if aid.endswith(".desktop") else (app_dict["app"].get_executable() or aid)
            pins.append({"id": aid, "name": app_dict["name"], "icon": app_dict["ico"], "cmd": cmd})
        self._save_pins(pins); self.render_left()

    def _app_ctx(self, app_dict, ev):
        pins = self._load_pins()
        is_pinned = any(p.get("id") == app_dict["id"] or p.get("name") == app_dict["name"] for p in pins)
        m = Gtk.Menu()
        mi = Gtk.MenuItem(label=tr("Открепить из меню Пуск") if is_pinned else tr("Закрепить в меню Пуск"))
        mi.connect("activate", lambda *a: self._toggle_pin_app(app_dict))
        m.append(mi); self._popup_hold_menu(m, ev)

    def _ingest_dropped_uri(self, uri, drop_idx=None):
        from urllib.parse import unquote
        u = uri.strip()
        if not u.startswith("file://"):
            return
        path = unquote(u[7:])
        if not os.path.exists(path):
            return
        pins = self._load_pins()
        if path.endswith(".desktop"):
            try:
                kf = GLib.KeyFile()
                kf.load_from_file(path, GLib.KeyFileFlags.NONE)
                name = kf.get_locale_string("Desktop Entry", "Name", None) or os.path.basename(path)
                ico = kf.get_string("Desktop Entry", "Icon") or "application-x-executable"
                item = {"id": os.path.basename(path), "name": name, "icon": ico, "cmd": f"gio launch '{path}'"}
            except Exception:
                item = {"id": f"file:{path}", "name": os.path.basename(path), "icon": "application-x-executable", "cmd": f"xdg-open '{path}'"}
        else:
            ico = "folder" if os.path.isdir(path) else "text-x-generic"
            try:
                finfo = Gio.File.new_for_path(path).query_info("standard::icon", Gio.FileQueryInfoFlags.NONE, None)
                ico = _gicon_to_str(finfo.get_icon()) or ico
            except Exception:
                pass
            item = {"id": f"file:{path}", "name": os.path.basename(path), "icon": ico, "cmd": f"xdg-open '{path}'"}
        pins = [p for p in pins if p.get("id") != item["id"]]
        ins = len(pins) if drop_idx is None else max(0, min(len(pins), drop_idx))
        pins.insert(ins, item)
        self._save_pins(pins)

    def _attach_drag_source(self, widget, payload_dict, ico_str, title_str=""):
        targets = [Gtk.TargetEntry.new("SPORE_PIN_PAYLOAD", Gtk.TargetFlags.SAME_APP, 0)]
        widget.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, targets, Gdk.DragAction.MOVE | Gdk.DragAction.COPY)
        def _on_begin(w, ctx):
            top = self.get_toplevel()
            setattr(top, "_hold_open", True)
            dw = Gtk.Window(type=Gtk.WindowType.POPUP)
            dw.set_decorated(False); dw.set_resizable(False)
            sc = dw.get_screen(); vis = sc.get_rgba_visual()
            if vis: dw.set_visual(vis)
            dw.set_app_paintable(True)
            acc = get_accent()[1]
            css = Gtk.CssProvider()
            css.load_from_data(f"window {{ background-color: rgba(20,25,23,0.92); border: 1.5px solid rgba({int(acc[0]*255)},{int(acc[1]*255)},{int(acc[2]*255)},0.9); border-radius: 10px; }} label {{ color: #eef2f0; font-size: 11px; font-weight: 600; }}".encode())
            dw.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            vb.set_margin_top(8); vb.set_margin_bottom(8); vb.set_margin_start(10); vb.set_margin_end(10)
            vb.pack_start(get_icon_img(ico_str, 24), False, False, 0)
            lbl = Gtk.Label(label=(title_str or "Элемент")[:12]); lbl.set_ellipsize(3)
            vb.pack_start(lbl, False, False, 0)
            dw.add(vb); dw.show_all()
            w._drag_win = dw
            Gtk.drag_set_icon_widget(ctx, dw, 36, 30)
        def _on_end(w, ctx):
            if getattr(w, "_drag_win", None): w._drag_win.destroy(); w._drag_win = None
            top = self.get_toplevel()
            GLib.timeout_add(150, lambda: (setattr(top, "_hold_open", False), False)[1])
        widget.connect("drag-begin", _on_begin)
        widget.connect("drag-end", _on_end)
        widget.connect("drag-data-get", lambda w, ctx, sel, info, t: sel.set_text(json.dumps(payload_dict), -1))

    def _pin_recent_file(self, rf):
        pins = self._load_pins()
        fid = f"file:{rf['path']}"
        if not any(p.get("id") == fid for p in pins):
            pins.append({"id": fid, "name": rf["name"], "icon": rf["ico"], "cmd": f"xdg-open '{rf['path']}'"})
            self._save_pins(pins)
            self.render_left()

    def _recent_ctx(self, rf, ev):
        m = Gtk.Menu()
        mi = Gtk.MenuItem(label=tr("Закрепить в меню Пуск"))
        mi.connect("activate", lambda *a: self._pin_recent_file(rf))
        m.append(mi)
        self._popup_hold_menu(m, ev)

    def _pin_ctx(self, idx, ev):
        pins = self._load_pins(); m = Gtk.Menu()
        if idx > 0:
            m1 = Gtk.MenuItem(label=tr("Переместить влево"))
            m1.connect("activate", lambda *a: (pins.__setitem__(slice(idx-1, idx+1), [pins[idx], pins[idx-1]]), self._save_pins(pins), self.render_left()))
            m.append(m1)
        if idx < len(pins) - 1:
            m2 = Gtk.MenuItem(label=tr("Переместить вправо"))
            m2.connect("activate", lambda *a: (pins.__setitem__(slice(idx, idx+2), [pins[idx+1], pins[idx]]), self._save_pins(pins), self.render_left()))
            m.append(m2)
        m3 = Gtk.MenuItem(label=tr("Открепить"))
        m3.connect("activate", lambda *a: (pins.pop(idx), self._save_pins(pins), self.render_left()))
        m.append(m3); self._popup_hold_menu(m, ev)

    def _mk_app_row(self, a, first=False):
        b = Gtk.Button(); b.get_style_context().add_class("st-res-first" if first else "st-list-btn")
        hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        hb.pack_start(get_icon_img(a["ico"], 18), False, False, 0)
        lb = Gtk.Label(label=a["name"]); lb.set_xalign(0.0); lb.set_ellipsize(3)
        hb.pack_start(lb, True, True, 0); b.add(hb)
        act = lambda app=a["app"]: (self.close_cb(), app.launch([], None))
        b.connect("clicked", lambda *ar, fn=act: fn())
        b.connect("button-press-event", lambda w, e, ap=a: (self._app_ctx(ap, e), True)[1] if e.button == 3 else False)
        aid = a["id"]
        cmd = f"gtk-launch '{aid}'" if aid.endswith(".desktop") else (a["app"].get_executable() or aid)
        self._attach_drag_source(b, {"type": "new", "item": {"id": aid, "name": a["name"], "icon": a["ico"], "cmd": cmd}}, a["ico"], a["name"])
        if first and not self.first_action: self.first_action = act
        return b

    def _mk_alpha_hdr(self, letter):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.set_margin_top(6); row.set_margin_bottom(2)
        lbl = Gtk.Label(label=letter); lbl.get_style_context().add_class("st-sec")
        line = Gtk.Box(); line.get_style_context().add_class("pop-sep"); line.set_valign(Gtk.Align.CENTER)
        row.pack_start(lbl, False, False, 0); row.pack_start(line, True, True, 0)
        return row

    def _bind_app_drag(self, widget, app_obj=None, pin_dict=None):
        import shutil, time
        def dlog(msg):
            try: open("/tmp/spore_dnd.log", "a", encoding="utf-8").write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")
            except Exception: pass
        try: widget.drag_source_unset()
        except Exception: pass
        widget.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
        )
        st = {"pressed": False, "dragging": False, "sx": 0.0, "sy": 0.0, "ghost": None}

        def _resolve_desktop_path():
            if app_obj and hasattr(app_obj, "get_filename"):
                fn = app_obj.get_filename()
                if fn and os.path.exists(fn):
                    return fn
            if pin_dict:
                pid = pin_dict.get("id", "app")
                for d_dir in (os.path.expanduser("~/.local/share/applications"), "/usr/share/applications"):
                    cand = os.path.join(d_dir, f"{pid}.desktop")
                    if os.path.exists(cand):
                        return cand
                tmp_d = f"/tmp/spore-drag-{pid}.desktop"
                cmd = pin_dict.get("cmd", "").rstrip("&").strip()
                nm = pin_dict.get("name", pid)
                ic = pin_dict.get("icon", "application-x-executable")
                open(tmp_d, "w", encoding="utf-8").write(
                    f"[Desktop Entry]\nType=Application\nName={nm}\nExec={cmd}\nIcon={ic}\nTerminal=false\n"
                )
                return tmp_d
            return ""

        def _copy_to_desktop():
            src = _resolve_desktop_path()
            if not src or not os.path.exists(src):
                return
            home = os.path.expanduser("~")
            desk = next((os.path.join(home, d) for d in ("Рабочий стол", "Desktop") if os.path.isdir(os.path.join(home, d))), None)
            if not desk:
                return
            dst = os.path.join(desk, os.path.basename(src))
            try:
                if os.path.abspath(src) != os.path.abspath(dst):
                    shutil.copy2(src, dst)
                    os.chmod(dst, 0o755)
                    dlog(f"COPIED_TO_DESKTOP: {src} -> {dst}")
            except Exception:
                pass

        def on_press(w, ev):
            dlog(f"PRESS btn={ev.button} x={ev.x_root:.0f} y={ev.y_root:.0f} app={getattr(app_obj, 'get_name', lambda: pin_dict)()}")
            if ev.button == 1:
                st["pressed"] = True
                st["dragging"] = False
                st["sx"], st["sy"] = ev.x_root, ev.y_root
            return False

        def on_motion(w, ev):
            if not st["pressed"]:
                return False
            if not st["dragging"]:
                if abs(ev.x_root - st["sx"]) + abs(ev.y_root - st["sy"]) < 9:
                    return False
                st["dragging"] = True
                dlog("DRAG_START ghost created")
                top = w.get_toplevel()
                if top:
                    top._hold_open = True
                ico_str = _gicon_to_str(app_obj.get_icon()) if app_obj else (pin_dict.get("icon", "") if pin_dict else "")
                pb = load_pixbuf(ico_str, 34) or load_pixbuf(f"{ICONS}/dock-apps.svg", 34)
                gw = Gtk.Window(type=Gtk.WindowType.POPUP)
                gw.set_decorated(False)
                gw.set_keep_above(True)
                gw.set_app_paintable(True)
                vis = gw.get_screen().get_rgba_visual()
                if vis: gw.set_visual(vis)
                if pb: gw.add(Gtk.Image.new_from_pixbuf(pb))
                gw.show_all()
                st["ghost"] = gw
            if st["ghost"]:
                st["ghost"].move(int(ev.x_root) - 17, int(ev.y_root) - 17)
            return True

        def on_release(w, ev):
            dlog(f"RELEASE btn={ev.button} was_drag={st['dragging']} x={ev.x_root:.0f} y={ev.y_root:.0f}")
            if ev.button != 1:
                return False
            was_drag = st["dragging"]
            st["pressed"] = False
            st["dragging"] = False
            if st["ghost"]:
                try: st["ghost"].destroy()
                except Exception: pass
                st["ghost"] = None
            if was_drag:
                if ev.y_root <= 34:
                    src = _resolve_desktop_path()
                    if src:
                        from bar_core import parse_desktop_file
                        parsed = parse_desktop_file(src)
                        top_bar = next((win for win in Gtk.Window.list_toplevels() if hasattr(win, "taskbar")), None)
                        if parsed and top_bar:
                            top_bar.taskbar.add_pin(parsed)
                else:
                    _copy_to_desktop()
                top = w.get_toplevel()
                if top:
                    GLib.timeout_add(150, lambda: (setattr(top, "_hold_open", False), False)[1])
                return True
            return False

        widget.connect("button-press-event", on_press)
        widget.connect("motion-notify-event", on_motion)
        widget.connect("button-release-event", on_release)
        widget.connect("drag-begin", lambda w, ctx: (dlog("GTK_DRAG_BEGIN_CANCELLED"), Gtk.drag_cancel(ctx)))
        widget.connect("drag-failed", lambda *_: True)

    def _wrap_draggable(self, btn, on_click_fn, app_obj=None, pin_dict=None, on_rclick_fn=None):
        import shutil, time
        def dlog(msg):
            try: open("/tmp/spore_dnd.log", "a", encoding="utf-8").write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")
            except Exception: pass

        eb = Gtk.EventBox()
        eb.set_visible_window(False)
        eb.set_above_child(True)
        eb.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
        )
        eb.add(btn)
        st = {"pressed": False, "dragging": False, "sx": 0.0, "sy": 0.0, "ghost": None}

        def _resolve_desktop_path():
            if app_obj and hasattr(app_obj, "get_filename"):
                fn = app_obj.get_filename()
                if fn and os.path.exists(fn): return fn
            if pin_dict:
                pid = pin_dict.get("id", "app")
                for d_dir in (os.path.expanduser("~/.local/share/applications"), "/usr/share/applications"):
                    cand = os.path.join(d_dir, f"{pid}.desktop")
                    if os.path.exists(cand): return cand
                tmp_d = f"/tmp/spore-drag-{pid}.desktop"
                cmd = pin_dict.get("cmd", "").rstrip("&").strip()
                nm = pin_dict.get("name", pid)
                ic = pin_dict.get("icon", "application-x-executable")
                open(tmp_d, "w", encoding="utf-8").write(f"[Desktop Entry]\nType=Application\nName={nm}\nExec={cmd}\nIcon={ic}\nTerminal=false\n")
                return tmp_d
            return ""

        def _copy_to_desktop():
            src = _resolve_desktop_path()
            dlog(f"RESOLVE_SRC: {src}")
            if not src or not os.path.exists(src): return
            home = os.path.expanduser("~")
            desk = next((os.path.join(home, d) for d in ("Рабочий стол", "Desktop") if os.path.isdir(os.path.join(home, d))), None)
            if not desk: return
            dst = os.path.join(desk, os.path.basename(src))
            try:
                if os.path.abspath(src) != os.path.abspath(dst):
                    shutil.copy2(src, dst)
                    os.chmod(dst, 0o755)
                    dlog(f"COPIED_OK: {dst}")
            except Exception as ex:
                dlog(f"COPY_ERR: {ex}")

        def on_press(w, ev):
            if ev.button == 3 and on_rclick_fn:
                on_rclick_fn(ev); return True
            if ev.button == 1:
                st["pressed"] = True; st["dragging"] = False
                st["sx"], st["sy"] = ev.x_root, ev.y_root
                dlog(f"PRESS x={ev.x_root:.0f} y={ev.y_root:.0f}")
                return True
            return False

        def on_motion(w, ev):
            if not st["pressed"]: return False
            if not st["dragging"]:
                if abs(ev.x_root - st["sx"]) + abs(ev.y_root - st["sy"]) < 9:
                    return True
                st["dragging"] = True
                dlog("DRAG_START")
                top = w.get_toplevel()
                if top:
                    top._hold_open = True
                ico_str = _gicon_to_str(app_obj.get_icon()) if app_obj else (pin_dict.get("icon", "") if pin_dict else "")
                pb = load_pixbuf(ico_str, 36) or load_pixbuf(f"{ICONS}/dock-apps.svg", 36)
                gw = Gtk.Window(type=Gtk.WindowType.POPUP)
                gw.set_decorated(False); gw.set_keep_above(True); gw.set_app_paintable(True)
                vis = gw.get_screen().get_rgba_visual()
                if vis: gw.set_visual(vis)
                if pb: gw.add(Gtk.Image.new_from_pixbuf(pb))
                gw.show_all()
                st["ghost"] = gw
            if st["ghost"]:
                st["ghost"].move(int(ev.x_root) - 18, int(ev.y_root) - 18)
            return True

        def on_release(w, ev):
            if ev.button != 1 or not st["pressed"]: return False
            was_drag = st["dragging"]
            st["pressed"] = False; st["dragging"] = False
            dlog(f"RELEASE was_drag={was_drag} x={ev.x_root:.0f} y={ev.y_root:.0f}")
            if st["ghost"]:
                try: st["ghost"].destroy()
                except Exception: pass
                st["ghost"] = None
            if was_drag:
                if ev.y_root <= 34:
                    src = _resolve_desktop_path()
                    if src:
                        from bar_core import parse_desktop_file
                        parsed = parse_desktop_file(src)
                        top_bar = next((win for win in Gtk.Window.list_toplevels() if hasattr(win, "taskbar")), None)
                        if parsed and top_bar:
                            top_bar.taskbar.add_pin(parsed)
                            dlog("PINNED_TO_BAR")
                else:
                    _copy_to_desktop()
                top = w.get_toplevel()
                if top:
                    GLib.timeout_add(150, lambda: (setattr(top, "_hold_open", False), False)[1])
            else:
                on_click_fn()
            return True

        eb.connect("enter-notify-event", lambda *_: (btn.set_state_flags(Gtk.StateFlags.PRELIGHT, False), False)[-1])
        eb.connect("leave-notify-event", lambda *_: (btn.unset_state_flags(Gtk.StateFlags.PRELIGHT), False)[-1])
        eb.connect("button-press-event", on_press)
        eb.connect("motion-notify-event", on_motion)
        eb.connect("button-release-event", on_release)
        return eb

    def render_left(self):
        cur_h = self.left_col.get_allocated_height()
        if cur_h > 120 and not getattr(self, '_base_left_h', 0): self._base_left_h = cur_h
        if getattr(self, '_base_left_h', 0): self.left_col.set_size_request(-1, self._base_left_h)
        for c in self.left_col.get_children(): self.left_col.remove(c)
        q = self.entry.get_text().strip()
        self.first_action = None

        if q:
            hdr = Gtk.Label(label=tr("РЕЗУЛЬТАТЫ ПОИСКА")); hdr.get_style_context().add_class("st-sec"); hdr.set_xalign(0.0)
            self.left_col.pack_start(hdr, False, False, 0)
            calc = safe_calc(q)
            if calc is not None:
                cb = Gtk.Button(label=f"=  {calc}   (Enter — копировать)")
                cb.get_style_context().add_class("st-res-first"); cb.get_child().set_xalign(0.0)
                act = lambda v=calc: (Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(v, -1), self.close_cb())
                cb.connect("clicked", lambda *a: act()); self.first_action = act
                self.left_col.pack_start(cb, False, False, 0)

            sc = Gtk.ScrolledWindow(); sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            hits = [a for a in self.all_apps if smart_match_app(q, a["name"], a.get("raw", ""), a.get("id", ""))]
            gen = getattr(self, "_srch_gen", 0) + 1
            self._srch_gen = gen
            revs, last_lang = [], None
            has_en = any("a" <= x["name"].lstrip()[:1].lower() <= "z" for x in hits[:25])
            has_ru = any("а" <= x["name"].lstrip()[:1].lower() <= "я" or x["name"].lstrip()[:1].lower() == "ё" for x in hits[:25])
            for i, a in enumerate(hits[:25]):
                ch = a["name"].lstrip()[:1].lower()
                lang = "en" if ("a" <= ch <= "z") else ("ru" if ("а" <= ch <= "я" or ch == "ё") else "other")
                if has_en and has_ru and lang != last_lang:
                    last_lang = lang
                    lbl_t = tr("Английский (A–Z)") if lang == "en" else (tr("Русский (А–Я)") if lang == "ru" else tr("Символы и прочие"))
                    vb.pack_start(self._mk_alpha_hdr(lbl_t), False, False, 0)
                b = Gtk.Button(); b.get_style_context().add_class("st-res-first" if (i == 0 and calc is None) else "st-list-btn")
                hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                hb.pack_start(get_icon_img(a["ico"], 18), False, False, 0)
                lb = Gtk.Label(label=a["name"]); lb.set_xalign(0.0); lb.set_ellipsize(3)
                hb.pack_start(lb, True, True, 0); b.add(hb)
                act = lambda app=a["app"]: (self.close_cb(), app.launch([], None))
                if i == 0 and not self.first_action: self.first_action = act
                row_w = self._wrap_draggable(b, act, app_obj=a["app"])
                rv = Gtk.Revealer(); rv.set_transition_type(Gtk.RevealerTransitionType.SLIDE_UP); rv.set_transition_duration(160)
                rv.add(row_w); rv.set_reveal_child(False)
                vb.pack_start(rv, False, False, 0); revs.append(rv)
            for idx_r, rv in enumerate(revs):
                GLib.timeout_add(15 + idx_r * 18, lambda w=rv, g=gen: (w.set_reveal_child(True), False)[-1] if getattr(self, "_srch_gen", 0) == g else False)
            if not hits and calc is None:
                nl = Gtk.Label(label=tr("Ничего не найдено")); nl.get_style_context().add_class("pop-sub"); nl.set_xalign(0.0)
                vb.pack_start(nl, False, False, 4)
            sc.add(vb); self.left_col.pack_start(sc, True, True, 0)
        elif not self.show_all_mode:
            hdr = Gtk.Label(label=tr("ЗАКРЕПЛЁННЫЕ")); hdr.get_style_context().add_class("st-sec"); hdr.set_xalign(0.0)
            self.left_col.pack_start(hdr, False, False, 0)
            pins = self._load_pins()[:6]
            grid = Gtk.Grid(); grid.set_row_spacing(6); grid.set_column_spacing(6); grid.set_column_homogeneous(True)
            for idx, p in enumerate(pins):
                tile = Gtk.Button(); tile.get_style_context().add_class("st-tile")
                tb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
                tb.pack_start(get_icon_img(p.get("icon", ""), 26), False, False, 0)
                tl = Gtk.Label(label=p.get("name", p["id"])); tl.set_ellipsize(3); tl.set_max_width_chars(12)
                tb.pack_start(tl, False, False, 0); tile.add(tb)
                act_p = lambda c=p["cmd"]: (self.close_cb(), subprocess.Popen(c, shell=True))
                rclk_p = lambda e, i=idx: self._pin_ctx(i, e)
                grid.attach(self._wrap_draggable(tile, act_p, pin_dict=p, on_rclick_fn=rclk_p), idx % 2, idx // 2, 1, 1)
            self.left_col.pack_start(grid, False, False, 0)

            rec_hdr = Gtk.Label(label=tr("НЕДАВНИЕ")); rec_hdr.get_style_context().add_class("st-sec"); rec_hdr.set_xalign(0.0)
            rec_hdr.set_margin_top(4)
            self.left_col.pack_start(rec_hdr, False, False, 0)
            rec_vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            try:
                rec_items = [it for it in Gtk.RecentManager.get_default().get_items() if it.exists()]
                rec_items.sort(key=lambda it: it.get_modified(), reverse=True)
            except Exception:
                rec_items = []
            for it in rec_items[:3]:
                rb = Gtk.Button(); rb.get_style_context().add_class("st-list-btn")
                rhb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                try:
                    g_ic = it.get_gicon()
                    ic_str = _gicon_to_str(g_ic) if g_ic else "text-x-generic"
                except Exception:
                    ic_str = "text-x-generic"
                rhb.pack_start(get_icon_img(ic_str, 16), False, False, 0)
                rl = Gtk.Label(label=it.get_display_name() or "Файл"); rl.set_xalign(0.0); rl.set_ellipsize(3)
                rhb.pack_start(rl, True, True, 0); rb.add(rhb)
                uri = it.get_uri()
                rb.connect("clicked", lambda *a, u=uri: (self.close_cb(), subprocess.Popen(["gio", "open", u])))
                rec_vb.pack_start(rb, False, False, 0)
            if not rec_items:
                emp = Gtk.Label(label=tr("Нет недавних файлов")); emp.get_style_context().add_class("pop-sub"); emp.set_xalign(0.0)
                rec_vb.pack_start(emp, False, False, 2)
            self.left_col.pack_start(rec_vb, True, True, 0)

            ab = Gtk.Button(label=tr("Все приложения   ›")); ab.get_style_context().add_class("st-all-btn")
            ab.connect("clicked", lambda *a: (setattr(self, "show_all_mode", True), self.render_left()))
            self.left_col.pack_end(ab, False, False, 0)
        else:
            top_r = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            hl = Gtk.Label(label=tr("ВСЕ ПРИЛОЖЕНИЯ")); hl.get_style_context().add_class("st-sec"); hl.set_xalign(0.0)
            bk = Gtk.Button(label=tr("‹ Назад")); bk.get_style_context().add_class("st-back-btn")
            bk.connect("clicked", lambda *a: (setattr(self, "show_all_mode", False), self.render_left()))
            top_r.pack_start(hl, True, True, 0); top_r.pack_end(bk, False, False, 0)
            self.left_col.pack_start(top_r, False, False, 0)
            sc = Gtk.ScrolledWindow(); sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            last_hdr = None
            for a in self.all_apps:
                ch = a["name"].lstrip()[:1].upper()
                hdr_lbl = ch if ("A" <= ch <= "Z" or "А" <= ch <= "Я" or ch == "Ё") else "#"
                if hdr_lbl != last_hdr:
                    last_hdr = hdr_lbl
                    vb.pack_start(self._mk_alpha_hdr(hdr_lbl), False, False, 0)
                b = Gtk.Button(); b.get_style_context().add_class("st-list-btn")
                hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                hb.pack_start(get_icon_img(a["ico"], 18), False, False, 0)
                lb = Gtk.Label(label=a["name"]); lb.set_xalign(0.0); lb.set_ellipsize(3)
                hb.pack_start(lb, True, True, 0); b.add(hb)
                act_a = lambda app=a["app"]: (self.close_cb(), app.launch([], None))
                vb.pack_start(self._wrap_draggable(b, act_a, app_obj=a["app"]), False, False, 0)
            sc.add(vb); self.left_col.pack_start(sc, True, True, 0)
        self.left_col.show_all()
