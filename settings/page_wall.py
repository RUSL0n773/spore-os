#!/usr/bin/env python3
import os, math, subprocess, gi, cairo
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GdkPixbuf
from settings_core import get_wall_cfg, save_wall_cfg, set_wallpaper_now
from page_bar import make_group, make_row
from bar_core import get_current_wallpaper, get_theme
import sys as _sys; _sys.path.insert(0, "/opt/spore") if "/opt/spore" not in _sys.path else None; from spore_i18n import tr, apply_system_locale; apply_system_locale()

OFFICIAL_WALLS = [
    ("/opt/spore/wallpapers/wallpaper.svg", "SPORE OS"),
    ("/opt/spore/wallpapers/official/06-dunes.jpg", tr("Пустыня")),
    ("/opt/spore/wallpapers/official/07-alpine.jpg", tr("Горный пик")),
    ("/opt/spore/wallpapers/official/08-forest.jpg", tr("Лесная тропа")),
    ("/opt/spore/wallpapers/official/09-ocean.jpg", tr("Океан")),
    ("/opt/spore/wallpapers/official/10-meadow.jpg", tr("Весенний луг")),
    ("/opt/spore/wallpapers/official/11-horizon.jpg", tr("Горизонт")),
    ("/opt/spore/wallpapers/official/12-serenity.jpg", tr("Безмятежность")),
    ("/opt/spore/wallpapers/official/13-twilight.jpg", tr("Сумерки")),
]

DYN_PRESETS = [
    ("spore_dn", tr("SPORE День / Ночь"), OFFICIAL_WALLS[1][0], OFFICIAL_WALLS[0][0]),
    ("sky_dn", tr("Океан / Космос"), OFFICIAL_WALLS[2][0], OFFICIAL_WALLS[3][0]),
    ("sun_dn", tr("Янтарь / Графит"), OFFICIAL_WALLS[4][0], OFFICIAL_WALLS[0][0]),
]

