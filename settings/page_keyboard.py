import sys, uuid
if '/opt/spore' not in sys.path: sys.path.insert(0, '/opt/spore')
from spore_i18n import tr
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GdkPixbuf
from settings_core import resolve_effective_ui_theme
from page_apps import show_app_info_dialog
from kbd_core import (load_default_apps, get_installed_role_apps, get_full_apps_catalog, 
    DEFAULTS, load_shortcuts, save_shortcuts, get_repeat_cfg, set_repeat_cfg,
    get_layout_cfg, set_layout_cfg, accel_to_caps, normalize_keyval, list_installed_apps
)

AVAILABLE_LAYOUTS = [("us", "Английская (США)"), ("ru", "Русская"), ("de", "Немецкая (Германия)")]
TOGGLE_OPTS = [("grp:alt_shift_toggle", "Alt + Shift"), ("grp:ctrl_shift_toggle", "Ctrl + Shift"), ("grp:win_space_toggle", "Super + Пробел"), ("grp:caps_toggle", "Caps Lock"), ("grp:shifts_toggle", "Оба Shift"), ("", "Не использовать")]

KBD_CSS = b"""
.keycap {
    background-color: rgba(128, 128, 128, 0.15);
    border: 1px solid rgba(128, 128, 128, 0.36);
    border-bottom-width: 2px;
    border-radius: 6px;
    padding: 2px 8px;
    min-width: 34px;
    min-height: 22px;
    font-weight: 600;
    font-size: 11px;
}
.key-btn {
    background: transparent;
    border: 1px solid transparent;
    box-shadow: none;
    padding: 2px 4px;
    border-radius: 8px;
}
.key-btn:hover {
    background-color: rgba(128, 128, 128, 0.10);
    border-color: rgba(128, 128, 128, 0.25);
}
.key-rec {
    background-color: rgba(245, 158, 11, 0.22);
    border: 1px solid rgba(245, 158, 11, 0.75);
    border-radius: 8px;
    padding: 4px 10px;
}
.key-rec label {
    color: inherit;
    font-weight: 600;
    font-size: 12px;
}
.key-empty { opacity: 0.55; font-size: 12px; padding: 3px 8px; }
"""

