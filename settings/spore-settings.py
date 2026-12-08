#!/usr/bin/env python3
import os, sys, signal, subprocess, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib, GLibUnix, GdkPixbuf

sys.path.insert(0, "/opt/spore/viget")
sys.path.insert(0, "/opt/spore/settings")
from bar_core import get_theme
from settings_core import get_app_cfg, resolve_effective_ui_theme
from page_themes import build_themes_page
from page_bar import build_bar_page
from page_wm import build_wm_page
from page_look import build_look_page
from page_wall import build_wall_page
from page_ui_mode import build_ui_mode_page
import sys as _sys; _sys.path.insert(0, "/opt/spore") if "/opt/spore" not in _sys.path else None; from spore_i18n import tr, apply_system_locale; apply_system_locale()
from page_lock import build_lockscreen_page
from page_sys import build_net_page, build_pwr_page, build_sys_page
from page_keyboard import build_input_page, build_shortcut_category_page
from page_apps import build_apps_default_page, fill_app_details
from kbd_core import get_full_apps_catalog, load_fixed_icon, smart_match_app
from gi.repository import Pango

MAIN_ITEMS = [("sys", tr("Система"), "sys"), ("_apps", tr("Приложения  ›"), "apps"), ("_kbd", tr("Клавиатура  ›"), "kbd"), ("_custom", tr("Кастомизация  ›"), "custom")]
APPS_ITEMS = [("apps_def", tr("Используемые"), "apps-def"), ("_apps_all", tr("Все приложения  ›"), "apps-all")]
KBD_ITEMS = [("kbd_input", tr("Ввод и раскладки"), "kbd-input"), ("kbd_shots", tr("Снимки экрана"), "kbd-shots"), ("kbd_sys", tr("Система и окна"), "kbd-sys"), ("kbd_media", tr("Звук и экран"), "kbd-media"), ("kbd_apps", tr("Программы"), "kbd-apps")]
CUSTOM_ITEMS = [("themes", tr("Темы"), "themes"), ("ui_mode", tr("Светлая и тёмная"), "ui-mode"), ("bar", tr("Панель"), "bar"), ("wm", tr("Окна"), "wm"), ("look", tr("Оформление"), "look"), ("wall", tr("Обои"), "wall"), ("lockscreen", tr("Экран блокировки"), "lock")]