_COVER_CACHE = {}
def _get_cover(path, tw, th):
    key = (path, tw, th)
    if key not in _COVER_CACHE and path and os.path.exists(path):
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file(path)
            sw, sh = pb.get_width(), pb.get_height()
            sc = max(tw / float(sw), th / float(sh))
            nw, nh = max(tw, int(round(sw * sc))), max(th, int(round(sh * sc)))
            s = pb.scale_simple(nw, nh, GdkPixbuf.InterpType.BILINEAR)
            _COVER_CACHE[key] = s.new_subpixbuf(max(0, (nw - tw)//2), max(0, (nh - th)//2), tw, th)
        except Exception: _COVER_CACHE[key] = None
    return _COVER_CACHE.get(key)

def _rrect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x+w-r, y+r, r, -math.pi/2, 0); cr.arc(x+w-r, y+h-r, r, 0, math.pi/2)
    cr.arc(x+r, y+h-r, r, math.pi/2, math.pi); cr.arc(x+r, y+r, r, math.pi, 3*math.pi/2)
    cr.close_path()

def _clean_user_data(wcfg):
    raw_u = wcfg.get("user_walls", [])
    val_u = [p for p in raw_u if isinstance(p, str) and os.path.exists(p)]
    raw_d = wcfg.get("user_dyn_walls", [])
    val_d = [d for d in raw_d if isinstance(d, dict) and os.path.exists(d.get("day", "")) and os.path.exists(d.get("night", ""))]
    if len(val_u) != len(raw_u) or len(val_d) != len(raw_d):
        wcfg["user_walls"] = val_u; wcfg["user_dyn_walls"] = val_d; save_wall_cfg(wcfg)
    return val_u, val_d

def build_wall_page():
    wcfg = get_wall_cfg(); user_list, user_dyn = _clean_user_data(wcfg)
    cur_wall = get_current_wallpaper() or OFFICIAL_WALLS[0][0]
    saved = {
        "static_path": cur_wall, "enabled": bool(wcfg.get("enabled", False)),
        "day_time": wcfg.get("day_time", "08:00"), "day_path": wcfg.get("day_path", OFFICIAL_WALLS[1][0]),
        "night_time": wcfg.get("night_time", "20:00"), "night_path": wcfg.get("night_path", OFFICIAL_WALLS[0][0]),
    }
    draft = dict(saved); ui_st = {"lock": False, "cat": "all", "merge_open": False}
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    box.set_margin_top(24); box.set_margin_bottom(24); box.set_margin_start(32); box.set_margin_end(32)
    hdr = Gtk.Label(label=tr("Обои")); hdr.set_xalign(0.0); hdr.get_style_context().add_class("page-title")
    box.pack_start(hdr, False, False, 0)

    def _accent_rgb():
        ah = get_theme()["accent"].lstrip("#")
        return tuple(int(ah[i:i+2], 16)/255.0 for i in (0, 2, 4)) if len(ah) == 6 else (0.4, 0.7, 0.5)

    top_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18); top_card.get_style_context().add_class("prev-outer")
    MON_W, MON_H = 156, 94
    mon_da = Gtk.DrawingArea(); mon_da.set_size_request(MON_W, MON_H)
    def _draw_mon(w, cr):
        cr.set_antialias(cairo.ANTIALIAS_BEST); _rrect(cr, 0, 0, MON_W, MON_H, 7); cr.clip()
        if draft["enabled"]:
            pb1 = _get_cover(draft["day_path"], MON_W, MON_H)
            if pb1: Gdk.cairo_set_source_pixbuf(cr, pb1, 0, 0); cr.paint()
            cr.save(); cr.rectangle(MON_W/2.0, 0, MON_W/2.0, MON_H); cr.clip()
            pb2 = _get_cover(draft["night_path"], MON_W, MON_H)
            if pb2: Gdk.cairo_set_source_pixbuf(cr, pb2, 0, 0); cr.paint()
            cr.restore(); cr.set_source_rgba(1, 1, 1, 0.25); cr.rectangle(MON_W/2.0-0.5, 0, 1, MON_H); cr.fill()
        else:
            pb = _get_cover(draft["static_path"], MON_W, MON_H)
            if pb: Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0); cr.paint()
            else: cr.set_source_rgb(0.09, 0.10, 0.12); cr.rectangle(0, 0, MON_W, MON_H); cr.fill()
        cr.set_source_rgba(0.04, 0.05, 0.07, 0.75); cr.rectangle(0, 0, MON_W, 13); cr.fill(); cr.reset_clip()
        _rrect(cr, 1, 1, MON_W-2, MON_H-2, 7); cr.set_source_rgba(1, 1, 1, 0.22); cr.set_line_width(1.5); cr.stroke()
    mon_da.connect("draw", _draw_mon); top_card.pack_start(mon_da, False, False, 0)

    info_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); info_col.set_valign(Gtk.Align.CENTER)
    sel_title = Gtk.Label(label="SPORE OS"); sel_title.set_xalign(0.0); sel_title.get_style_context().add_class("row-title")
    sel_sub = Gtk.Label(label=tr("Статичные обои • 24/7")); sel_sub.set_xalign(0.0); sel_sub.get_style_context().add_class("row-desc")
    info_col.pack_start(sel_title, False, False, 0); info_col.pack_start(sel_sub, False, False, 0)
    top_card.pack_start(info_col, True, True, 0); box.pack_start(top_card, False, False, 0)

    cat_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6); cat_bar.get_style_context().add_class("seg-wrap")
    cat_btns = {}
    for cid, cname in [("all", tr("Все обои")), ("dyn", tr("Динамические")), ("off", "SPORE OS"), ("usr", tr("Мои обои"))]:
        b = Gtk.Button(label=cname); b.get_style_context().add_class("seg-btn")
        def _on_cat_click(w, k=cid):
            if ui_st["lock"]: return
            ui_st["cat"] = k
            if k != "usr": ui_st["merge_open"] = False
            if k == "dyn" and not draft["enabled"]:
                dp, np = DYN_PRESETS[0][2], DYN_PRESETS[0][3]
                draft.update({"enabled": True, "day_path": dp, "night_path": np})
            elif k == "off":
                off_paths = [x[0] for x in OFFICIAL_WALLS]
                if draft["enabled"] or draft["static_path"] not in off_paths:
                    draft.update({"enabled": False, "static_path": off_paths[0]})
            elif k == "usr":
                if user_list and (draft["enabled"] or draft["static_path"] not in user_list):
                    draft.update({"enabled": False, "static_path": user_list[0]})
                elif not user_list and user_dyn:
                    d0 = user_dyn[0]
                    draft.update({"enabled": True, "day_path": d0["day"], "night_path": d0["night"]})
            sync_ui()
        b = Gtk.Button(label=cname); b.get_style_context().add_class("seg-btn")
        b.connect("clicked", _on_cat_click)
        cat_btns[cid] = b; cat_bar.pack_start(b, True, True, 0)
    box.pack_start(cat_bar, False, False, 0)

    right_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); right_card.get_style_context().add_class("grp-card")
    gal_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    gal_box.set_margin_top(14); gal_box.set_margin_bottom(14); gal_box.set_margin_start(14); gal_box.set_margin_end(14)
    right_card.pack_start(gal_box, True, True, 0); box.pack_start(right_card, False, False, 0)

    # Панель действий — видна ТОЛЬКО в разделе «Мои обои»
    pm_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    add_b = Gtk.Button(label=tr("+ Добавить обои")); add_b.get_style_context().add_class("seg-btn"); add_b.get_style_context().add_class("tray-mini")
    dyn_new_b = Gtk.Button(label=tr("◐ Создать динамические")); dyn_new_b.get_style_context().add_class("seg-btn"); dyn_new_b.get_style_context().add_class("tray-mini")
    del_b = Gtk.Button(label=tr("− Удалить выбранные")); del_b.get_style_context().add_class("seg-btn"); del_b.get_style_context().add_class("tray-mini")
    pm_bar.pack_start(add_b, False, False, 0); pm_bar.pack_start(dyn_new_b, False, False, 0); pm_bar.pack_start(del_b, False, False, 0)
    
    # Выезжающая линия скрещивания 2 изображений
    flt_s = Gtk.FileFilter(); flt_s.set_name("Изображения"); flt_s.add_mime_type("image/*")
    merge_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    m_line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    m_line.get_style_context().add_class("grp-row")
    m_d_fb = Gtk.FileChooserButton(title="1-е изображение (День)", action=Gtk.FileChooserAction.OPEN); m_d_fb.add_filter(flt_s)
    m_n_fb = Gtk.FileChooserButton(title="2-е изображение (Ночь)", action=Gtk.FileChooserAction.OPEN); m_n_fb.add_filter(flt_s)
    m_save_b = Gtk.Button(label="Скрестить и добавить"); m_save_b.get_style_context().add_class("seg-btn"); m_save_b.get_style_context().add_class("seg-active")
    m_line.pack_start(Gtk.Label(label="День:"), False, False, 0); m_line.pack_start(m_d_fb, True, True, 0)
    m_line.pack_start(Gtk.Label(label="Ночь:"), False, False, 0); m_line.pack_start(m_n_fb, True, True, 0)
    m_line.pack_start(m_save_b, False, False, 0)
    m_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); m_card.get_style_context().add_class("grp-card"); m_card.pack_start(m_line, False, False, 0)
    merge_box.pack_start(m_card, False, False, 0)
    
    CARD_W, CARD_H = 126, 74
    def _make_thumb(path, title, selected, on_click, path2=None):
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); wrap.set_halign(Gtk.Align.START)
        eb = Gtk.EventBox(); eb.set_visible_window(True); eb.set_size_request(CARD_W, CARD_H); eb.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        eb.connect("button-press-event", lambda w, ev: (on_click(), True)[1] if ev.button == 1 else False)
        da = Gtk.DrawingArea(); da.set_size_request(CARD_W, CARD_H)
        def _draw_t(w, cr, p=path, p2=path2, sel=selected):
            cr.set_antialias(cairo.ANTIALIAS_BEST); _rrect(cr, 0, 0, CARD_W, CARD_H, 6); cr.clip()
            pb = _get_cover(p, CARD_W, CARD_H)
            if pb: Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0); cr.paint()
            else: cr.set_source_rgb(0.11, 0.12, 0.15); cr.rectangle(0, 0, CARD_W, CARD_H); cr.fill()
            if p2:
                cr.save(); cr.rectangle(CARD_W/2.0, 0, CARD_W/2.0, CARD_H); cr.clip()
                pb2 = _get_cover(p2, CARD_W, CARD_H)
                if pb2: Gdk.cairo_set_source_pixbuf(cr, pb2, 0, 0); cr.paint()
                cr.restore(); cr.set_source_rgba(1, 1, 1, 0.25); cr.rectangle(CARD_W/2.0-0.5, 0, 1, CARD_H); cr.fill()
            cr.reset_clip(); _rrect(cr, 1, 1, CARD_W-2, CARD_H-2, 6)
            cr.set_source_rgb(*_accent_rgb()) if sel else cr.set_source_rgba(1, 1, 1, 0.14)
            cr.set_line_width(2.5 if sel else 1.0); cr.stroke()
        da.connect("draw", _draw_t); eb.add(da)
        lbl = Gtk.Label(label=title); lbl.set_size_request(CARD_W, -1); lbl.set_ellipsize(3); lbl.set_max_width_chars(14); lbl.set_xalign(0.5); lbl.get_style_context().add_class("row-desc")
        wrap.pack_start(eb, False, False, 0); wrap.pack_start(lbl, False, False, 0); return wrap

    def _add_sec(title, items):
        if not items: return
        sl = Gtk.Label(label=title); sl.set_xalign(0.0); sl.get_style_context().add_class("row-title"); gal_box.pack_start(sl, False, False, 0)
        fl = Gtk.FlowBox(); fl.set_selection_mode(Gtk.SelectionMode.NONE); fl.set_homogeneous(False); fl.set_column_spacing(10); fl.set_row_spacing(10)
        for w in items: fl.add(w)
        gal_box.pack_start(fl, False, False, 0)

    d_ent = Gtk.Entry(); d_ent.set_width_chars(6)
    n_ent = Gtk.Entry(); n_ent.set_width_chars(6)
    sched_grp = make_group([
        make_row(tr("Начало дневного режима"), tr("Время переключения на светлое изображение (ЧЧ:ММ)"), d_ent),
        make_row(tr("Начало ночного режима"), tr("Время переключения на тёмное изображение (ЧЧ:ММ)"), n_ent),
    ])
    box.pack_start(sched_grp, False, False, 0)

    def _on_add(*a):
        dlg = Gtk.FileChooserDialog(title="Добавить обои", action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_OPEN, Gtk.ResponseType.OK); dlg.add_filter(flt_s); dlg.set_current_folder(os.path.expanduser("~/Загрузки"))
        if dlg.run() == Gtk.ResponseType.OK:
            fn = dlg.get_filename()
            if fn and os.path.exists(fn):
                if fn not in user_list: user_list.append(fn); wcfg["user_walls"] = user_list; save_wall_cfg(wcfg)
                draft.update({"static_path": fn, "enabled": False})
        dlg.destroy(); sync_ui()

    def _on_merge_save(*a):
        dp, np = m_d_fb.get_filename(), m_n_fb.get_filename()
        if dp and np and os.path.exists(dp) and os.path.exists(np):
            nm = f"{os.path.splitext(os.path.basename(dp))[0][:8]} / {os.path.splitext(os.path.basename(np))[0][:8]}"
            user_dyn.append({"name": nm, "day": dp, "night": np})
            wcfg["user_dyn_walls"] = user_dyn; save_wall_cfg(wcfg)
            draft.update({"enabled": True, "day_path": dp, "night_path": np})
            ui_st["merge_open"] = False; sync_ui()

    def _on_del(*a):
        dlg = Gtk.MessageDialog(transient_for=box.get_toplevel(), flags=0, message_type=Gtk.MessageType.QUESTION,
                                buttons=Gtk.ButtonsType.NONE, text="Удалить выбранные обои?")
        dlg.format_secondary_text("Обои будут убраны из списка «Мои обои».")
        dlg.add_buttons(tr("Отмена"), Gtk.ResponseType.CANCEL, "Удалить", Gtk.ResponseType.OK)
        res = dlg.run(); dlg.destroy()
        if res != Gtk.ResponseType.OK: return
        if not draft["enabled"] and draft["static_path"] in user_list:
            user_list.remove(draft["static_path"]); wcfg["user_walls"] = user_list; save_wall_cfg(wcfg)
            draft["static_path"] = user_list[0] if user_list else OFFICIAL_WALLS[0][0]; sync_ui()
        elif draft["enabled"]:
            rem = [d for d in user_dyn if d["day"] == draft["day_path"] and d["night"] == draft["night_path"]]
            if rem:
                for d in rem: user_dyn.remove(d)
                wcfg["user_dyn_walls"] = user_dyn; save_wall_cfg(wcfg)
                draft.update({"enabled": False, "static_path": user_list[0] if user_list else OFFICIAL_WALLS[0][0]}); sync_ui()

    b = Gtk.Button(label=cname); b.get_style_context().add_class("seg-btn")
    add_b.connect("clicked", _on_add)
    b = Gtk.Button(label=cname); b.get_style_context().add_class("seg-btn")
    dyn_new_b.connect("clicked", lambda *a: (ui_st.update({"merge_open": not ui_st["merge_open"]}), sync_ui()))
    b = Gtk.Button(label=cname); b.get_style_context().add_class("seg-btn")
    m_save_b.connect("clicked", _on_merge_save)
    b = Gtk.Button(label=cname); b.get_style_context().add_class("seg-btn")
    del_b.connect("clicked", _on_del)

    def render_right():
        for c in gal_box.get_children(): gal_box.remove(c)
        user_list[:], user_dyn[:] = _clean_user_data(wcfg)
        cat = ui_st["cat"]
        if cat in ("all", "off"):
            _add_sec(tr("Официальные обои SPORE OS"), [_make_thumb(p, t, not draft["enabled"] and draft["static_path"]==p, lambda path=p: (draft.update({"enabled": False, "static_path": path}), sync_ui())) for p, t in OFFICIAL_WALLS if os.path.exists(p)])
        if cat in ("all", "usr"):
            items = [_make_thumb(p, os.path.basename(p), not draft["enabled"] and draft["static_path"]==p, lambda path=p: (draft.update({"enabled": False, "static_path": path}), sync_ui())) for p in user_list]
            items += [_make_thumb(d["day"], d["name"], draft["enabled"] and draft["day_path"]==d["day"] and draft["night_path"]==d["night"], lambda dy=d["day"], nt=d["night"]: (draft.update({"enabled": True, "day_path": dy, "night_path": nt}), sync_ui()), path2=d["night"]) for d in user_dyn]
            if not items and cat == "usr":
                h = Gtk.Label(label="Нажмите «+ Добавить обои» или «◐ Создать динамические» ниже"); h.set_xalign(0.0); h.get_style_context().add_class("row-desc"); gal_box.pack_start(h, False, False, 0)
            else: _add_sec(tr("Мои обои"), items)
        if cat in ("all", "dyn"):
            items = [_make_thumb(dp, t, draft["enabled"] and draft["day_path"]==dp and draft["night_path"]==np, lambda d=dp, n=np: (draft.update({"enabled": True, "day_path": d, "night_path": n}), sync_ui()), path2=np) for _, t, dp, np in DYN_PRESETS]
            items += [_make_thumb(d["day"], d["name"], draft["enabled"] and draft["day_path"]==d["day"] and draft["night_path"]==d["night"], lambda dy=d["day"], nt=d["night"]: (draft.update({"enabled": True, "day_path": dy, "night_path": nt}), sync_ui()), path2=d["night"]) for d in user_dyn]
            _add_sec(tr("Динамические обои"), items)
        if cat == "usr":
            if pm_bar.get_parent(): pm_bar.get_parent().remove(pm_bar)
            gal_box.pack_start(pm_bar, False, False, 0)
            if ui_st["merge_open"]:
                if merge_box.get_parent(): merge_box.get_parent().remove(merge_box)
                gal_box.pack_start(merge_box, False, False, 0)
        gal_box.show_all()

    def sync_ui():
        ui_st["lock"] = True
        try:
            mon_da.queue_draw(); en = bool(draft["enabled"]); cat = ui_st["cat"]
            sel_title.set_text(tr("Динамическая смена") if en else dict(OFFICIAL_WALLS).get(draft["static_path"], os.path.basename(draft["static_path"])))
            sel_sub.set_text(f"День ({draft['day_time']}) • Ночь ({draft['night_time']})" if en else tr("Статичные обои • 24/7"))
            for ck, cb in cat_btns.items():
                sc = cb.get_style_context()
                sc.add_class("seg-active") if ck == cat else sc.remove_class("seg-active")

            can_del = (not en and draft["static_path"] in user_list) or (en and any(d["day"] == draft["day_path"] and d["night"] == draft["night_path"] for d in user_dyn))
            del_b.set_sensitive(can_del)

            render_right()
            sched_grp.set_visible(en); d_ent.set_text(draft["day_time"]); n_ent.set_text(draft["night_time"])
            dirty = (draft != saved); rst.set_sensitive(dirty); rsc = rst.get_style_context(); rsc.remove_class("wm-locked") if dirty else rsc.add_class("wm-locked"); app.set_sensitive(dirty); asc = app.get_style_context(); asc.remove_class("wm-locked") if dirty else asc.add_class("wm-locked")
        finally: ui_st["lock"] = False

    d_ent.connect("changed", lambda e: (draft.update({"day_time": e.get_text().strip()}), sync_ui()) if not ui_st["lock"] else None)
    n_ent.connect("changed", lambda e: (draft.update({"night_time": e.get_text().strip()}), sync_ui()) if not ui_st["lock"] else None)

    act = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10); act.set_halign(Gtk.Align.END)
    rst = Gtk.Button(label=tr("Сбросить")); rst.get_style_context().add_class("seg-btn"); rst.connect("clicked", lambda *a: (draft.clear(), draft.update(saved), sync_ui()))
    app = Gtk.Button(label=tr("Применить")); app.get_style_context().add_class("seg-btn"); app.get_style_context().add_class("seg-active")
    def on_apply(*a):
        saved.clear(); saved.update(draft)
        wcfg.update({"enabled": saved["enabled"], "day_time": saved["day_time"], "day_path": saved["day_path"], "night_time": saved["night_time"], "night_path": saved["night_path"], "user_walls": user_list, "user_dyn_walls": user_dyn})
        save_wall_cfg(wcfg)
        if saved["enabled"]:
            import datetime
            now_s = datetime.datetime.now().strftime("%H:%M")
            dt, nt = saved["day_time"], saved["night_time"]
            is_day = (dt <= now_s < nt) if dt <= nt else (now_s >= dt or now_s < nt)
            set_wallpaper_now(saved["day_path"] if is_day else saved["night_path"])
            if subprocess.run(["pgrep", "-f", "[w]all_scheduler.py"], stdout=subprocess.DEVNULL).returncode != 0:
                subprocess.Popen(
                    ["python3", "/opt/spore/settings/wall_scheduler.py"],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    start_new_session=True, close_fds=True
                )
        else:
            subprocess.run(["pkill", "-f", "[w]all_scheduler.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            set_wallpaper_now(saved["static_path"])
        sync_ui()
    app.connect("clicked", on_apply); act.pack_start(rst, False, False, 0); act.pack_start(app, False, False, 0); box.pack_start(act, False, False, 0)
    sync_ui(); return box