def _init_css():
    prov = Gtk.CssProvider()
    prov.load_from_data(KBD_CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

def _make_caps(accel, rec=False):
    box = Gtk.Box(spacing=4)
    if rec:
        box.pack_start(Gtk.Label(label="Нажмите комбинацию… (Esc — отмена, Backspace — очистить)"), False, False, 2)
        return box
    caps = accel_to_caps(accel)
    if not caps:
        lbl = Gtk.Label(label=tr("Не назначено")); lbl.get_style_context().add_class("key-empty")
        box.pack_start(lbl, False, False, 0); return box
    for i, c in enumerate(caps):
        if i > 0:
            p = Gtk.Label(label="+"); p.set_opacity(0.45); box.pack_start(p, False, False, 0)
        if c.startswith("svg:"):
            cap = Gtk.Box(); cap.get_style_context().add_class("keycap")
            col = "#181a1e" if resolve_effective_ui_theme() == "light" else "#eef2f0"
            try:
                raw = open(f"/opt/spore/settings/icons/{c[4:]}.svg", "r", encoding="utf-8").read().replace("#eef2f0", col).encode("utf-8")
                ld = GdkPixbuf.PixbufLoader.new_with_type("svg"); ld.set_size(14, 14); ld.write(raw); ld.close()
                im = Gtk.Image.new_from_pixbuf(ld.get_pixbuf()); im.set_halign(Gtk.Align.CENTER); im.set_valign(Gtk.Align.CENTER); cap.pack_start(im, True, True, 0)
            except Exception:
                cap.add(Gtk.Label(label="Fn"))
            box.pack_start(cap, False, False, 0)
        else:
            cap = Gtk.Label(label=c); cap.set_justify(Gtk.Justification.CENTER); cap.get_style_context().add_class("keycap"); box.pack_start(cap, False, False, 0)
    return box

def build_shortcut_category_page(title, cats, allow_add=False):
    _init_css()
    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    root.set_margin_top(20); root.set_margin_bottom(20); root.set_margin_start(24); root.set_margin_end(24)
    st = {"items": load_shortcuts(), "rec_id": None}

    hdr = Gtk.Box(spacing=10)
    ttl = Gtk.Label(label=tr(title), xalign=0); ttl.get_style_context().add_class("page-title")
    hdr.pack_start(ttl, True, True, 0)
    if allow_add:
        add_b = Gtk.Button(label=tr("+ Добавить")); add_b.get_style_context().add_class("seg-active")
        hdr.pack_end(add_b, False, False, 0)
    rst_b = Gtk.Button(label=tr("Сброс")); rst_b.get_style_context().add_class("seg-btn")
    hdr.pack_end(rst_b, False, False, 0); root.pack_start(hdr, False, False, 0)

    cards_host = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    root.pack_start(cards_host, False, False, 0)

    def apply_acc(item, acc):
        conflict = next((x for x in st["items"] if x["id"] != item["id"] and x.get("enabled") and x.get("accel") == acc), None)
        if conflict:
            dlg = Gtk.MessageDialog(transient_for=root.get_toplevel(), flags=0, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO, text=f"Клавиши уже заняты: «{conflict['name']}»")
            dlg.format_secondary_text("Освободить это сочетание и назначить сюда?")
            if dlg.run() != Gtk.ResponseType.YES:
                dlg.destroy(); return
            dlg.destroy(); conflict["accel"] = ""
        item["accel"] = acc; item["enabled"] = True; st["rec_id"] = None
        save_shortcuts(st["items"]); render()

    def on_key(ev, item):
        if st["rec_id"] != item["id"]: return False
        kv = normalize_keyval(ev)
        if kv in (Gdk.KEY_Shift_L, Gdk.KEY_Shift_R, Gdk.KEY_Control_L, Gdk.KEY_Control_R, Gdk.KEY_Alt_L, Gdk.KEY_Alt_R, Gdk.KEY_Super_L, Gdk.KEY_Super_R): return True
        if kv == Gdk.KEY_Escape: st["rec_id"] = None; render(); return True
        if kv == Gdk.KEY_BackSpace: item["accel"] = ""; st["rec_id"] = None; save_shortcuts(st["items"]); render(); return True
        acc = Gtk.accelerator_name(kv, ev.state & Gtk.accelerator_get_default_mod_mask())
        if acc: apply_acc(item, acc)
        return True

    SEC_NAMES = {"audio": "Звук и плеер", "display": "Экран и подсветка"}
    def render():
        st["items"] = load_shortcuts()
        for ch in cards_host.get_children(): cards_host.remove(ch)
        groups = [c for c in cats if c in SEC_NAMES] if any(c in SEC_NAMES for c in cats) else [None]
        for grp in groups:
            vis = [x for x in st["items"] if (x.get("cat") == grp if grp else x.get("cat") in cats)]
            if not vis: continue
            sec_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            if grp:
                sh = Gtk.Label(label=tr(SEC_NAMES[grp]), xalign=0); sh.get_style_context().add_class("row-title")
                sh.set_margin_start(4); sec_box.pack_start(sh, False, False, 0)
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0); card.get_style_context().add_class("grp-card")
            for idx, it in enumerate(vis):
                if idx > 0:
                    sp = Gtk.Box(); sp.get_style_context().add_class("grp-sep"); card.pack_start(sp, False, False, 0)
                r = Gtk.Box(spacing=10); r.get_style_context().add_class("grp-row")
                ico = Gtk.Image.new_from_icon_name(it.get("icon", "preferences-desktop-keyboard-symbolic"), Gtk.IconSize.MENU)
                ico.set_opacity(0.8); r.pack_start(ico, False, False, 2)
                vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
                t = Gtk.Label(label=tr(it["name"]), xalign=0); t.get_style_context().add_class("row-title")
                unsup = bool(it.get("unsupported", False))
                d = Gtk.Label(label=(tr("Не поддерживается выбранной программой") if unsup else tr(it.get("desc") or it["action"])), xalign=0); d.get_style_context().add_class("row-desc")
                if unsup: r.get_style_context().add_class("wm-locked"); r.set_sensitive(False)
                vb.pack_start(t, False, False, 0); vb.pack_start(d, False, False, 0)
                r.pack_start(vb, True, True, 0)
                rec = (st["rec_id"] == it["id"])
                btn = Gtk.Button(); btn.get_style_context().add_class("key-rec" if rec else "key-btn")
                btn.add(_make_caps(it.get("accel", ""), rec))
                btn.connect("clicked", lambda *_, iid=it["id"]: (st.update(rec_id=None if st["rec_id"] == iid else iid), render()))
                btn.connect("key-press-event", lambda _, ev, item=it: on_key(ev, item))
                r.pack_end(btn, False, False, 0)
                if str(it.get("id", "")).startswith("usr_"):
                    del_b = Gtk.Button(label="✕"); del_b.get_style_context().add_class("seg-btn")
                    del_b.connect("clicked", lambda *_, item=it: (st["items"].remove(item), save_shortcuts(st["items"]), render()))
                    r.pack_end(del_b, False, False, 0)
                card.pack_start(r, False, False, 0)
                if rec: btn.grab_focus()
            sec_box.pack_start(card, False, False, 0)
            cards_host.pack_start(sec_box, False, False, 0)
        cards_host.show_all()

    def on_reset(_):
        def_map = {x["id"]: dict(x) for x in DEFAULTS}
        st["items"] = [def_map[x["id"]] if (x.get("cat") in cats and x["id"] in def_map) else x for x in st["items"] if not (x.get("cat") in cats and str(x.get("id", "")).startswith("usr_"))]
        st["rec_id"] = None; save_shortcuts(st["items"]); render()

    if allow_add:
        def on_add(_):
            dlg = Gtk.Dialog(title="Добавить программу или команду", transient_for=root.get_toplevel(), flags=Gtk.DialogFlags.MODAL)
            dlg.add_buttons("Отмена", Gtk.ResponseType.CANCEL, "Добавить", Gtk.ResponseType.OK)
            box = dlg.get_content_area(); box.set_spacing(8); box.set_margin_top(12); box.set_margin_bottom(12); box.set_margin_start(14); box.set_margin_end(14)
            app_cb = Gtk.ComboBoxText(); app_cb.append("", "— Выбрать установленную программу —")
            apps = list_installed_apps()
            for idx, (aname, _) in enumerate(apps): app_cb.append(str(idx), aname)
            app_cb.set_active(0)
            e_name = Gtk.Entry(); e_name.set_placeholder_text("Название (например: Браузер)")
            e_cmd = Gtk.Entry(); e_cmd.set_placeholder_text("Команда запуска (например: firefox)")
            app_cb.connect("changed", lambda w: (e_name.set_text(apps[int(w.get_active_id())][0]), e_cmd.set_text(apps[int(w.get_active_id())][1])) if w.get_active_id() else None)
            box.pack_start(app_cb, False, False, 0); box.pack_start(e_name, False, False, 0); box.pack_start(e_cmd, False, False, 0); dlg.show_all()
            if dlg.run() == Gtk.ResponseType.OK and e_name.get_text().strip() and e_cmd.get_text().strip():
                nid = "usr_" + uuid.uuid4().hex[:6]
                st["items"].insert(0, {"id": nid, "cat": "apps", "icon": "application-x-executable-symbolic", "name": e_name.get_text().strip(), "desc": e_cmd.get_text().strip(), "accel": "", "channel": "commands", "action": e_cmd.get_text().strip(), "enabled": True})
                st["rec_id"] = nid; save_shortcuts(st["items"]); render()
            dlg.destroy()
        add_b.connect("clicked", on_add)

    if "shots" in cats:
        sep = Gtk.Box(); sep.get_style_context().add_class("grp-sep"); root.pack_start(sep, False, False, 0)
        f_card = Gtk.Box(spacing=10); f_card.get_style_context().add_class("grp-card")
        f_row = Gtk.Box(spacing=10); f_row.get_style_context().add_class("grp-row")
        f_ico = Gtk.Image.new_from_icon_name("camera-photo-symbolic", Gtk.IconSize.MENU); f_ico.set_opacity(0.8)
        f_lbl = Gtk.Label(label="", xalign=0); f_lbl.get_style_context().add_class("row-desc")
        f_btn = Gtk.Button(label=tr("Узнать информацию  ↗")); f_btn.get_style_context().add_class("seg-btn")
        f_row.pack_start(f_ico, False, False, 2); f_row.pack_start(f_lbl, True, True, 0); f_row.pack_end(f_btn, False, False, 0)
        f_card.pack_start(f_row, True, True, 0); root.pack_start(f_card, False, False, 0)

        def sync_shot_footer():
            aid = load_default_apps().get("screenshot", "screenos")
            avail = {x[0]: x[1] for x in get_installed_role_apps("screenshot")}
            f_lbl.set_text(f"{tr('Используется для снимков экрана:')} {avail.get(aid, aid)}")

        def on_shot_info(_):
            aid = load_default_apps().get("screenshot", "screenos")
            cat = get_full_apps_catalog()
            found = next((x for x in cat if aid in x["id"].lower() or aid in x["pkg"].lower() or aid in x["path"].lower()), None)
            if not found:
                avail = {x[0]: x[1] for x in get_installed_role_apps("screenshot")}
                found = {"name": avail.get(aid, aid), "desc": "Утилита захвата снимков экрана", "icon": "camera-photo-symbolic", "source": "Системная утилита", "ver": "—", "installed": "—", "updated": "—", "path": aid, "removable": False}
            show_app_info_dialog(root.get_toplevel(), found)

        f_btn.connect("clicked", on_shot_info)
        root.connect("map", lambda *_: sync_shot_footer())
        sync_shot_footer()

    rst_b.connect("clicked", on_reset); root.connect("map", lambda *_: render()); render()
    return root