class SporeSettingsWin(Gtk.Window):
    def __init__(self, start_page="sys"):
        super().__init__(title=tr("Настройки"))
        self.set_default_size(920, 620); self.set_size_request(920, 600); self.set_position(Gtk.WindowPosition.CENTER)
        self.apply_css()

        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        side.set_size_request(220, -1); side.get_style_context().add_class("sp-sidebar")

        self.nav_stack = Gtk.Stack()
        self.nav_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT); self.nav_stack.set_transition_duration(150)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE); self.stack.set_transition_duration(130)

        builders = {
            "themes": lambda: self._wrap(build_themes_page(self.apply_css)),
            "bar": lambda: self._wrap(build_bar_page(self.apply_css)),
            "wm": lambda: self._wrap(build_wm_page()),
            "look": lambda: self._wrap(build_look_page(self.apply_css)),
            "ui_mode": lambda: self._wrap(build_ui_mode_page(self.apply_css)),
            "wall": lambda: self._wrap(build_wall_page()),
            "lockscreen": lambda: self._wrap(build_lockscreen_page()),
            "net": lambda: self._wrap(build_net_page()),
            "pwr": lambda: self._wrap(build_pwr_page()),
            "sys": lambda: self._wrap(build_sys_page()),
            "apps_def": lambda: self._wrap(build_apps_default_page()),
            "apps_detail": lambda: self._wrap(self._build_app_detail_host()),
            "kbd_input": lambda: self._wrap(build_input_page()),
            "kbd_shots": lambda: self._wrap(build_shortcut_category_page("Снимки экрана", ("shots",))),
            "kbd_sys": lambda: self._wrap(build_shortcut_category_page("Система и окна", ("system", "windows"))),
            "kbd_media": lambda: self._wrap(build_shortcut_category_page("Звук и экран", ("audio", "display"))),
            "kbd_apps": lambda: self._wrap(build_shortcut_category_page("Программы и команды", ("apps",), allow_add=True)),
        }
        for pid, fn in builders.items(): self.stack.add_named(fn(), pid)

        m_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        t1 = Gtk.Label(label=tr("Настройки")); t1.set_xalign(0.0); t1.get_style_context().add_class("sp-side-title")
        m_box.pack_start(t1, False, False, 0)
        self.main_lb = Gtk.ListBox(); self.main_lb.get_style_context().add_class("sp-nav-list")
        main_rows = {}
        for pid, title, glyph in MAIN_ITEMS:
            r = self._make_nav_row(pid, title, glyph); self.main_lb.add(r); main_rows[pid] = r
        m_box.pack_start(self.main_lb, True, True, 0)
        self.nav_stack.add_named(m_box, "main")

        c_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        back_b = Gtk.Button(label=tr("‹  Настройки")); back_b.get_style_context().add_class("sp-xf-btn"); back_b.get_child().set_xalign(0.0)
        t2 = Gtk.Label(label=tr("Кастомизация")); t2.set_xalign(0.0); t2.get_style_context().add_class("sp-side-title")
        c_box.pack_start(back_b, False, False, 0); c_box.pack_start(t2, False, False, 0)
        self.cust_lb = Gtk.ListBox(); self.cust_lb.get_style_context().add_class("sp-nav-list")
        cust_rows = {}
        for pid, title, glyph in CUSTOM_ITEMS:
            r = self._make_nav_row(pid, title, glyph); self.cust_lb.add(r); cust_rows[pid] = r
        c_box.pack_start(self.cust_lb, True, True, 0)
        self.nav_stack.add_named(c_box, "custom")

        def open_custom():
            self.nav_stack.set_visible_child_name("custom")
            sel = self.cust_lb.get_selected_row() or cust_rows["themes"]
            self.cust_lb.select_row(sel); self.stack.set_visible_child_name(sel.page_id)

        k_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        k_back = Gtk.Button(label=tr("‹  Настройки")); k_back.get_style_context().add_class("sp-xf-btn"); k_back.get_child().set_xalign(0.0)
        tk = Gtk.Label(label=tr("Клавиатура")); tk.set_xalign(0.0); tk.get_style_context().add_class("sp-side-title")
        k_box.pack_start(k_back, False, False, 0); k_box.pack_start(tk, False, False, 0)
        self.kbd_lb = Gtk.ListBox(); self.kbd_lb.get_style_context().add_class("sp-nav-list")
        kbd_rows = {}
        for pid, title, glyph in KBD_ITEMS:
            r = self._make_nav_row(pid, title, glyph); self.kbd_lb.add(r); kbd_rows[pid] = r
        k_box.pack_start(self.kbd_lb, True, True, 0)
        self.nav_stack.add_named(k_box, "kbd")

        def open_kbd():
            self.nav_stack.set_visible_child_name("kbd")
            sel = self.kbd_lb.get_selected_row() or kbd_rows["kbd_input"]
            self.kbd_lb.select_row(sel); self.stack.set_visible_child_name(sel.page_id)

        self.kbd_lb.connect("row-selected", lambda b, r: self.stack.set_visible_child_name(r.page_id) if r else None)

        a_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        a_back = Gtk.Button(label=tr("‹  Настройки")); a_back.get_style_context().add_class("sp-xf-btn"); a_back.get_child().set_xalign(0.0)
        ta = Gtk.Label(label=tr("Приложения")); ta.set_xalign(0.0); ta.get_style_context().add_class("sp-side-title")
        a_box.pack_start(a_back, False, False, 0); a_box.pack_start(ta, False, False, 0)
        self.apps_lb = Gtk.ListBox(); self.apps_lb.get_style_context().add_class("sp-nav-list")
        apps_rows = {}
        for pid, title, glyph in APPS_ITEMS:
            r = self._make_nav_row(pid, title, glyph); self.apps_lb.add(r); apps_rows[pid] = r
        a_box.pack_start(self.apps_lb, True, True, 0)
        self.nav_stack.add_named(a_box, "apps")

        def open_apps():
            self.nav_stack.set_visible_child_name("apps")
            sel = self.apps_lb.get_selected_row() or apps_rows["apps_def"]
            self.apps_lb.select_row(sel); self.stack.set_visible_child_name(sel.page_id)

        aa_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        aa_back = Gtk.Button(label=tr("‹  Приложения")); aa_back.get_style_context().add_class("sp-xf-btn"); aa_back.get_child().set_xalign(0.0)
        taa = Gtk.Label(label=tr("Все приложения")); taa.set_xalign(0.0); taa.get_style_context().add_class("sp-side-title")
        aa_search = Gtk.SearchEntry(); aa_search.set_placeholder_text(tr("Поиск…"))
        aa_box.pack_start(aa_back, False, False, 0); aa_box.pack_start(taa, False, False, 0); aa_box.pack_start(aa_search, False, False, 0)
        aa_sc = Gtk.ScrolledWindow(); aa_sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.apps_all_lb = Gtk.ListBox(); self.apps_all_lb.get_style_context().add_class("sp-nav-list")
        aa_sc.add(self.apps_all_lb); aa_box.pack_start(aa_sc, True, True, 0)
        self.nav_stack.add_named(aa_box, "apps_all")

        self._apps_gen = 0
        def _lang_group(name):
            ch = name.lstrip()[:1].lower()
            if "a" <= ch <= "z": return ("en", tr("Английский (A–Z)"))
            if "а" <= ch <= "я" or ch == "ё": return ("ru", tr("Русский (А–Я)"))
            return ("other", tr("Символы и прочие"))

        def populate_apps_all(q="", animate=False):
            self._apps_gen += 1
            gen = self._apps_gen
            vadj = aa_sc.get_vadjustment()
            from_bottom = (vadj.get_value() > 40)
            trans = Gtk.RevealerTransitionType.SLIDE_DOWN if from_bottom else Gtk.RevealerTransitionType.SLIDE_UP
            for ch in self.apps_all_lb.get_children(): self.apps_all_lb.remove(ch)
            vadj.set_value(0)
            revs, last_grp, first_app_row = [], None, None
            for it in get_full_apps_catalog():
                if not smart_match_app(q, it["name"], it.get("pkg", ""), it.get("desc", "")): continue
                grp_id, grp_title = _lang_group(it["name"])
                if grp_id != last_grp:
                    last_grp = grp_id
                    hdr_r = Gtk.ListBoxRow(); hdr_r.set_selectable(False); hdr_r.set_activatable(False); hdr_r.app_item = None
                    hl = Gtk.Label(label=grp_title, xalign=0.0); hl.get_style_context().add_class("row-desc")
                    hl.set_margin_start(10); hl.set_margin_top(6); hl.set_margin_bottom(2)
                    hdr_r.add(hl); self.apps_all_lb.add(hdr_r)
                r = Gtk.ListBoxRow(); r.set_size_request(-1, 36)
                rev = Gtk.Revealer(); rev.set_transition_type(trans); rev.set_transition_duration(220)
                hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10); hb.get_style_context().add_class("sp-nav-row")
                ic = load_fixed_icon(it["icon"], 18)
                lb = Gtk.Label(label=it["name"]); lb.set_xalign(0.0); lb.set_ellipsize(Pango.EllipsizeMode.END); lb.set_max_width_chars(17)
                lb.get_style_context().add_class("sp-nav-lbl")
                hb.pack_start(ic, False, False, 0); hb.pack_start(lb, True, True, 0)
                rev.add(hb); rev.set_reveal_child(not animate)
                r.add(rev); r.app_item = it
                self.apps_all_lb.add(r); revs.append(rev)
                if first_app_row is None: first_app_row = r
            self.apps_all_lb.show_all()
            if animate:
                for idx, rv in enumerate(revs[:22]):
                    GLib.timeout_add(20 + idx * 24, lambda w=rv, g=gen: (w.set_reveal_child(True), False)[-1] if self._apps_gen == g else False)
                for rv in revs[22:]: rv.set_reveal_child(True)
            if first_app_row:
                self.apps_all_lb.select_row(first_app_row)
                show_selected_app(first_app_row.app_item)

        def show_selected_app(item):
            if not item: return
            self._detail_slot = 1 - self._detail_slot
            slot = f"d{self._detail_slot}"
            box = self.app_detail_stack.get_child_by_name(slot)
            fill_app_details(box, item, lambda: populate_apps_all(aa_search.get_text()))
            sc_wrap = self.stack.get_child_by_name("apps_detail")
            if sc_wrap: sc_wrap.show_all()
            self.app_detail_stack.set_visible_child_name(slot)

        def open_apps_all():
            self.nav_stack.set_visible_child_name("apps_all")
            self.stack.set_visible_child_name("apps_detail")
            populate_apps_all(aa_search.get_text(), animate=True)

        aa_search.connect("search-changed", lambda e: populate_apps_all(e.get_text(), animate=True))
        self.apps_all_lb.connect("row-selected", lambda b, r: show_selected_app(r.app_item) if (r and getattr(r, "app_item", None)) else None)
        aa_back.connect("clicked", lambda *_: open_apps())
        self.apps_lb.connect("row-activated", lambda b, r: open_apps_all() if r.page_id == "_apps_all" else self.stack.set_visible_child_name(r.page_id))
        self.apps_lb.connect("row-selected", lambda b, r: open_apps_all() if (r and r.page_id == "_apps_all") else (self.stack.set_visible_child_name(r.page_id) if r else None))

        def back_main(*a):
            self.nav_stack.set_visible_child_name("main")
            self.main_lb.select_row(main_rows["sys"]); self.stack.set_visible_child_name("sys")

        self.main_lb.connect("row-activated", lambda b, r: open_custom() if r.page_id == "_custom" else (open_kbd() if r.page_id == "_kbd" else (open_apps() if r.page_id == "_apps" else self.stack.set_visible_child_name(r.page_id))))
        self.main_lb.connect("row-selected", lambda b, r: self.stack.set_visible_child_name(r.page_id) if (r and r.page_id not in ("_custom", "_kbd", "_apps")) else None)
        self.cust_lb.connect("row-selected", lambda b, r: self.stack.set_visible_child_name(r.page_id) if r else None)
        back_b.connect("clicked", back_main)
        k_back.connect("clicked", back_main)
        a_back.connect("clicked", back_main)

        side.pack_start(self.nav_stack, True, True, 0)
        xf_btn = Gtk.Button(label=tr("Открыть настройки\nграфической системы  ↗")); xf_btn.get_style_context().add_class("sp-xf-btn")
        xf_btn.get_child().set_xalign(0.0); xf_btn.connect("clicked", lambda *a: subprocess.Popen("xfce4-settings-manager &", shell=True))
        side.pack_end(xf_btn, False, False, 0)

        root.pack_start(side, False, False, 0); root.pack_start(self.stack, True, True, 0)
        self.add(root); self.connect("destroy", Gtk.main_quit); self.show_all()

        if start_page in apps_rows:
            self.nav_stack.set_visible_child_name("apps"); self.apps_lb.select_row(apps_rows[start_page]); self.stack.set_visible_child_name(start_page)
        elif start_page in kbd_rows:
            self.nav_stack.set_visible_child_name("kbd"); self.kbd_lb.select_row(kbd_rows[start_page]); self.stack.set_visible_child_name(start_page)
        elif start_page in cust_rows:
            self.nav_stack.set_visible_child_name("custom"); self.cust_lb.select_row(cust_rows[start_page]); self.stack.set_visible_child_name(start_page)
        else:
            pid = start_page if start_page in main_rows else "sys"
            self.nav_stack.set_visible_child_name("main"); self.main_lb.select_row(main_rows[pid]); self.stack.set_visible_child_name(pid)

    def _build_app_detail_host(self):
        self.app_detail_stack = Gtk.Stack()
        self.app_detail_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.app_detail_stack.set_transition_duration(130)
        self._detail_slot = 0
        for slot in ("d0", "d1"):
            b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
            b.set_margin_top(20); b.set_margin_bottom(20); b.set_margin_start(24); b.set_margin_end(24)
            self.app_detail_stack.add_named(b, slot)
        return self.app_detail_stack

    def _load_nav_svg(self, name):
        col = "#181a1e" if resolve_effective_ui_theme() == "light" else "#eef2f0"
        svg_p = f"/opt/spore/settings/icons/{name}.svg"
        try:
            raw = open(svg_p, "r", encoding="utf-8").read().replace("#eef2f0", col).encode("utf-8")
            ld = GdkPixbuf.PixbufLoader.new_with_type("svg")
            ld.set_size(17, 17); ld.write(raw); ld.close()
            return ld.get_pixbuf()
        except Exception:
            return None

    def _make_nav_row(self, pid, title, glyph):
        r = Gtk.ListBoxRow()
        hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=11); hb.get_style_context().add_class("sp-nav-row")
        pb = self._load_nav_svg(glyph)
        if pb:
            ic = Gtk.Image.new_from_pixbuf(pb); ic.set_size_request(18, 18)
        else:
            ic = Gtk.Label(label=glyph); ic.set_size_request(18, -1); ic.get_style_context().add_class("sp-nav-ico")
        if not hasattr(self, "_nav_svgs"): self._nav_svgs = []
        self._nav_svgs.append((ic, glyph))
        lb = Gtk.Label(label=title); lb.set_xalign(0.0); lb.get_style_context().add_class("sp-nav-lbl")
        hb.pack_start(ic, False, False, 0); hb.pack_start(lb, True, True, 0); r.add(hb); r.page_id = pid; return r

    def _wrap(self, w):
        sc = Gtk.ScrolledWindow(); sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sc.add(w); return sc

    def apply_css(self):
        for ic, gl in getattr(self, "_nav_svgs", []):
            pb = self._load_nav_svg(gl)
            if pb and isinstance(ic, Gtk.Image): ic.set_from_pixbuf(pb)
        acc = get_theme()["accent"]; _h = acc.lstrip("#")
        _lum = (0.299*int(_h[0:2],16) + 0.587*int(_h[2:4],16) + 0.114*int(_h[4:6],16))/255.0 if len(_h)==6 else 0.5
        acc_fg = "#111317" if _lum > 0.62 else "#ffffff"
        is_light = (resolve_effective_ui_theme() == "light")
        if is_light:
            bg_win, fg_win = "#f4f5f7", "#181a1e"
            bg_side, bd_side, fg_title = "#eaecf0", "#d5d9e2", "#111317"
            bg_sel, fg_nav, fg_nav_sel = "#dfe3ec", "#4b5563", "#111317"
            bg_card, bd_card = "#ffffff", "#dcdfe6"
            fg_row, fg_desc = "#181a1e", "#6b7280"
            bg_seg, bd_seg, bg_btn, bd_btn, fg_btn, bg_btn_h = "#e5e8ef", "#cfd5e0", "#f1f3f7", "#cbd2df", "#1f2937", "#e2e6ef"
            bg_drag = "#e8ecf4"
        else:
            bg_win, fg_win = "#181a1e", "#eef2f0"
            bg_side, bd_side, fg_title = "#131518", "#262930", "#ffffff"
            bg_sel, fg_nav, fg_nav_sel = "#252830", "#9ca3af", "#ffffff"
            bg_card, bd_card = "#22252b", "#2c3038"
            fg_row, fg_desc = "#f3f4f6", "#8b949e"
            bg_seg, bd_seg, bg_btn, bd_btn, fg_btn, bg_btn_h = "#16181c", "#2b2f37", "#2b2f38", "#3a3f4b", "#e5e7eb", "#363c48"
            bg_drag = "#2b303b"
        css = f"""
        window {{ background-color: {bg_win}; color: {fg_win}; font-family: "Inter", "Sans"; }}
        .sp-sidebar {{ background-color: {bg_side}; border-right: 1px solid {bd_side}; padding: 20px 12px; }}
        .sp-side-title {{ font-size: 16px; font-weight: 700; color: {fg_title}; padding: 0 10px 14px; }}
        .sp-nav-list {{ background: transparent; }}
        .sp-nav-list row {{ border-radius: 7px; margin-bottom: 3px; padding: 0; }}
        .sp-nav-list row:selected {{ background-color: {bg_sel}; }}
        .sp-nav-row {{ padding: 8px 10px; }}
        .sp-nav-ico, .sp-nav-lbl {{ font-size: 13.5px; color: {fg_nav}; }}
        .sp-nav-list row:selected .sp-nav-lbl, .sp-nav-list row:selected .sp-nav-ico {{ color: {fg_nav_sel}; font-weight: 600; }}
        .sp-xf-btn {{ background-image: none; background: transparent; border: none; box-shadow: none; color: {fg_desc}; padding: 8px 10px; font-size: 13px; }}
        .sp-xf-btn:hover {{ color: {fg_title}; }}
        .page-title {{ font-size: 20px; font-weight: 700; color: {fg_title}; margin-bottom: 4px; }}
        .prev-outer {{ background-color: {bg_card}; border: 1px solid {bd_card}; border-radius: 10px; padding: 14px; }}
        .grp-card {{ background-color: {bg_card}; border: 1px solid {bd_card}; border-radius: 10px; }}
        .grp-sep {{ background-color: {bd_card}; min-height: 1px; }}
        .grp-row {{ padding: 13px 16px; }}
        .row-title {{ font-size: 13.5px; font-weight: 600; color: {fg_row}; }}
        .row-desc {{ font-size: 12px; color: {fg_desc}; }}
        .seg-wrap {{ background-color: {bg_seg}; border-radius: 7px; padding: 3px; border: 1px solid {bd_seg}; }}
        .seg-btn {{ background-image: none; background-color: {bg_btn}; border: 1px solid {bd_btn}; box-shadow: none; border-radius: 6px; padding: 4px 10px; color: {fg_btn}; font-size: 12px; font-weight: 600; }}
        .seg-btn:hover {{ background-color: {bg_btn_h}; border-color: #525969; color: {fg_title}; }}
        .seg-active {{ background-image: none; box-shadow: none; background-color: {acc}; border-color: {acc}; color: {acc_fg}; font-weight: 700; }}
        .seg-active label {{ color: {acc_fg}; }}
        .seg-active:hover {{ background-image: none; box-shadow: none; background-color: {acc}; border-color: {acc}; color: {acc_fg}; }}
        .wm-locked .seg-btn:hover, .seg-btn:disabled:hover {{ background-color: {bg_btn}; border-color: {bd_btn}; color: {fg_btn}; }}
        switch:checked {{ background-color: {acc}; }}
        scale highlight {{ background-color: {acc}; }}
        .wm-locked {{ opacity: 0.42; }}
        .tray-drag-active {{ background-color: {bg_drag}; border-radius: 8px; padding: 13px 16px; }}
        .tray-mini {{ padding: 2px 7px; min-height: 22px; min-width: 22px; font-size: 11px; border-radius: 5px; }}
        .wm-locked .seg-active {{ background-color: {bg_btn}; color: {fg_desc}; }}
        """
        if getattr(self, "_prov", None): Gtk.StyleContext.remove_provider_for_screen(Gdk.Screen.get_default(), self._prov)
        self._prov = Gtk.CssProvider(); self._prov.load_from_data(css.encode())
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self._prov, Gtk.STYLE_PROVIDER_PRIORITY_USER)

if __name__ == "__main__":
    _w = SporeSettingsWin(sys.argv[1] if len(sys.argv) > 1 else "sys")
    GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, lambda: (_w.apply_css(), True)[1])
    signal.signal(signal.SIGINT, lambda *_: os._exit(0))
    Gtk.main()
