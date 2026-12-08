#!/usr/bin/env python3
import os, json, subprocess, time, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib
from bar_core import get_theme, BASE, ICONS, load_pixbuf
import sys as _sys; _sys.path.insert(0, "/opt/spore") if "/opt/spore" not in _sys.path else None; from spore_i18n import tr, apply_system_locale; apply_system_locale()

SCRIPTS = os.path.join(BASE, "scripts")
_active_pop = [None, ""]

def sh(cmd):
    try: return subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL).decode().strip()
    except Exception: return ""

def close_active_popup():
    if _active_pop[0]:
        try: _active_pop[0].destroy()
        except Exception: pass
        _active_pop[0], _active_pop[1] = None, ""

def create_floating_card(anchor_btn, tag, width=260, align_right=True):
    if _active_pop[0] and _active_pop[1] == tag:
        close_active_popup()
        return None, None
    close_active_popup()

    win = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
    win.set_decorated(False); win.set_resizable(False)
    win.set_skip_taskbar_hint(True); win.set_skip_pager_hint(True)
    win.set_keep_above(True); win.stick()
    win.set_type_hint(Gdk.WindowTypeHint.POPUP_MENU)
    win.get_style_context().add_class("spore-card")

    top = anchor_btn.get_toplevel()
    alloc = anchor_btn.get_allocation()
    gw = top.get_window()
    _, win_x, win_y = gw.get_origin() if gw else (0, *top.get_position())
    tr_xy = anchor_btn.translate_coordinates(top, 0, 0)
    wx = tr_xy[0] if tr_xy else alloc.x
    mon_w = top.get_allocated_width()

    x = win_x + wx + alloc.width - width if align_right else win_x + wx
    x = max(win_x + 4, min(win_x + mon_w - width - 4, x))
    y = win_y + max(34, top.get_allocated_height() + 4)

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    box.set_size_request(width, -1)
    box.set_margin_top(12); box.set_margin_bottom(12)
    box.set_margin_start(14); box.set_margin_end(14)
    win.add(box)

    opened_at = time.monotonic()
    def on_focus_out(w, e):
        if getattr(w, "_hold_open", False):
            return
        if time.monotonic() - opened_at > 0.35:
            close_active_popup()

    win.connect("focus-out-event", on_focus_out)
    win.connect("key-press-event", lambda w, e: close_active_popup() if e.keyval == Gdk.KEY_Escape else None)
    win.connect("realize", lambda w: w.move(x, y))
    _active_pop[0], _active_pop[1] = win, tag
    return win, (box, x, y)