def build_input_page():
    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    root.set_margin_top(20); root.set_margin_bottom(20); root.set_margin_start(24); root.set_margin_end(24)
    lays, opt = get_layout_cfg(); st = {"lays": lays, "opt": opt}

    hdr = Gtk.Box(spacing=10)
    ttl = Gtk.Label(label=tr("Ввод и раскладки"), xalign=0); ttl.get_style_context().add_class("page-title")
    hdr.pack_start(ttl, True, True, 0)
    add_b = Gtk.Button(label=tr("+ Язык")); add_b.get_style_context().add_class("seg-active")
    hdr.pack_end(add_b, False, False, 0); root.pack_start(hdr, False, False, 0)

    l_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0); l_card.get_style_context().add_class("grp-card")
    l_rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0); l_card.pack_start(l_rows, False, False, 0)
    root.pack_start(l_card, False, False, 0)

    def render_in():
        for ch in l_rows.get_children(): l_rows.remove(ch)
        names = dict(AVAILABLE_LAYOUTS)
        for idx, code in enumerate(st["lays"]):
            if idx > 0:
                s = Gtk.Box(); s.get_style_context().add_class("grp-sep"); l_rows.pack_start(s, False, False, 0)
            r = Gtk.Box(spacing=10); r.get_style_context().add_class("grp-row")
            lbl = Gtk.Label(label=f"{tr(names.get(code, code.upper()))}" + (tr(" — основная") if idx == 0 else ""), xalign=0)
            lbl.get_style_context().add_class("row-title"); r.pack_start(lbl, True, True, 0)
            if idx > 0:
                up = Gtk.Button(label="↑"); up.get_style_context().add_class("seg-btn")
                up.connect("clicked", lambda *_, i=idx: (st["lays"].insert(0, st["lays"].pop(i)), set_layout_cfg(st["lays"], st["opt"]), render_in()))
                r.pack_end(up, False, False, 0)
            if len(st["lays"]) > 1:
                rm = Gtk.Button(label="✕"); rm.get_style_context().add_class("seg-btn")
                rm.connect("clicked", lambda *_, i=idx: (st["lays"].pop(i), set_layout_cfg(st["lays"], st["opt"]), render_in()))
                r.pack_end(rm, False, False, 0)
            l_rows.pack_start(r, False, False, 0)
        s = Gtk.Box(); s.get_style_context().add_class("grp-sep"); l_rows.pack_start(s, False, False, 0)
        r_sw = Gtk.Box(spacing=10); r_sw.get_style_context().add_class("grp-row")
        r_sw.pack_start(Gtk.Label(label=tr("Клавиша переключения раскладки"), xalign=0), True, True, 0)
        cb = Gtk.ComboBoxText()
        for oid, oname in TOGGLE_OPTS: cb.append(oid, oname)
        cb.set_active_id(st["opt"])
        cb.connect("changed", lambda w: (st.update(opt=w.get_active_id() or ""), set_layout_cfg(st["lays"], st["opt"])))
        r_sw.pack_end(cb, False, False, 0); l_rows.pack_start(r_sw, False, False, 0); l_rows.show_all()

    def on_add_lang(_):
        dlg = Gtk.Dialog(title="Добавить язык ввода", transient_for=root.get_toplevel(), flags=Gtk.DialogFlags.MODAL)
        dlg.add_buttons("Отмена", Gtk.ResponseType.CANCEL, "Добавить", Gtk.ResponseType.OK)
        box = dlg.get_content_area(); box.set_margin_top(12); box.set_margin_bottom(12); box.set_margin_start(14); box.set_margin_end(14)
        l_cb = Gtk.ComboBoxText()
        for code, lname in AVAILABLE_LAYOUTS:
            if code not in st["lays"]: l_cb.append(code, lname)
        l_cb.set_active(0); box.pack_start(l_cb, False, False, 0); dlg.show_all()
        if dlg.run() == Gtk.ResponseType.OK and l_cb.get_active_id():
            st["lays"].append(l_cb.get_active_id()); set_layout_cfg(st["lays"], st["opt"]); render_in()
        dlg.destroy()

    delay_v, rate_v = get_repeat_cfg()
    rep = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0); rep.get_style_context().add_class("grp-card")
    b1 = Gtk.Box(spacing=8); b1.get_style_context().add_class("grp-row")
    b1.pack_start(Gtk.Label(label=tr("Скорость повтора клавиш"), xalign=0), True, True, 0)
    sc_r = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 10, 60, 2); sc_r.set_size_request(160, -1); sc_r.set_draw_value(False); sc_r.set_value(rate_v)
    b1.pack_end(sc_r, False, False, 0); rep.pack_start(b1, False, False, 0)
    b2 = Gtk.Box(spacing=8); b2.get_style_context().add_class("grp-row")
    b2.pack_start(Gtk.Label(label=tr("Задержка до начала повтора"), xalign=0), True, True, 0)
    sc_d = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 150, 800, 25); sc_d.set_size_request(160, -1); sc_d.set_draw_value(False); sc_d.set_value(delay_v)
    b2.pack_end(sc_d, False, False, 0); rep.pack_start(b2, False, False, 0)
    test_e = Gtk.Entry(); test_e.set_placeholder_text(tr("Зажмите любую клавишу здесь, чтобы проверить скорость повтора…"))
    test_e.set_margin_start(12); test_e.set_margin_end(12); test_e.set_margin_bottom(10)
    rep.pack_start(test_e, False, False, 0)
    sc_r.connect("value-changed", lambda *_: set_repeat_cfg(sc_d.get_value(), sc_r.get_value()))
    sc_d.connect("value-changed", lambda *_: set_repeat_cfg(sc_d.get_value(), sc_r.get_value()))
    root.pack_start(rep, False, False, 0)
    note = Gtk.Label(label=tr("Раскладка меняет язык ввода текста. Интерфейс SPORE OS официально переведён на русский и английский языки."), xalign=0)
    note.set_line_wrap(True); note.get_style_context().add_class("row-desc"); root.pack_start(note, False, False, 0)

    add_b.connect("clicked", on_add_lang); render_in()
    return root