def open_vol_popup(btn, on_update):
    win, data = create_floating_card(btn, "vol", width=255, align_right=True)
    if not win: return
    box, x, y = data
    box.set_spacing(7)
    box.set_margin_top(10); box.set_margin_bottom(8)
    box.set_margin_start(12); box.set_margin_end(12)

    def _vol_ic_path(v, m):
        if m or v <= 0: return f"{ICONS}/vol-mute.svg"
        if v < 34: return f"{ICONS}/vol-low.svg"
        if v < 67: return f"{ICONS}/vol-mid.svg"
        return f"{ICONS}/vol-high.svg"

    is_muted = sh(f"{SCRIPTS}/sysinfo.sh vol_muted") == "true"
    try: cur_v = max(0, min(100, int(float(sh(f"{SCRIPTS}/sysinfo.sh vol_num") or 50))))
    except Exception: cur_v = 50

    hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    mute = Gtk.Button(); mute.get_style_context().add_class("mac-mute-btn"); mute.set_valign(Gtk.Align.CENTER)
    m_img = Gtk.Image.new_from_pixbuf(load_pixbuf(_vol_ic_path(cur_v, is_muted), 15))
    mute.add(m_img)
    lbl = Gtk.Label(label=tr("ОБЩАЯ ГРОМКОСТЬ")); lbl.get_style_context().add_class("st-sec"); lbl.set_xalign(0.0)
    val = Gtk.Label(label=sh(f"{SCRIPTS}/sysinfo.sh vol")); val.set_size_request(44, -1); val.set_xalign(1.0); val.get_style_context().add_class("pop-val")
    hdr.pack_start(mute, False, False, 0); hdr.pack_start(lbl, True, True, 0); hdr.pack_end(val, False, False, 0)
    box.pack_start(hdr, False, False, 0)

    sc_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
    sc.get_style_context().add_class("mac-hscale"); sc.set_draw_value(False)
    sc.set_value(cur_v)

    tick_50 = Gtk.DrawingArea(); tick_50.set_size_request(-1, 5)
    def draw_tick(w, cr):
        mid = round(w.get_allocated_width() / 2.0)
        cr.set_source_rgba(0, 0, 0, 0.25) if (get_theme().get('mode') == 'light') else cr.set_source_rgba(1, 1, 1, 0.32)
        cr.rectangle(mid, 0, 1.2, 4); cr.fill()
        return False
    tick_50.connect("draw", draw_tick)

    _m_state = {"v": cur_v, "tid": None}
    def _flush_master():
        _m_state["tid"] = None
        subprocess.Popen(["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", f"{_m_state['v']}%"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        on_update()
        return False

    def on_slide(s):
        v = int(round(s.get_value()))
        val.set_text(f"{v}%")
        m_img.set_from_pixbuf(load_pixbuf(_vol_ic_path(v, False), 15))
        _m_state["v"] = v
        if not _m_state["tid"]:
            _m_state["tid"] = GLib.timeout_add(45, _flush_master)

    def on_mute(*a):
        sh("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle")
        m = sh(f"{SCRIPTS}/sysinfo.sh vol_muted") == "true"
        v = int(round(sc.get_value()))
        m_img.set_from_pixbuf(load_pixbuf(_vol_ic_path(v, m), 15))
        val.set_text(sh(f"{SCRIPTS}/sysinfo.sh vol")); on_update()

    sc.connect("value-changed", on_slide); mute.connect("clicked", on_mute)
    sc_wrap.pack_start(sc, False, False, 0); sc_wrap.pack_start(tick_50, False, False, 0)
    box.pack_start(sc_wrap, False, False, 0)

    app_streams = json.loads(sh(f"{SCRIPTS}/audio-menu.py apps") or "[]")
    if app_streams:
        sep_a = Gtk.Box(); sep_a.get_style_context().add_class("pop-sep")
        box.pack_start(sep_a, False, False, 0)

        ahdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        albl = Gtk.Label(label=f"{tr('ПРИЛОЖЕНИЯ')}  {len(app_streams)}"); albl.get_style_context().add_class("st-sec"); albl.set_xalign(0.0)
        ahdr.pack_start(albl, False, False, 0)
        box.pack_start(ahdr, False, False, 0)

        for ap in app_streams[:6]:
            arow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            apb = load_pixbuf(ap.get("icon") or "audio-x-generic", 24) or load_pixbuf(f"{ICONS}/dock-apps.svg", 24)
            aimg = Gtk.Image.new_from_pixbuf(apb) if apb else Gtk.Image()
            aimg.set_valign(Gtk.Align.CENTER)
            arow.pack_start(aimg, False, False, 0)

            avb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            avb.set_valign(Gtk.Align.CENTER)
            atop = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            aname = Gtk.Label(label=ap["name"]); aname.get_style_context().add_class("prev-title"); aname.set_xalign(0.0); aname.set_ellipsize(3); aname.set_max_width_chars(18)
            apct = Gtk.Label(label="MUTE" if ap["muted"] else f"{ap['vol']}%"); apct.set_size_request(42, -1); apct.set_xalign(1.0); apct.get_style_context().add_class("prev-title")
            atop.pack_start(aname, True, True, 0); atop.pack_end(apct, False, False, 0)
            avb.pack_start(atop, False, False, 0)

            asc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
            asc.get_style_context().add_class("mac-hscale"); asc.set_draw_value(False)
            asc.set_value(min(100, max(0, ap["vol"])))
            _ap_st = {"v": ap["vol"], "tid": None}
            def on_app_slide(s, sid=ap["id"], pl=apct, st=_ap_st):
                vv = int(round(s.get_value()))
                pl.set_text(f"{vv}%")
                st["v"] = vv
                if not st["tid"]:
                    def _flush_app():
                        st["tid"] = None
                        subprocess.Popen(["pactl", "set-sink-input-volume", str(sid), f"{st['v']}%"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        return False
                    st["tid"] = GLib.timeout_add(45, _flush_app)
            asc.connect("value-changed", on_app_slide)
            avb.pack_start(asc, False, False, 0)
            arow.pack_start(avb, True, True, 0)

            amute = Gtk.Button(); amute.get_style_context().add_class("st-pwr")
            amute.set_size_request(26, 26); amute.set_valign(Gtk.Align.CENTER)
            am_ic = Gtk.Image.new_from_pixbuf(load_pixbuf(_vol_ic_path(ap["vol"], ap["muted"]), 15))
            am_ic.set_halign(Gtk.Align.CENTER); am_ic.set_valign(Gtk.Align.CENTER)
            amute.add(am_ic)
            st_m = [bool(ap["muted"])]
            def on_app_mute(w, sid=ap["id"], pl=apct, ic=am_ic, sc_w=asc, stm=st_m):
                stm[0] = not stm[0]
                subprocess.Popen(["pactl", "set-sink-input-mute", str(sid), "1" if stm[0] else "0"], stderr=subprocess.DEVNULL)
                vv = int(round(sc_w.get_value()))
                pl.set_text("MUTE" if stm[0] else f"{vv}%")
                ic.set_from_pixbuf(load_pixbuf(_vol_ic_path(vv, stm[0]), 15))
            amute.connect("clicked", on_app_mute)
            arow.pack_end(amute, False, False, 0)
            box.pack_start(arow, False, False, 0)

    sinks = json.loads(sh(f"{SCRIPTS}/audio-menu.py") or "[]")
    if sinks:
        sep1 = Gtk.Box(); sep1.get_style_context().add_class("pop-sep")
        box.pack_start(sep1, False, False, 0)
        dev_hdr = Gtk.Label(label=tr("Устройство вывода")); dev_hdr.get_style_context().add_class("st-sec"); dev_hdr.set_xalign(0.0)
        box.pack_start(dev_hdr, False, False, 0)
        dev_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        for s in sinks:
            b = Gtk.Button(); b.get_style_context().add_class("mac-dev-btn")
            if s["active"]: b.get_style_context().add_class("mac-dev-active")
            r_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            chk = Gtk.Label(label="✓" if s["active"] else ""); chk.get_style_context().add_class("mac-check"); chk.set_xalign(0.0)
            name_lbl = Gtk.Label(label=s["desc"]); name_lbl.set_xalign(0.0); name_lbl.set_ellipsize(3)
            r_box.pack_start(chk, False, False, 0); r_box.pack_start(name_lbl, True, True, 0); b.add(r_box)
            b.connect("clicked", lambda w, n=s["name"]: (subprocess.Popen(f"{SCRIPTS}/audio-menu.py set '{n}'", shell=True), on_update(), close_active_popup()))
            dev_list.pack_start(b, False, False, 0)
        box.pack_start(dev_list, False, False, 0)

    sep2 = Gtk.Box(); sep2.get_style_context().add_class("pop-sep")
    box.pack_start(sep2, False, False, 0)
    pref = Gtk.Button(label=tr("Настройки звука...")); pref.get_style_context().add_class("mac-foot-btn"); pref.get_child().set_halign(Gtk.Align.START)
    pref.connect("clicked", lambda *a: (close_active_popup(), subprocess.Popen("pavucontrol &", shell=True)))
    box.pack_start(pref, False, False, 0)
    win.show_all(); win.move(x, y); win.present_with_time(Gdk.CURRENT_TIME)

def open_start_menu(btn):
    win, data = create_floating_card(btn, "start", width=490, align_right=False)
    if not win: return
    box, x, y = data
    box.set_margin_top(0); box.set_margin_bottom(0); box.set_margin_start(0); box.set_margin_end(0)
    from bar_start import StartMenuContent
    box.pack_start(StartMenuContent(close_active_popup), True, True, 0)
    win.show_all(); win.move(x, y); win.present_with_time(Gdk.CURRENT_TIME)

def open_wifi_popup(btn, on_update):
    win, data = create_floating_card(btn, "wifi", width=295, align_right=True)
    if not win: return
    box, x, y = data
    box.set_spacing(8)
    box.set_margin_top(10); box.set_margin_bottom(8)
    box.set_margin_start(12); box.set_margin_end(12)

    from bar_core import get_accent
    _, acc_rgb = get_accent()
    st = {"conn_ssid": None, "conn_phase": 0.0, "conn_step": "", "demo_connected": False, "err": ""}
    ref_st = {"spin": False, "ang": 0.0, "vel": 0.0, "tid": None, "da": None}

    def _wifi_ic(sig):
        if sig >= 65: return f"{ICONS}/wifi-full.svg"
        if sig >= 35: return f"{ICONS}/wifi-mid.svg"
        return f"{ICONS}/wifi-low.svg"

    def _mk_lock_icon():
        img = Gtk.Image.new_from_pixbuf(load_pixbuf(f"{ICONS}/lock.svg", 16))
        img.set_valign(Gtk.Align.CENTER)
        return img

    hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    lbl = Gtk.Label(label="Wi-Fi"); lbl.get_style_context().add_class("prev-title"); lbl.set_xalign(0.0)
    en = sh(f"{SCRIPTS}/sysinfo.sh wifi_enabled") == "true"
    sw_state = {"on": en, "anim": 1.0 if en else 0.0}
    sw = Gtk.EventBox(); sw.set_visible_window(False); sw.set_valign(Gtk.Align.CENTER)
    sw_da = Gtk.DrawingArea(); sw_da.set_size_request(36, 20)
    def draw_sw(w, cr):
        import math
        p = sw_state["anim"]
        cr.new_sub_path()
        cr.arc(26, 10, 10, -math.pi/2, math.pi/2)
        cr.arc(10, 10, 10, math.pi/2, 3*math.pi/2)
        cr.close_path()
        if p > 0.01:
            cr.set_source_rgba(acc_rgb[0], acc_rgb[1], acc_rgb[2], 0.25 + 0.75 * p)
            cr.fill_preserve()
        cr.set_source_rgba(1, 1, 1, 0.14 * (1.0 - p)); cr.fill()
        cr.arc(10.0 + 16.0 * p, 10, 7.5, 0, 2 * math.pi)
        cr.set_source_rgb(1, 1, 1); cr.fill()
        return False
    sw_da.connect("draw", draw_sw); sw.add(sw_da)
    hdr.pack_start(lbl, True, True, 0); hdr.pack_end(sw, False, False, 0)
    box.pack_start(hdr, False, False, 0)

    sep0 = Gtk.Box(); sep0.get_style_context().add_class("pop-sep")
    box.pack_start(sep0, False, False, 0)

    body_vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    box.pack_start(body_vb, False, False, 0)

    pwd_rev = Gtk.Revealer()
    pwd_rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
    pwd_rev.set_transition_duration(80)
    pwd_rev.set_no_show_all(True)
    pwd_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    pwd_wrap.set_margin_top(4)
    pwd_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)

    entry_shell = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
    entry_shell.get_style_context().add_class("st-search-box")
    pwd = Gtk.Entry(); pwd.get_style_context().add_class("st-entry")
    pwd.set_visibility(False); pwd.set_invisible_char("•"); pwd.set_width_chars(12)
    eye_btn = Gtk.Button(); eye_btn.get_style_context().add_class("mac-mute-btn"); eye_btn.set_valign(Gtk.Align.CENTER)
    eye_st = {"p": 0.0, "tgt": 0.0, "tid": None}
    eye_da = Gtk.DrawingArea(); eye_da.set_size_request(18, 16)
    def _draw_eye(w, cr):
        import math
        p = eye_st["p"]
        cr.set_line_width(1.65); cr.set_line_cap(1); cr.set_line_join(1)
        cr.move_to(2.0, 8.0)
        cr.curve_to(5.2, 12.6, 12.8, 12.6, 16.0, 8.0)
        cr.set_source_rgba(0.65 + 0.12 * p, 0.71 + 0.10 * p, 0.68 + 0.10 * p, 0.92)
        cr.stroke()
        top_cy = 12.6 - 9.2 * p
        if p > 0.08:
            cr.save()
            cr.move_to(2.0, 8.0)
            cr.curve_to(5.2, top_cy, 12.8, top_cy, 16.0, 8.0)
            cr.curve_to(12.8, 12.6, 5.2, 12.6, 2.0, 8.0)
            cr.clip()
            cr.arc(9.0, 8.0, 2.3 * min(1.0, p * 1.25), 0, 2 * math.pi)
            cr.set_source_rgba(0.86, 0.92, 0.89, min(1.0, p * 1.4))
            cr.fill()
            cr.restore()
        cr.move_to(2.0, 8.0)
        cr.curve_to(5.2, top_cy, 12.8, top_cy, 16.0, 8.0)
        cr.set_source_rgba(0.65 + 0.12 * p, 0.71 + 0.10 * p, 0.68 + 0.10 * p, 0.95)
        cr.stroke()
        lash = max(0.0, 1.0 - p * 1.8)
        if lash > 0.02:
            cr.set_source_rgba(0.62, 0.68, 0.65, 0.88 * lash)
            for lx1, ly1, lx2, ly2 in [(9.0, 11.4, 9.0, 13.8), (5.2, 10.6, 4.1, 12.8), (12.8, 10.6, 13.9, 12.8)]:
                cr.move_to(lx1, ly1)
                cr.line_to(lx1 + (lx2 - lx1) * lash, ly1 + (ly2 - ly1) * lash)
            cr.stroke()
        return False
    eye_da.connect("draw", _draw_eye)
    eye_btn.add(eye_da)

    def _anim_eye():
        diff = eye_st["tgt"] - eye_st["p"]
        if abs(diff) < 0.03:
            eye_st["p"] = eye_st["tgt"]; eye_st["tid"] = None; eye_da.queue_draw(); return False
        eye_st["p"] += diff * 0.32; eye_da.queue_draw(); return True

    def _tog_eye(*a):
        vis = not pwd.get_visibility()
        pwd.set_visibility(vis)
        eye_st["tgt"] = 1.0 if vis else 0.0
        if not eye_st["tid"]:
            eye_st["tid"] = GLib.timeout_add(14, _anim_eye)
    eye_btn.connect("clicked", _tog_eye)

    entry_shell.pack_start(pwd, True, True, 0)
    entry_shell.pack_end(eye_btn, False, False, 0)

    ok_btn = Gtk.Button(label=tr("Подключить")); ok_btn.get_style_context().add_class("pop-accent-btn")
    ok_btn.set_valign(Gtk.Align.CENTER)
    pwd_box.pack_start(entry_shell, True, True, 0)
    pwd_box.pack_end(ok_btn, False, False, 0)

    err_lbl = Gtk.Label(); err_lbl.set_xalign(0.0)
    pwd_wrap.pack_start(pwd_box, False, False, 0); pwd_wrap.pack_start(err_lbl, False, False, 0)
    pwd_wrap.show_all()
    pwd_rev.add(pwd_wrap)
    sel_ssid = [""]
    spin_das = []
    def _tick_conn():
        if not st["conn_ssid"] or not win.get_visible():
            return False
        st["conn_phase"] = (st["conn_phase"] + 0.16) % (2 * 3.1415926)
        for d in list(spin_das):
            try: d.queue_draw()
            except Exception: pass
        return True

    def _start_connect(ssid, password=""):
        st["conn_ssid"] = ssid
        st["conn_step"] = "Подключение…"
        st["err"] = ""
        err_lbl.set_text("")
        pwd_rev.set_reveal_child(False); GLib.timeout_add(185, lambda: (pwd_rev.hide(), win.resize(295, 10), False)[2])
        render_nets(False)
        GLib.timeout_add(16, _tick_conn)

        import threading
        def _bg_nmcli():
            GLib.timeout_add(900, lambda: (st.__setitem__("conn_step", "Получение IP-адреса…"), render_nets(False), False)[2] if st["conn_ssid"] == ssid else False)
            cmd = ["nmcli", "dev", "wifi", "connect", ssid]
            if password:
                cmd += ["password", password]
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            def _done():
                if st["conn_ssid"] != ssid:
                    return False
                st["conn_ssid"] = None
                if res.returncode == 0:
                    sel_ssid[0] = ""
                    on_update()
                    render_nets(False)
                else:
                    sel_ssid[0] = ssid
                    st["err"] = tr("Не удалось подключиться (проверьте пароль)")
                    render_nets(False)
                    pwd_rev.show()
                    GLib.idle_add(lambda: (pwd_rev.set_reveal_child(True), pwd.grab_focus(), False)[2])
                return False
            GLib.idle_add(_done)
        threading.Thread(target=_bg_nmcli, daemon=True).start()

    ok_btn.connect("clicked", lambda *a: _start_connect(sel_ssid[0], pwd.get_text()) if sel_ssid[0] else None)
    pwd.connect("activate", lambda *a: _start_connect(sel_ssid[0], pwd.get_text()) if sel_ssid[0] else None)

    def render_nets(rescan=False):
        spin_das.clear()
        for c in body_vb.get_children(): body_vb.remove(c)
        if not sw_state["on"]:
            off_l = Gtk.Label(label=tr("Wi-Fi выключен")); off_l.get_style_context().add_class("pop-sub"); off_l.set_xalign(0.0)
            body_vb.pack_start(off_l, False, False, 4); body_vb.show_all(); return

        nets = json.loads(sh(f"{SCRIPTS}/wifi-menu.py {'rescan' if rescan else ''}") or "[]")


        active_nets = [n for n in nets if n["active"]]
        other_nets = [n for n in nets if not n["active"]]

        if active_nets:
            an = active_nets[0]
            clbl = Gtk.Label(label=tr("Текущая сеть")); clbl.get_style_context().add_class("st-sec"); clbl.set_xalign(0.0)
            body_vb.pack_start(clbl, False, False, 0)
            abtn = Gtk.Button(); abtn.get_style_context().add_class("pop-item-active")
            ahb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            circle = Gtk.DrawingArea(); circle.set_size_request(26, 26); circle.set_valign(Gtk.Align.CENTER)
            wpb = load_pixbuf(_wifi_ic(an["signal"]), 14)
            def draw_c(w, cr, pb=wpb):
                import math
                cr.arc(13, 13, 12.5, 0, 2 * math.pi); cr.set_source_rgb(*acc_rgb); cr.fill()
                if pb: Gdk.cairo_set_source_pixbuf(cr, pb, 6, 6); cr.paint()
                return False
            circle.connect("draw", draw_c); ahb.pack_start(circle, False, False, 0)
            nt_vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            nl = Gtk.Label(label=an["ssid"]); nl.get_style_context().add_class("prev-title"); nl.set_xalign(0.0); nl.set_ellipsize(3)
            sl = Gtk.Label(label=tr("Подключено")); sl.get_style_context().add_class("pop-sub"); sl.set_xalign(0.0)
            nt_vb.pack_start(nl, False, False, 0); nt_vb.pack_start(sl, False, False, 0); ahb.pack_start(nt_vb, True, True, 0)
            if an["locked"]: ahb.pack_end(_mk_lock_icon(), False, False, 0)
            abtn.add(ahb)
            def on_disc(*a, s=an["ssid"]):
                if s == "SPORE-Lab 5G": st["demo_connected"] = False; render_nets(False)
                else:
                    subprocess.Popen(["python3", f"{SCRIPTS}/wifi-menu.py", "disconnect", s])
                    GLib.timeout_add(500, lambda: (on_update(), False)[1]); close_active_popup()
            abtn.connect("clicked", on_disc); body_vb.pack_start(abtn, False, False, 0)
            sep_m = Gtk.Box(); sep_m.get_style_context().add_class("pop-sep"); body_vb.pack_start(sep_m, False, False, 0)
        ohdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        olbl = Gtk.Label(label=tr("Другие сети")); olbl.get_style_context().add_class("st-sec"); olbl.set_xalign(0.0)
        ref_b = Gtk.Button(); ref_b.get_style_context().add_class("mac-mute-btn"); ref_b.set_valign(Gtk.Align.CENTER)
        ref_da = Gtk.DrawingArea(); ref_da.set_size_request(18, 18)
        ref_st["da"] = ref_da
        def _draw_ref(w, cr):
            import math
            cr.set_antialias(2)
            cr.translate(9.0, 9.0)
            cr.rotate(ref_st["ang"])
            cr.set_source_rgba(0.74, 0.79, 0.77, 0.95)
            cr.set_line_width(1.75)
            cr.set_line_cap(1)
            cr.set_line_join(1)
            r = 5.2
            # Верхняя дуга + стрелка
            cr.new_sub_path()
            cr.arc(0, 0, r, -2.65, -0.35)
            cr.stroke()
            ax1, ay1 = r * math.cos(-0.35), r * math.sin(-0.35)
            cr.move_to(ax1 - 2.6, ay1 - 0.3)
            cr.line_to(ax1, ay1)
            cr.line_to(ax1 - 0.2, ay1 - 2.6)
            cr.stroke()
            # Нижняя дуга + стрелка
            cr.new_sub_path()
            cr.arc(0, 0, r, 0.49, 2.79)
            cr.stroke()
            ax2, ay2 = r * math.cos(2.79), r * math.sin(2.79)
            cr.move_to(ax2 + 2.6, ay2 + 0.3)
            cr.line_to(ax2, ay2)
            cr.line_to(ax2 + 0.2, ay2 + 2.6)
            cr.stroke()
            return False
        ref_da.connect("draw", _draw_ref)
        ref_b.add(ref_da)

        def _tick_ref():
            import math
            if not win.get_visible():
                ref_st["tid"] = None; return False
            two_pi = 2 * math.pi
            if ref_st["spin"]:
                ref_st["vel"] = min(0.22, ref_st["vel"] + 0.025)
                ref_st["ang"] = (ref_st["ang"] + ref_st["vel"]) % two_pi
            else:
                rem = (two_pi - ref_st["ang"]) % two_pi
                if rem < 0.03 and ref_st["vel"] <= 0.08:
                    ref_st["ang"] = 0.0; ref_st["vel"] = 0.0; ref_st["tid"] = None
                    if ref_st["da"]: ref_st["da"].queue_draw()
                    return False
                ref_st["vel"] = max(0.05, min(ref_st["vel"] * 0.94, rem * 0.22 + 0.03))
                ref_st["ang"] = (ref_st["ang"] + ref_st["vel"]) % two_pi
            if ref_st["da"]: ref_st["da"].queue_draw()
            return True

        def _on_rescan(*a):
            if ref_st["spin"]: return
            ref_st["spin"] = True
            if not ref_st["tid"]:
                ref_st["tid"] = GLib.timeout_add(16, _tick_ref)
            import threading, time
            def _bg_scan():
                t0 = time.monotonic()
                sh(f"{SCRIPTS}/wifi-menu.py rescan")
                dt = time.monotonic() - t0
                if dt < 0.85:
                    time.sleep(0.85 - dt)
                def _finish():
                    ref_st["spin"] = False
                    if win.get_visible(): render_nets(False)
                    return False
                GLib.idle_add(_finish)
            threading.Thread(target=_bg_scan, daemon=True).start()

        ref_b.connect("clicked", _on_rescan)
        ohdr.pack_start(olbl, True, True, 0); ohdr.pack_end(ref_b, False, False, 0)
        body_vb.pack_start(ohdr, False, False, 0)

        for net in other_nets[:7]:
            is_conn = (st["conn_ssid"] == net["ssid"])
            is_ask = (sel_ssid[0] == net["ssid"] and not is_conn)
            b = Gtk.Button(); b.get_style_context().add_class("pop-item-active" if (is_conn or is_ask) else "pop-item")
            rhb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            ic_slot = Gtk.Box(); ic_slot.set_size_request(26, 22); ic_slot.set_valign(Gtk.Align.CENTER)
            if is_conn:
                sp_da = Gtk.DrawingArea(); sp_da.set_size_request(22, 22)
                sp_da.set_halign(Gtk.Align.CENTER); sp_da.set_valign(Gtk.Align.CENTER)
                spin_das.append(sp_da)
                def draw_spin(w, cr):
                    import math
                    ph = st["conn_phase"]
                    pulse = 0.5 + 0.5 * math.sin(ph * 1.5)
                    cr.arc(11, 11, 10.0, 0, 2 * math.pi)
                    cr.set_source_rgba(acc_rgb[0], acc_rgb[1], acc_rgb[2], 0.14 + 0.14 * pulse); cr.fill()
                    cr.set_line_width(2.0); cr.set_line_cap(1)
                    cr.arc(11, 11, 7.5, ph, ph + 1.35 * math.pi)
                    cr.set_source_rgb(*acc_rgb); cr.stroke()
                    return False
                sp_da.connect("draw", draw_spin)
                ic_slot.pack_start(sp_da, True, True, 0)
                rhb.pack_start(ic_slot, False, False, 0)
                cvb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0); cvb.set_valign(Gtk.Align.CENTER)
                nl = Gtk.Label(label=net["ssid"]); nl.get_style_context().add_class("prev-title"); nl.set_xalign(0.0); nl.set_ellipsize(3)
                sub_c = Gtk.Label(); sub_c.set_xalign(0.0)
                sub_c.set_markup(f'<span size="small" foreground="#a6b5ae">{GLib.markup_escape_text(st["conn_step"])}</span>')
                cvb.pack_start(nl, False, False, 0); cvb.pack_start(sub_c, False, False, 0)
                rhb.pack_start(cvb, True, True, 0)
            else:
                wic = Gtk.Image.new_from_pixbuf(load_pixbuf(_wifi_ic(net["signal"]), 16))
                wic.set_halign(Gtk.Align.CENTER); wic.set_valign(Gtk.Align.CENTER)
                ic_slot.pack_start(wic, True, True, 0)
                rhb.pack_start(ic_slot, False, False, 0)
                nl = Gtk.Label(label=net["ssid"]); nl.set_xalign(0.0); nl.set_valign(Gtk.Align.CENTER); nl.set_ellipsize(3)
                rhb.pack_start(nl, True, True, 0)
                if net["locked"]: rhb.pack_end(_mk_lock_icon(), False, False, 0)
            b.add(rhb)
            def on_net(w, n=net):
                if st["conn_ssid"]: return
                if n["locked"] and not n.get("saved"):
                    def _open_for_net():
                        sel_ssid[0] = n["ssid"]; pwd.set_text(""); err_lbl.set_text(""); st["err"] = ""
                        pwd.set_placeholder_text(f"{tr('Пароль от')} {n['ssid']}...")
                        pwd_rev.set_reveal_child(False)
                        render_nets(False)
                        pwd_rev.show()
                        GLib.timeout_add(25, lambda: (pwd_rev.set_reveal_child(True), pwd.grab_focus(), False)[2])
                        return False
                    if pwd_rev.get_reveal_child():
                        was_same = (sel_ssid[0] == n["ssid"])
                        pwd_rev.set_reveal_child(False)
                        def _after_close():
                            pwd_rev.hide(); win.resize(295, 10)
                            if was_same:
                                sel_ssid[0] = ""; render_nets(False)
                            else:
                                _open_for_net()
                            return False
                        GLib.timeout_add(185, _after_close)
                    else:
                        _open_for_net()
                else:
                    sel_ssid[0] = ""; _start_connect(n["ssid"], "")
            b.connect("clicked", on_net); body_vb.pack_start(b, False, False, 0)
            if is_ask:
                body_vb.pack_start(pwd_rev, False, False, 0)

        if st["err"]:
            err_lbl.set_markup(f'<span size="small" foreground="#f87171">{GLib.markup_escape_text(st["err"])}</span>')
        body_vb.show_all()

    def _anim_sw():
        tgt = 1.0 if sw_state["on"] else 0.0
        diff = tgt - sw_state["anim"]
        if abs(diff) < 0.04:
            sw_state["anim"] = tgt; sw_da.queue_draw(); return False
        sw_state["anim"] += diff * 0.35; sw_da.queue_draw(); return True

    def on_wifi_switch(w, ev):
        if ev.button != 1: return False
        val = not sw_state["on"]
        sw_state["on"] = val
        GLib.timeout_add(14, _anim_sw)
        subprocess.Popen(["nmcli", "radio", "wifi", "on" if val else "off"], stderr=subprocess.DEVNULL)
        GLib.timeout_add(450, lambda: (on_update(), False)[1])
        GLib.timeout_add(750, lambda: (render_nets(False), False)[1])
        return True

    sw.connect("button-press-event", on_wifi_switch)
    render_nets(False)

    sep2 = Gtk.Box(); sep2.get_style_context().add_class("pop-sep"); box.pack_start(sep2, False, False, 0)
    pref = Gtk.Button(label=tr("Настройки сети...")); pref.get_style_context().add_class("mac-foot-btn"); pref.get_child().set_halign(Gtk.Align.START)
    pref.connect("clicked", lambda *a: (close_active_popup(), subprocess.Popen("nm-connection-editor &", shell=True)))
    box.pack_start(pref, False, False, 0)
    win.show_all(); win.move(x, y); win.present_with_time(Gdk.CURRENT_TIME)



def _bat_telemetry(st_raw, cap_int):
    import glob, datetime
    watts, mins_left = 0.0, 0
    en_now, en_full, sys_mins = 0.0, 0.0, 0
    bdirs = sorted(glob.glob("/sys/class/power_supply/BAT*"))
    if bdirs:
        bd = bdirs[0]
        def _rf(name):
            fp = os.path.join(bd, name)
            try: return float(open(fp).read().strip()) if os.path.isfile(fp) else 0.0
            except Exception: return 0.0
        en_now, en_full = _rf("energy_now"), _rf("energy_full")
        if en_full <= 0: en_full = _rf("energy_full_design")
        pw = _rf("power_now")
        if pw > 1000:
            watts = pw / 1e6
        if en_now <= 0:
            ch_now, ch_full, vt = _rf("charge_now"), _rf("charge_full"), _rf("voltage_now")
            if ch_full <= 0: ch_full = _rf("charge_full_design")
            if vt <= 0: vt = _rf("voltage_min_design") or 11400000.0
            if ch_now > 0 and vt > 0:
                en_now = (ch_now * vt) / 1e6
                en_full = (ch_full * vt) / 1e6
            cur = _rf("current_now")
            if watts <= 0.1 and cur > 1000 and vt > 0:
                watts = (cur * vt) / 1e12
        ttf = _rf("time_to_full_now") if st_raw == "Charging" else _rf("time_to_empty_now")
        if 60 <= ttf <= 86400:
            sys_mins = int(round(ttf / 60.0))

    # EMA-сглаживание мощности, чтобы скачки нагрузки не ломали прогноз
    ema_p = "/tmp/spore-bat-ema.json"
    try:
        ema = json.load(open(ema_p)) if os.path.exists(ema_p) else {}
        if ema.get("st") == st_raw and (time.time() - float(ema.get("ts", 0))) < 900:
            prev_w = float(ema.get("w", 0.0))
            if watts > 0.5 and prev_w > 0.5:
                watts = prev_w * 0.65 + watts * 0.35
            elif watts <= 0.5 and prev_w > 0.5:
                watts = prev_w
        if watts > 0.5:
            json.dump({"st": st_raw, "w": round(watts, 2), "ts": time.time()}, open(ema_p, "w"))
    except Exception:
        pass

    if watts <= 0.5 and st_raw in ("Discharging", "Charging"):
        eco_on = os.path.isfile(os.path.expanduser("~/.config/spore/eco_mode"))
        watts = 22.0 if st_raw == "Charging" else (6.5 if eco_on else 9.8)

    if st_raw == "Charging" and en_full > en_now and watts > 0.5:
        # Двухфазная кривая Li-Ion: быстрый ток (CC) до 80% и плавное снижение тока (CV x2.15) после 80%
        e_80 = en_full * 0.80
        wh_cc = max(0.0, min(en_full, e_80) - en_now) / 1e6
        wh_cv = max(0.0, en_full - max(en_now, e_80)) / 1e6
        calc_mins = int(round(((wh_cc + wh_cv * 2.15) / watts) * 60.0))
        mins_left = int(round(sys_mins * 0.4 + calc_mins * 0.6)) if sys_mins > 0 else calc_mins
    elif st_raw == "Discharging" and en_now > 0 and watts > 0.5:
        calc_mins = int(round(((en_now / 1e6) / watts) * 60.0))
        mins_left = int(round(sys_mins * 0.4 + calc_mins * 0.6)) if sys_mins > 0 else calc_mins
    elif sys_mins > 0:
        mins_left = sys_mins

    if mins_left > 0:
        h, m = divmod(mins_left, 60)
        big_time = f"{h}{tr('ч')} {m:02d}{tr('мин')}" if h > 0 else f"{m}{tr('мин')}"
        eta_dt = datetime.datetime.now() + datetime.timedelta(minutes=mins_left)
        eta_prefix = tr("Зарядится примерно в") if st_raw == "Charging" else tr("Разрядится примерно в")
        eta_str = f"{eta_prefix} {eta_dt.strftime('%H:%M')}"
    else:
        big_time = tr("Полностью заряжен") if (st_raw in ("Full", "Not charging") or cap_int >= 99) else f"{cap_int}%"
        eta_str = tr("Источник питания: Адаптер питания") if st_raw in ("Charging", "Full", "Not charging") else tr("Источник питания: Батарея")

    w_str = f"{watts:.1f} {tr('Вт')}" if watts > 0.1 else "—"
    inten = "—" if watts <= 0.1 else (tr("Низкая") if watts < 8.5 else (tr("Умеренная") if watts < 16.0 else tr("Высокая")))
    return big_time, eta_str, w_str, inten

def open_bat_popup(btn):
    win, data = create_floating_card(btn, "bat", width=285, align_right=True)
    if not win: return
    box, x, y = data
    box.set_spacing(8)
    pct_s = sh(f"{SCRIPTS}/sysinfo.sh bat") or "100"
    try: cap_int = max(0, min(100, int(pct_s)))
    except Exception: cap_int = 100
    st_raw = sh("cat /sys/class/power_supply/BAT*/status 2>/dev/null | head -n 1")
    eco_flag = os.path.expanduser("~/.config/spore/eco_mode")
    if st_raw in ("Charging", "Full", "Not charging") and os.path.isfile(eco_flag):
        subprocess.run([f"{SCRIPTS}/eco-mode.sh", "off"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    src_txt = tr("Источник питания: Адаптер питания") if st_raw in ("Charging", "Full", "Not charging") else tr("Источник питания: Батарея")
    big_time, eta_str, w_str, inten = _bat_telemetry(st_raw, cap_int)

    top_vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    lbl = Gtk.Label(label=tr("Батарея")); lbl.get_style_context().add_class("prev-title"); lbl.set_xalign(0.0)
    hdr.pack_start(lbl, True, True, 0)
    top_vb.pack_start(hdr, False, False, 0)
    src_l = Gtk.Label(label=src_txt); src_l.get_style_context().add_class("pop-sub"); src_l.set_xalign(0.0)
    top_vb.pack_start(src_l, False, False, 0)
    box.pack_start(top_vb, False, False, 0)

    sep0 = Gtk.Box(); sep0.get_style_context().add_class("pop-sep")
    box.pack_start(sep0, False, False, 0)

    is_lt = (get_theme().get("mode") == "light")
    t_vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    big_l = Gtk.Label(); big_l.set_xalign(0.0)
    def _refresh_val_lbl():
        def_fg = "#1b1b1f" if is_lt else "#ffffff"
        col = "#248a3d" if (st_raw == "Charging" and is_lt) else ("#30d158" if st_raw == "Charging" else ("#f59e0b" if os.path.isfile(eco_flag) else def_fg))
        big_l.set_markup(f'<span size="21000" weight="bold" foreground="{col}">{GLib.markup_escape_text(big_time)}</span>')
    _refresh_val_lbl()
    t_vb.pack_start(big_l, False, False, 0)
    eta_l = Gtk.Label(label=eta_str); eta_l.get_style_context().add_class("pop-sub"); eta_l.set_xalign(0.0)
    t_vb.pack_start(eta_l, False, False, 0)

    pbar = Gtk.DrawingArea(); pbar.set_size_request(-1, 6); pbar.set_margin_top(4); pbar.set_margin_bottom(4)
    def draw_pbar(w, cr):
        bw, bh = float(w.get_allocated_width()), float(w.get_allocated_height())
        rad = bh / 2.0
        def rr(rx, ry, rw, rh):
            if rw <= 0.5: return
            r = min(rad, rw / 2.0, rh / 2.0)
            cr.new_sub_path()
            cr.arc(rx + rw - r, ry + r, r, -1.5708, 0); cr.arc(rx + rw - r, ry + rh - r, r, 0, 1.5708)
            cr.arc(rx + r, ry + rh - r, r, 1.5708, 3.1416); cr.arc(rx + r, ry + r, r, 3.1416, 4.7124)
            cr.close_path()
        rr(0, 0, bw, bh); cr.set_source_rgba(0, 0, 0, 0.12) if is_lt else cr.set_source_rgba(1, 1, 1, 0.14); cr.fill()
        fw = bw * (cap_int / 100.0)
        if fw > 0.5:
            rr(0, 0, fw, bh)
            if st_raw == "Charging": cr.set_source_rgb(0.19, 0.82, 0.35)
            elif os.path.isfile(eco_flag): cr.set_source_rgb(0.96, 0.62, 0.04)
            elif cap_int <= 20: cr.set_source_rgb(1.0, 0.27, 0.23)
            elif is_lt: cr.set_source_rgba(0.11, 0.11, 0.12, 0.88)
            else: cr.set_source_rgba(0.93, 0.95, 0.94, 0.92)
            cr.fill()
        return False
    pbar.connect("draw", draw_pbar)
    t_vb.pack_start(pbar, False, False, 0)

    cols = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    cols.set_homogeneous(True); cols.set_margin_top(2)
    w_hdr = tr("Мощность") if st_raw == "Charging" else tr("Расход")
    for idx_c, (c_title, c_val) in enumerate([(tr("Заряд"), f"{cap_int}%"), (w_hdr, w_str), (tr("Нагрузка"), inten)]):
        cb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        al = Gtk.Align.START if idx_c == 0 else (Gtk.Align.CENTER if idx_c == 1 else Gtk.Align.END)
        tl = Gtk.Label(label=c_title); tl.get_style_context().add_class("pop-sub"); tl.set_halign(al)
        vl = Gtk.Label(label=c_val); vl.get_style_context().add_class("prev-title"); vl.set_halign(al)
        cb.pack_start(tl, False, False, 0); cb.pack_start(vl, False, False, 0)
        cols.pack_start(cb, True, True, 0)
    t_vb.pack_start(cols, False, False, 0)
    box.pack_start(t_vb, False, False, 0)

    sep1 = Gtk.Box(); sep1.get_style_context().add_class("pop-sep")
    box.pack_start(sep1, False, False, 0)

    eco_on = [os.path.isfile(eco_flag)]
    eco_btn = Gtk.Button(); eco_btn.get_style_context().add_class("pop-item")
    ehb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    badge = Gtk.DrawingArea(); badge.set_size_request(24, 24)
    def draw_badge(w, cr):
        import math
        cr.arc(12, 12, 11.5, 0, 2 * math.pi)
        cr.set_source_rgb(0.96, 0.62, 0.04) if eco_on[0] else (cr.set_source_rgba(0, 0, 0, 0.10) if is_lt else cr.set_source_rgba(1, 1, 1, 0.14))
        cr.fill()
        (cr.set_source_rgba(1, 1, 1, 0.95) if (eco_on[0] or not is_lt) else cr.set_source_rgba(0.11, 0.11, 0.12, 0.82)); cr.set_line_width(1.3)
        cr.rectangle(6.5, 9.2, 9.5, 5.6); cr.stroke(); cr.rectangle(16.3, 10.7, 1.3, 2.6); cr.fill()
        if eco_on[0]: cr.rectangle(8.0, 10.6, 3.2, 2.8); cr.fill()
        return False
    badge.connect("draw", draw_badge)
    elbl = Gtk.Label(label=tr("Режим энергосбережения")); elbl.set_xalign(0.0)
    ehb.pack_start(badge, False, False, 0); ehb.pack_start(elbl, True, True, 0)
    eco_btn.add(ehb)

    def set_eco_mode(enable):
        import threading
        os.makedirs(os.path.dirname(eco_flag), exist_ok=True)
        if enable: open(eco_flag, "w").close()
        elif os.path.isfile(eco_flag): os.remove(eco_flag)
        eco_on[0] = enable
        sh(f"{SCRIPTS}/bat-svg.sh")
        _refresh_val_lbl()
        badge.queue_draw(); pbar.queue_draw()
        top = btn.get_toplevel()
        if hasattr(top, "sys_cache"):
            top.sys_cache["bat_ic"] = "/tmp/spore-bat.svg"
            if hasattr(top, "apply_ui_cache"): top.apply_ui_cache()
        threading.Thread(target=lambda: subprocess.run([f"{SCRIPTS}/eco-mode.sh", "on" if enable else "off"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), daemon=True).start()

    eco_btn.connect("clicked", lambda *a: set_eco_mode(not os.path.isfile(eco_flag)))
    box.pack_start(eco_btn, False, False, 0)

    sep2 = Gtk.Box(); sep2.get_style_context().add_class("pop-sep")
    box.pack_start(sep2, False, False, 0)

    pw = Gtk.Button(label=tr("Настройки батареи..."))
    pw.get_style_context().add_class("mac-foot-btn"); pw.get_child().set_halign(Gtk.Align.START)
    pw.connect("clicked", lambda *a: (close_active_popup(), subprocess.Popen("xfce4-power-manager-settings &", shell=True)))
    box.pack_start(pw, False, False, 0)
    win.show_all(); win.move(x, y); win.present_with_time(Gdk.CURRENT_TIME)

def open_bt_popup(btn, on_update):
    win, data = create_floating_card(btn, "bt", width=295, align_right=True)
    if not win: return
    box, x, y = data
    box.set_spacing(8)
    box.set_margin_top(10); box.set_margin_bottom(8)
    box.set_margin_start(12); box.set_margin_end(12)

    from bar_core import get_accent
    _, acc_rgb = get_accent()
    st = {"conn_mac": None, "conn_phase": 0.0, "fade": 0.0, "just_conn": None, "done_fade": 1.0, "just_disc": None, "disc_fade": 1.0, "demo_conn": False}
    ref_st = {"spin": False, "ang": 0.0, "vel": 0.0, "tid": None, "da": None}

    hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    lbl = Gtk.Label(label="Bluetooth"); lbl.get_style_context().add_class("prev-title"); lbl.set_xalign(0.0)
    en = "Powered: yes" in sh("bluetoothctl show 2>/dev/null")
    sw_state = {"on": en, "anim": 1.0 if en else 0.0}
    sw = Gtk.Button(); sw.set_relief(Gtk.ReliefStyle.NONE); sw.set_valign(Gtk.Align.CENTER)
    _sp = Gtk.CssProvider(); _sp.load_from_data(b"button { all: unset; padding: 0; margin: 0; }")
    sw.get_style_context().add_provider(_sp, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    sw_da = Gtk.DrawingArea(); sw_da.set_size_request(36, 20)
    def draw_sw(w, cr):
        import math
        p = sw_state["anim"]
        cr.new_sub_path()
        cr.arc(26, 10, 10, -math.pi/2, math.pi/2); cr.arc(10, 10, 10, math.pi/2, 3*math.pi/2); cr.close_path()
        if p > 0.01:
            cr.set_source_rgba(acc_rgb[0], acc_rgb[1], acc_rgb[2], 0.25 + 0.75 * p); cr.fill_preserve()
        is_lt_bt = (get_theme().get("mode") == "light")
        if is_lt_bt:
            cr.set_source_rgba(0, 0, 0, 0.18 * (1.0 - p))
        else:
            cr.set_source_rgba(1, 1, 1, 0.14 * (1.0 - p))
        cr.fill()
        cr.arc(10.0 + 16.0 * p, 10, 7.5, 0, 2 * math.pi)
        cr.set_source_rgb(1, 1, 1); cr.fill_preserve()
        if is_lt_bt:
            cr.set_source_rgba(0, 0, 0, 0.14); cr.set_line_width(1.0); cr.stroke()
        else:
            cr.new_path()
        return False
    sw_da.connect("draw", draw_sw); sw.add(sw_da)
    hdr.pack_start(lbl, True, True, 0); hdr.pack_end(sw, False, False, 0)
    box.pack_start(hdr, False, False, 0)

    sep0 = Gtk.Box(); sep0.get_style_context().add_class("pop-sep"); box.pack_start(sep0, False, False, 0)
    body_vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); box.pack_start(body_vb, False, False, 0)
    def _bt_dev_icon(dev):
        k = (dev.get("kind") or "").lower()
        nm = (dev.get("name") or "").lower()
        if any(w in k or w in nm for w in ("audio", "headset", "headphone", "airpods", "buds", "pods", "jbl", "sony wh", "speaker")):
            return f"{ICONS}/bt-headset.svg"
        if any(w in k or w in nm for w in ("phone", "iphone", "galaxy", "redmi", "poco", "pixel", "xiaomi", "huawei", "honor", "oneplus", "android")):
            return f"{ICONS}/bt-phone.svg"
        if any(w in k or w in nm for w in ("mouse", "logitech mx", "g102", "g305", "viper")):
            return f"{ICONS}/bt-mouse.svg"
        if any(w in k or w in nm for w in ("keyboard", "keychron", "k380")):
            return f"{ICONS}/bt-keyboard.svg"
        if any(w in k or w in nm for w in ("gaming", "joypad", "gamepad", "xbox", "dualsense", "dualshock")):
            return f"{ICONS}/bt-gamepad.svg"
        return f"{ICONS}/bt-on.svg"

    spin_das = []
    def _tick_conn():
        if not win.get_visible(): return False
        active = False
        if st["conn_mac"]:
            st["conn_phase"] = (st["conn_phase"] + 0.16) % (2 * 3.1415926)
            st["fade"] = min(1.0, st["fade"] + 0.12)
            active = True
        if st["just_conn"] and st["done_fade"] < 1.0:
            st["done_fade"] = min(1.0, st["done_fade"] + 0.10)
            active = True
        if st["just_disc"] and st["disc_fade"] < 1.0:
            st["disc_fade"] = min(1.0, st["disc_fade"] + 0.10)
            active = True
        if not active:
            return False
        for d in list(spin_das):
            try: d.queue_draw()
            except Exception: pass
        return True

    def render_devs(scan=False):
        spin_das.clear()
        for c in body_vb.get_children(): body_vb.remove(c)
        if not sw_state["on"]:
            off_l = Gtk.Label(label=tr("Bluetooth выключен")); off_l.get_style_context().add_class("pop-sub"); off_l.set_xalign(0.0)
            body_vb.pack_start(off_l, False, False, 4); body_vb.show_all(); return

        ohdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        olbl = Gtk.Label(label=tr("Устройства")); olbl.get_style_context().add_class("st-sec"); olbl.set_xalign(0.0)
        ref_b = Gtk.Button(); ref_b.get_style_context().add_class("mac-mute-btn"); ref_b.set_valign(Gtk.Align.CENTER)
        ref_da = Gtk.DrawingArea(); ref_da.set_size_request(18, 18); ref_st["da"] = ref_da
        def _draw_ref(w, cr):
            import math
            cr.set_antialias(2); cr.translate(9.0, 9.0); cr.rotate(ref_st["ang"])
            cr.set_source_rgba(0.74, 0.79, 0.77, 0.95); cr.set_line_width(1.75); cr.set_line_cap(1); cr.set_line_join(1)
            r = 5.2
            cr.new_sub_path(); cr.arc(0, 0, r, -2.65, -0.35); cr.stroke()
            ax1, ay1 = r * math.cos(-0.35), r * math.sin(-0.35)
            cr.move_to(ax1 - 2.6, ay1 - 0.3); cr.line_to(ax1, ay1); cr.line_to(ax1 - 0.2, ay1 - 2.6); cr.stroke()
            cr.new_sub_path(); cr.arc(0, 0, r, 0.49, 2.79); cr.stroke()
            ax2, ay2 = r * math.cos(2.79), r * math.sin(2.79)
            cr.move_to(ax2 + 2.6, ay2 + 0.3); cr.line_to(ax2, ay2); cr.line_to(ax2 + 0.2, ay2 + 2.6); cr.stroke()
            return False
        ref_da.connect("draw", _draw_ref); ref_b.add(ref_da)

        def _tick_ref():
            import math
            if not win.get_visible(): ref_st["tid"] = None; return False
            two_pi = 2 * math.pi
            if ref_st["spin"]:
                ref_st["vel"] = min(0.22, ref_st["vel"] + 0.025); ref_st["ang"] = (ref_st["ang"] + ref_st["vel"]) % two_pi
            else:
                rem = (two_pi - ref_st["ang"]) % two_pi
                if rem < 0.03 and ref_st["vel"] <= 0.08:
                    ref_st["ang"] = 0.0; ref_st["vel"] = 0.0; ref_st["tid"] = None
                    if ref_st["da"]: ref_st["da"].queue_draw()
                    return False
                ref_st["vel"] = max(0.05, min(ref_st["vel"] * 0.94, rem * 0.22 + 0.03))
                ref_st["ang"] = (ref_st["ang"] + ref_st["vel"]) % two_pi
            if ref_st["da"]: ref_st["da"].queue_draw()
            return True

        def _on_scan(*a):
            if ref_st["spin"]: return
            ref_st["spin"] = True
            if not ref_st["tid"]: ref_st["tid"] = GLib.timeout_add(16, _tick_ref)
            import threading
            def _bg():
                win._cached_devs = json.loads(sh(f"{SCRIPTS}/bt-menu.py scan") or "[]")
                def _fin():
                    ref_st["spin"] = False
                    if win.get_visible(): render_devs(False)
                    return False
                GLib.idle_add(_fin)
            threading.Thread(target=_bg, daemon=True).start()

        ref_b.connect("clicked", _on_scan)
        if scan:
            GLib.idle_add(_on_scan)
        ohdr.pack_start(olbl, True, True, 0); ohdr.pack_end(ref_b, False, False, 0)
        body_vb.pack_start(ohdr, False, False, 0)
        devs = getattr(win, "_cached_devs", None)
        if devs is None:
            devs = []
            import threading
            def _load_init():
                res = json.loads(sh(f"{SCRIPTS}/bt-menu.py") or "[]")
                win._cached_devs = res
                if win.get_visible():
                    GLib.idle_add(lambda: (render_devs(False), False)[1])
            threading.Thread(target=_load_init, daemon=True).start()
        if not devs:
            nl = Gtk.Label(label=tr("Устройства не найдены")); nl.get_style_context().add_class("pop-sub"); nl.set_xalign(0.0)
            body_vb.pack_start(nl, False, False, 2)

        for d in devs[:8]:
            is_conn = (st["conn_mac"] == d["mac"])
            b = Gtk.Button(); b.get_style_context().add_class("pop-item-active" if (d["connected"] or is_conn) else "pop-item")
            rhb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            ic_slot = Gtk.Box(); ic_slot.set_size_request(26, 26); ic_slot.set_valign(Gtk.Align.CENTER)
            if is_conn:
                sp_da = Gtk.DrawingArea(); sp_da.set_size_request(26, 26); spin_das.append(sp_da)
                dpb = load_pixbuf(_bt_dev_icon(d), 17)
                def draw_spin(w, cr, pb=dpb):
                    import math
                    f = st["fade"]; ph = st["conn_phase"]
                    if pb and f < 0.98:
                        Gdk.cairo_set_source_pixbuf(cr, pb, 4.5, 4.5)
                        cr.paint_with_alpha(1.0 - f)
                    cr.save()
                    sc = 0.78 + 0.22 * f
                    cr.translate(13, 13); cr.scale(sc, sc); cr.translate(-13, -13)
                    cr.arc(13, 13, 12.0, 0, 2 * math.pi)
                    cr.set_source_rgba(acc_rgb[0], acc_rgb[1], acc_rgb[2], 0.18 * f); cr.fill()
                    cr.set_line_width(2.1); cr.set_line_cap(1)
                    cr.arc(13, 13, 8.5, ph, ph + 1.35 * math.pi)
                    cr.set_source_rgba(acc_rgb[0], acc_rgb[1], acc_rgb[2], f); cr.stroke()
                    cr.restore()
                    return False
                sp_da.connect("draw", draw_spin); ic_slot.pack_start(sp_da, True, True, 0)
            elif d["connected"]:
                c_da = Gtk.DrawingArea(); c_da.set_size_request(26, 26)
                is_just = (st["just_conn"] == d["mac"] and st["done_fade"] < 1.0)
                if is_just: spin_das.append(c_da)
                bpb = load_pixbuf(_bt_dev_icon(d), 16)
                def draw_bc(w, cr, pb=bpb, just=is_just):
                    import math
                    df = st["done_fade"] if just else 1.0
                    cr.arc(13, 13, 12.5, 0, 2 * math.pi)
                    cr.set_source_rgba(acc_rgb[0], acc_rgb[1], acc_rgb[2], 0.22 + 0.78 * df); cr.fill()
                    if pb:
                        cr.save()
                        sc = 0.72 + 0.28 * df
                        cr.translate(13, 13); cr.scale(sc, sc); cr.translate(-13, -13)
                        Gdk.cairo_set_source_pixbuf(cr, pb, 5, 5)
                        cr.paint_with_alpha(df)
                        cr.restore()
                    return False
                c_da.connect("draw", draw_bc); ic_slot.pack_start(c_da, True, True, 0)
            else:
                is_disc = (st["just_disc"] == d["mac"] and st["disc_fade"] < 1.0)
                if is_disc:
                    d_da = Gtk.DrawingArea(); d_da.set_size_request(26, 26); spin_das.append(d_da)
                    bpb = load_pixbuf(_bt_dev_icon(d), 17)
                    def draw_dc(w, cr, pb=bpb):
                        import math
                        df = st["disc_fade"]
                        if df < 0.98:
                            cr.arc(13, 13, 12.5, 0, 2 * math.pi)
                            cr.set_source_rgba(acc_rgb[0], acc_rgb[1], acc_rgb[2], 1.0 - df); cr.fill()
                        if pb:
                            Gdk.cairo_set_source_pixbuf(cr, pb, 4.5, 4.5)
                            cr.paint_with_alpha(0.35 + 0.65 * df)
                        return False
                    d_da.connect("draw", draw_dc); ic_slot.pack_start(d_da, True, True, 0)
                else:
                    bic = Gtk.Image.new_from_pixbuf(load_pixbuf(_bt_dev_icon(d), 18))
                    bic.set_halign(Gtk.Align.CENTER); bic.set_valign(Gtk.Align.CENTER); ic_slot.pack_start(bic, True, True, 0)
            rhb.pack_start(ic_slot, False, False, 0)

            tvb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1); tvb.set_valign(Gtk.Align.CENTER)
            nl = Gtk.Label(label=d["name"]); nl.set_xalign(0.0); nl.set_ellipsize(3)
            if d["connected"] or is_conn: nl.get_style_context().add_class("prev-title")
            tvb.pack_start(nl, False, False, 0)
            if d["connected"]:
                sl = Gtk.Label(label=tr("Подключено")); sl.get_style_context().add_class("pop-sub"); sl.set_xalign(0.0)
                tvb.pack_start(sl, False, False, 0)
            rhb.pack_start(tvb, True, True, 0); b.add(rhb)

            def on_dev(w, dev=d):
                if st["conn_mac"]: return
                import threading
                if dev["connected"]:
                    subprocess.Popen(["python3", f"{SCRIPTS}/bt-menu.py", "disconnect", dev["mac"]])
                    GLib.timeout_add(500, lambda m=dev["mac"]: (st.__setitem__("just_disc", m), st.__setitem__("disc_fade", 0.0), render_devs(False), GLib.timeout_add(16, _tick_conn), False)[4])
                else:
                    st["conn_mac"] = dev["mac"]; st["fade"] = 0.0; render_devs(False); GLib.timeout_add(16, _tick_conn)
                    def _bg_c():
                        subprocess.run(["python3", f"{SCRIPTS}/bt-menu.py", "connect", dev["mac"]])
                        def _done():
                            st["just_conn"] = dev["mac"]; st["done_fade"] = 0.0; st["conn_mac"] = None
                            if win.get_visible(): render_devs(False); GLib.timeout_add(16, _tick_conn)
                            return False
                        GLib.idle_add(_done)
                    threading.Thread(target=_bg_c, daemon=True).start()
            b.connect("clicked", on_dev); body_vb.pack_start(b, False, False, 0)
        body_vb.show_all()

    def _anim_sw():
        tgt = 1.0 if sw_state["on"] else 0.0
        diff = tgt - sw_state["anim"]
        if abs(diff) < 0.04: sw_state["anim"] = tgt; sw_da.queue_draw(); return False
        sw_state["anim"] += diff * 0.35; sw_da.queue_draw(); return True

    def on_bt_sw(*a):
        val = not sw_state["on"]; sw_state["on"] = val; GLib.timeout_add(14, _anim_sw)
        subprocess.Popen("rfkill unblock bluetooth 2>/dev/null; bluetoothctl power " + ("on" if val else "off"), shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        GLib.timeout_add(450, lambda: (on_update(), False)[1])
        GLib.timeout_add(650, lambda: (render_devs(False), False)[1])

    sw.connect("clicked", on_bt_sw)
    render_devs(True)

    sep2 = Gtk.Box(); sep2.get_style_context().add_class("pop-sep"); box.pack_start(sep2, False, False, 0)
    pref = Gtk.Button(label=tr("Настройки Bluetooth...")); pref.get_style_context().add_class("mac-foot-btn"); pref.get_child().set_halign(Gtk.Align.START)
    pref.connect("clicked", lambda *a: (close_active_popup(), subprocess.Popen("blueman-manager 2>/dev/null || xfce4-settings-manager &", shell=True)))
    box.pack_start(pref, False, False, 0)
    win.show_all(); win.move(x, y); win.present_with_time(Gdk.CURRENT_TIME)

def open_calendar_popup(btn):
    win, data = create_floating_card(btn, "cal", width=465, align_right=False)
    if not win: return
    box, _, y = data
    top = btn.get_toplevel()
    alloc = btn.get_allocation()
    gw = top.get_window()
    _, win_x, _ = gw.get_origin() if gw else (0, *top.get_position())
    tr_xy = btn.translate_coordinates(top, 0, 0)
    wx = tr_xy[0] if tr_xy else alloc.x
    center_x = win_x + wx + alloc.width // 2
    x = max(win_x + 6, center_x - 245)

    box.set_spacing(8)
    box.set_margin_top(10); box.set_margin_bottom(8)
    box.set_margin_start(12); box.set_margin_end(12)

    import calendar as pycal
    from datetime import date
    _sys.path.insert(0, "/opt/spore/calendar") if "/opt/spore/calendar" not in _sys.path else None
    from calendar_backend import CalendarStore, format_date_human, MONTHS_RU, MONTHS_EN, WDAYS_SHORT_RU, WDAYS_SHORT_EN, get_lang
    from bar_core import get_accent, get_ui_mode

    store = CalendarStore()
    _, acc_rgb = get_accent()
    is_lt = (get_ui_mode() == "light")
    is_ru = (get_lang() == "ru")
    st = {"sel": date.today(), "view": date.today()}

    def hex_to_rgb(h):
        h = (h or "#a855f7").lstrip("#")
        return (int(h[0:2], 16)/255.0, int(h[2:4], 16)/255.0, int(h[4:6], 16)/255.0) if len(h) == 6 else acc_rgb

    def cat_col(cid):
        for c in store.get_categories():
            if c["id"] == cid: return c.get("color", "#a855f7")
        return "#a855f7"

    cols_hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    left_vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    left_vb.set_size_request(228, -1)

    m_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
    m_lbl = Gtk.Label(xalign=0.0); m_lbl.get_style_context().add_class("prev-title")
    b_p = Gtk.Button(label="‹"); b_p.get_style_context().add_class("mac-mute-btn")
    b_t = Gtk.Button(label="•"); b_t.get_style_context().add_class("mac-mute-btn")
    b_n = Gtk.Button(label="›"); b_n.get_style_context().add_class("mac-mute-btn")
    m_hdr.pack_start(m_lbl, True, True, 0)
    m_hdr.pack_end(b_n, False, False, 0); m_hdr.pack_end(b_t, False, False, 0); m_hdr.pack_end(b_p, False, False, 0)
    left_vb.pack_start(m_hdr, False, False, 0)

    cal_da = Gtk.DrawingArea()
    cal_da.set_size_request(228, 178)
    cal_da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)

    def draw_cal(w, cr):
        W, H = float(w.get_allocated_width()), float(w.get_allocated_height())
        cw = W / 7.0
        wdays = WDAYS_SHORT_RU if is_ru else WDAYS_SHORT_EN
        cr.select_font_face("Inter", 0, 0)
        cr.set_font_size(10.5)
        for ci, wd in enumerate(wdays):
            cr.set_source_rgba(0.28, 0.28, 0.32, 0.78) if is_lt else cr.set_source_rgba(0.65, 0.71, 0.68, 0.72)
            ext = cr.text_extents(wd)
            cr.move_to(ci * cw + (cw - ext.width) / 2.0, 12); cr.show_text(wd)

        weeks = pycal.Calendar(firstweekday=0).monthdatescalendar(st["view"].year, st["view"].month)
        top_y = 20.0
        ch = (H - top_y) / max(1, len(weeks))
        for ri, wk in enumerate(weeks):
            for ci, d in enumerate(wk):
                cx = ci * cw + cw / 2.0
                cy = top_y + ri * ch + ch / 2.0 - 2.0
                if d == date.today():
                    cr.set_source_rgb(*acc_rgb)
                    cr.arc(cx, cy, 10.5, 0, 6.2832); cr.fill()
                    cr.set_source_rgb(0.06, 0.07, 0.09)
                elif d == st["sel"]:
                    cr.set_source_rgba(*acc_rgb, 0.22)
                    cr.arc(cx, cy, 10.5, 0, 6.2832); cr.fill()
                    cr.set_source_rgba(*acc_rgb, 0.95)
                    cr.set_line_width(1.3)
                    cr.arc(cx, cy, 10.5, 0, 6.2832); cr.stroke()
                    cr.set_source_rgb(0.11, 0.11, 0.12) if is_lt else cr.set_source_rgb(0.96, 0.98, 0.97)
                elif d.month != st["view"].month:
                    cr.set_source_rgba(0.35, 0.35, 0.40, 0.38) if is_lt else cr.set_source_rgba(0.65, 0.71, 0.68, 0.32)
                else:
                    cr.set_source_rgba(0.11, 0.11, 0.12, 0.94) if is_lt else cr.set_source_rgba(0.90, 0.93, 0.92, 0.92)
                cr.set_font_size(11.5)
                ds = str(d.day)
                ext = cr.text_extents(ds)
                cr.move_to(cx - ext.width / 2.0, cy + 4.0); cr.show_text(ds)

                evs = store.events_for_date(d)
                if evs:
                    dots = evs[:3]
                    sx = cx - (len(dots) - 1) * 3.0
                    for di, ev in enumerate(dots):
                        cr.set_source_rgb(*hex_to_rgb(cat_col(ev.get("category"))))
                        cr.arc(sx + di * 6.0, cy + 12.2, 1.8, 0, 6.2832); cr.fill()
        return False

    cal_da.connect("draw", draw_cal)
    left_vb.pack_start(cal_da, True, True, 0)
    cols_hb.pack_start(left_vb, False, False, 0)

    vsep = Gtk.Box(); vsep.get_style_context().add_class("st-vsep")
    cols_hb.pack_start(vsep, False, False, 0)

    right_vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    day_hdr = Gtk.Label(xalign=0.0); day_hdr.get_style_context().add_class("prev-title")
    right_vb.pack_start(day_hdr, False, False, 0)

    scw = Gtk.ScrolledWindow()
    scw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scw.set_size_request(-1, 134)
    ev_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
    scw.add(ev_list)
    right_vb.pack_start(scw, True, True, 0)

    open_app = Gtk.Button(label="Открыть Календарь →" if is_ru else "Open Calendar →")
    open_app.get_style_context().add_class("pop-accent-btn")
    open_app.connect("clicked", lambda *_: (close_active_popup(), subprocess.Popen(["python3", "/opt/spore/calendar/spore-calendar.py"], start_new_session=True)))
    right_vb.pack_end(open_app, False, False, 0)
    cols_hb.pack_start(right_vb, True, True, 0)
    box.pack_start(cols_hb, True, True, 0)

    def refresh_pop():
        months = MONTHS_RU if is_ru else MONTHS_EN
        m_lbl.set_text(f"{months[st['view'].month - 1]} {st['view'].year}")
        day_hdr.set_text(format_date_human(st["sel"]))
        for ch in ev_list.get_children(): ev_list.remove(ch)
        evs = store.events_for_date(st["sel"], respect_visibility=False)
        if not evs:
            nl = Gtk.Label(label="Нет событий" if is_ru else "No events", xalign=0.0)
            nl.get_style_context().add_class("pop-sub")
            ev_list.pack_start(nl, False, False, 2)
        for ev in evs:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            dot = Gtk.Label(); dot.set_markup(f'<span foreground="{cat_col(ev.get("category"))}">●</span>')
            tm = ("Весь день" if is_ru else "All day") if ev.get("all_day") else ev.get("start_time", "")
            tl = Gtk.Label(xalign=0.0); tl.set_ellipsize(3)
            tl.set_markup(f'<b>{GLib.markup_escape_text(ev["title"])}</b> <span size="small" alpha="65%">{GLib.markup_escape_text(tm)}</span>')
            row.pack_start(dot, False, False, 0); row.pack_start(tl, True, True, 0)
            ev_list.pack_start(row, False, False, 0)
        ev_list.show_all()
        cal_da.queue_draw()

    def on_cal_click(w, ev):
        W, H = float(w.get_allocated_width()), float(w.get_allocated_height())
        weeks = pycal.Calendar(firstweekday=0).monthdatescalendar(st["view"].year, st["view"].month)
        ci = max(0, min(6, int(ev.x // max(1.0, W / 7.0))))
        ri = max(0, min(len(weeks) - 1, int((ev.y - 20.0) // max(1.0, (H - 20.0) / len(weeks)))))
        st["sel"] = weeks[ri][ci]; st["view"] = st["sel"]
        refresh_pop()

    def step_m(delta):
        m = st["view"].month - 1 + delta
        y = st["view"].year + m // 12; m = m % 12 + 1
        st["view"] = date(y, m, 1); refresh_pop()

    cal_da.connect("button-press-event", on_cal_click)
    b_p.connect("clicked", lambda *_: step_m(-1))
    b_t.connect("clicked", lambda *_: (st.update({"sel": date.today(), "view": date.today()}), refresh_pop()))
    b_n.connect("clicked", lambda *_: step_m(1))

    def _recenter(*_a):
        rw = win.get_allocated_width()
        if rw > 10:
            scr_mid = win_x + top.get_allocated_width() // 2
            nx = max(win_x + 6, min(win_x + top.get_allocated_width() - rw - 6, scr_mid - rw // 2 - 7))
            win.move(nx, y)

    win.connect("map-event", lambda *_: (_recenter(), False)[1])
    win.connect("size-allocate", lambda *_: _recenter())
    refresh_pop()
    win.show_all()
    GLib.idle_add(lambda: (_recenter(), False)[1])
    win.present_with_time(Gdk.CURRENT_TIME)

def open_clock_island_popup(btn):
    win, data = create_floating_card(btn, "clock_live", width=310, align_right=False)
    if not win:
        return
    box, _, y = data
    top = btn.get_toplevel()
    alloc = btn.get_allocation()
    gw = top.get_window()
    _, win_x, _ = gw.get_origin() if gw else (0, *top.get_position())
    tr_xy = btn.translate_coordinates(top, 0, 0)
    wx = tr_xy[0] if tr_xy else alloc.x
    center_x = win_x + wx + alloc.width // 2
    x = max(win_x + 6, center_x - 155)

    box.set_spacing(10)
    box.set_margin_top(12); box.set_margin_bottom(12)
    box.set_margin_start(14); box.set_margin_end(14)

    _sys.path.insert(0, "/opt/spore/clock") if "/opt/spore/clock" not in _sys.path else None
    from clock_backend import load_cfg, save_cfg, toggle_timer, delete_timer, timer_remaining, fmt_hms
    from bar_core import get_accent

    _, acc_rgb = get_accent()
    alive = {"ok": True}
    win.connect("destroy", lambda *_: alive.update(ok=False))

    hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    title_lbl = Gtk.Label(label="Таймер", xalign=0.0)
    title_lbl.get_style_context().add_class("prev-title")
    open_btn = Gtk.Button(label="Открыть Часы")
    open_btn.get_style_context().add_class("mac-mute-btn")
    open_btn.connect("clicked", lambda *_: (win.destroy(), subprocess.Popen(["python3", "/opt/spore/clock/spore-clock.py", "timer"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)))
    hdr.pack_start(title_lbl, True, True, 0)
    hdr.pack_start(open_btn, False, False, 0)
    box.pack_start(hdr, False, False, 0)

    mid = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    ring_da = Gtk.DrawingArea()
    ring_da.set_size_request(54, 54)
    mid.pack_start(ring_da, False, False, 0)

    info_vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    info_vb.set_valign(Gtk.Align.CENTER)
    big_lbl = Gtk.Label(xalign=0.0)
    sub_lbl = Gtk.Label(xalign=0.0)
    sub_lbl.get_style_context().add_class("dim-lbl")
    info_vb.pack_start(big_lbl, False, False, 0)
    info_vb.pack_start(sub_lbl, False, False, 0)
    mid.pack_start(info_vb, True, True, 0)
    box.pack_start(mid, False, False, 0)

    ctrl = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    ctrl.set_homogeneous(True)
    b_plus = Gtk.Button(label="+1 мин")
    b_plus.get_style_context().add_class("mac-mute-btn")
    b_pause = Gtk.Button(label="Пауза")
    b_pause.get_style_context().add_class("mac-mute-btn")
    b_stop = Gtk.Button(label="Сброс")
    b_stop.get_style_context().add_class("mac-mute-btn")
    ctrl.pack_start(b_plus, True, True, 0)
    ctrl.pack_start(b_pause, True, True, 0)
    ctrl.pack_start(b_stop, True, True, 0)
    box.pack_start(ctrl, False, False, 0)

    st = {"mode": "timer", "tid": None, "frac": 1.0}

    def _draw_ring(w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        cx, cy, r = W / 2.0, H / 2.0, min(W, H) / 2.0 - 4.0
        cr.set_line_width(4.5); cr.set_line_cap(1)
        cr.set_source_rgba(0.6, 0.6, 0.65, 0.22)
        cr.arc(cx, cy, r, 0, 2 * math.pi); cr.stroke()
        cr.set_source_rgb(*acc_rgb)
        if st["mode"] == "timer":
            if st["frac"] > 0.005:
                cr.arc(cx, cy, r, -math.pi / 2.0, -math.pi / 2.0 + 2 * math.pi * st["frac"]); cr.stroke()
        else:
            ang = (time.time() * 2 * math.pi) % (2 * math.pi) - math.pi / 2.0
            cr.move_to(cx, cy); cr.line_to(cx + math.cos(ang) * (r - 2), cy + math.sin(ang) * (r - 2)); cr.stroke()

    ring_da.connect("draw", _draw_ring)

    def _on_plus(_):
        if st["mode"] == "timer" and st["tid"]:
            cfg = load_cfg()
            for t in cfg.get("timers", []):
                if t["id"] == st["tid"]:
                    t["total"] = int(t.get("total", 0)) + 60
                    if t.get("running"):
                        t["end_ts"] = float(t["end_ts"]) + 60.0
                    else:
                        t["remaining"] = float(t.get("remaining", 0.0)) + 60.0
            save_cfg(cfg)

    def _on_pause(_):
        if st["mode"] == "timer" and st["tid"]:
            toggle_timer(st["tid"])
        elif st["mode"] == "sw":
            cfg = load_cfg()
            sw = cfg.get("stopwatch", {})
            now = time.time()
            if sw.get("running"):
                sw["elapsed"] = float(sw.get("elapsed", 0.0)) + (now - float(sw.get("start_ts", now)))
                sw["running"] = False
            else:
                sw["start_ts"] = now
                sw["running"] = True
            cfg["stopwatch"] = sw
            save_cfg(cfg)

    def _on_stop(_):
        if st["mode"] == "timer" and st["tid"]:
            delete_timer(st["tid"])
        elif st["mode"] == "sw":
            cfg = load_cfg()
            cfg["stopwatch"] = {"running": False, "elapsed": 0.0, "start_ts": 0.0}
            save_cfg(cfg)
        win.destroy()

    b_plus.connect("clicked", _on_plus)
    b_pause.connect("clicked", _on_pause)
    b_stop.connect("clicked", _on_stop)

    def _refresh():
        if not alive["ok"]:
            return False
        cfg = load_cfg()
        timers = cfg.get("timers", [])
        sw = cfg.get("stopwatch", {})
        if timers:
            t = min(timers, key=lambda x: timer_remaining(x))
            rem = timer_remaining(t)
            st.update(mode="timer", tid=t["id"], frac=max(0.0, min(1.0, rem / max(1.0, float(t.get("total", 1))))))
            title_lbl.set_text(f"Таймер ({len(timers)})" if len(timers) > 1 else "Таймер")
            big_lbl.set_markup(f'<span font_features="tnum" size="xx-large" weight="600">{fmt_hms(rem)}</span>')
            eta = datetime.datetime.fromtimestamp(t["end_ts"]).strftime("%H:%M") if t.get("running") else "На паузе"
            sub_lbl.set_text(f"из {fmt_hms(t['total'])} · до {eta}" if t.get("running") else "На паузе")
            b_plus.set_visible(True)
            b_pause.set_label("Пауза" if t.get("running") else "Пуск")
        elif sw.get("running") or float(sw.get("elapsed", 0.0)) > 0.0:
            now = time.time()
            el = float(sw.get("elapsed", 0.0)) + ((now - float(sw.get("start_ts", now))) if sw.get("running") else 0.0)
            st.update(mode="sw", tid=None, frac=1.0)
            title_lbl.set_text("Секундомер")
            big_lbl.set_markup(f'<span font_features="tnum" size="xx-large" weight="600">{int(el//60):02d}:{el%60:05.2f}</span>')
            sub_lbl.set_text("Идёт отсчёт в фоне" if sw.get("running") else "На паузе")
            b_plus.set_visible(False)
            b_pause.set_label("Пауза" if sw.get("running") else "Пуск")
        else:
            win.destroy()
            return False
        ring_da.queue_draw()
        return True

    _refresh()
    GLib.timeout_add(100, _refresh)
    win.show_all()
    win.move(x, y)
