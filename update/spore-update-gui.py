#!/usr/bin/env python3
import os, sys, json, time, threading, subprocess, gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib

OPT_DIR = "/opt/spore"
LANG_FILE = os.path.expanduser("~/.config/spore/lang.json")

TXT = {
    "ru": {
        "title": "Центр обновлений SPORE OS",
        "badge": "ОБНОВЛЕНИЕ СИСТЕМЫ",
        "avail": "Доступна новая версия SPORE OS",
        "uptodate": "Установлена актуальная версия",
        "whats_new": "Что нового в этом выпуске:",
        "btn_upd": "Обновить сейчас",
        "btn_later": "Напомнить позже",
        "installing": "Установка обновления SPORE OS",
        "inst_sub": "Не выключайте питание компьютера до завершения процесса.",
        "done_h": "Обновление установлено",
        "done_warn": "Для применения всех изменений требуется перезагрузка.\nВы можете перезагрузить компьютер прямо сейчас или остаться в системе и перезагрузиться позже вручную.",
        "btn_reb": "Перезагрузить сейчас",
        "btn_stay": "Перезагрузить позже"
    },
    "en": {
        "title": "SPORE OS Update Center",
        "badge": "SYSTEM UPDATE",
        "avail": "New SPORE OS version available",
        "uptodate": "Your system is up to date",
        "whats_new": "What's new in this release:",
        "btn_upd": "Update Now",
        "btn_later": "Remind Later",
        "installing": "Installing SPORE OS Update",
        "inst_sub": "Please do not turn off your computer until complete.",
        "done_h": "Update Installed",
        "done_warn": "A system restart is required for all changes to take effect.\nYou can restart your computer right now or stay in your session and reboot later.",
        "btn_reb": "Restart Now",
        "btn_stay": "Restart Later"
    }
}

def get_lang():
    try:
        if os.path.exists(LANG_FILE):
            l = json.load(open(LANG_FILE, encoding="utf-8")).get("lang", "ru")
            return l if l in ("ru", "en") else "en"
    except Exception:
        pass
    return "ru"

def make_spore_logo(sz=40):
    da = Gtk.DrawingArea()
    da.set_size_request(sz, sz)
    def _draw(_w, cr):
        s = sz / 36.0
        cr.set_source_rgb(0.494, 0.765, 0.043); cr.arc(13*s, 19*s, 9.2*s, 0, 6.283); cr.fill()
        cr.set_source_rgb(0.88, 0.92, 0.90); cr.arc(25*s, 9.5*s, 4.8*s, 0, 6.283); cr.fill()
        cr.arc(27*s, 26.5*s, 3.6*s, 0, 6.283); cr.fill()
    da.connect("draw", _draw)
    return da

class UpdateWindow(Gtk.Window):
    def __init__(self, demo_mode=False):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.lang = get_lang()
        self.t = TXT[self.lang]
        self.demo = demo_mode

        self.set_title(self.t["title"])
        self.set_default_size(540, 410)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)

        css = Gtk.CssProvider()
        css.load_from_data(b"""
        window { background: #101318; color: #eef2f0; font-family: "IBM Plex Sans", "Inter", sans-serif; }
        .card { background: #171b23; border: 1px solid #262d3a; border-radius: 14px; padding: 16px 18px; }
        .badge { background: rgba(126, 195, 11, 0.14); color: #a3ff12; border-radius: 6px; padding: 3px 9px; font-size: 10px; font-weight: 800; letter-spacing: 0.7px; }
        .ver-pill { background: #1d222c; color: #a3ff12; border: 1px solid #2f3848; border-radius: 8px; padding: 5px 12px; font-family: "IBM Plex Mono", monospace; font-size: 13px; font-weight: 700; }
        .muted { color: #8c96a6; font-size: 13px; }
        .chg-text { color: #dce3ea; font-size: 14px; }
        .warn-box { background: rgba(235, 160, 40, 0.11); border: 1px solid rgba(235, 160, 40, 0.36); border-radius: 12px; padding: 14px 16px; color: #f6c46a; font-size: 13.5px; }
        button { background: #1c212b; color: #eef2f0; border: 1px solid #2d3545; border-radius: 10px; padding: 10px 20px; font-weight: 600; font-size: 13.5px; }
        button:hover { background: #252b38; }
        button.ok { background: #7ec30b; color: #0a0c0e; border-color: #93e014; font-weight: 700; }
        button.ok:hover { background: #93e014; }
        progressbar trough { min-height: 12px; border-radius: 6px; background: #1c212b; }
        progressbar progress { min-height: 12px; border-radius: 6px; background: #7ec30b; }
        """)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=220)
        self.add(self.stack)

        # Экран 1: Информация о релизе
        p1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        p1.set_margin_top(24); p1.set_margin_bottom(22); p1.set_margin_start(26); p1.set_margin_end(26)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        hdr.pack_start(make_spore_logo(42), False, False, 0)
        vbox_h = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        b_lbl = Gtk.Label(label=self.t["badge"]); b_lbl.set_halign(Gtk.Align.START); b_lbl.get_style_context().add_class("badge")
        self.hdr_lbl = Gtk.Label(xalign=0); self.hdr_lbl.set_markup(f"<span size='x-large' weight='bold'>{self.t['avail']}</span>")
        vbox_h.pack_start(b_lbl, False, False, 0); vbox_h.pack_start(self.hdr_lbl, False, False, 0)
        hdr.pack_start(vbox_h, True, True, 0)
        p1.pack_start(hdr, False, False, 0)

        ver_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.ver_lbl = Gtk.Label(label="v0.0.2  →  ..."); self.ver_lbl.get_style_context().add_class("ver-pill")
        ver_row.pack_start(self.ver_lbl, False, False, 0)
        p1.pack_start(ver_row, False, False, 0)

        sub_lbl = Gtk.Label(label=self.t["whats_new"], xalign=0); sub_lbl.get_style_context().add_class("muted")
        p1.pack_start(sub_lbl, False, False, 0)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); card.get_style_context().add_class("card")
        sw = Gtk.ScrolledWindow(); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sw.set_min_content_height(155)
        self.chg_lbl = Gtk.Label(xalign=0, yalign=0); self.chg_lbl.set_line_wrap(True); self.chg_lbl.set_max_width_chars(54)
        self.chg_lbl.get_style_context().add_class("chg-text")
        sw.add(self.chg_lbl); card.pack_start(sw, True, True, 0)
        p1.pack_start(card, True, True, 0)

        self.chk_void = Gtk.CheckButton(label="Обновить системные пакеты Void Linux (xbps)" if self.lang == "ru" else "Update Void Linux system packages (xbps)")
        self.chk_void.set_active(True)
        p1.pack_start(self.chk_void, False, False, 0)
        row1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_later = Gtk.Button(label=self.t["btn_later"]); btn_later.connect("clicked", lambda *_: self.destroy())
        self.btn_upd = Gtk.Button(label=self.t["btn_upd"]); self.btn_upd.get_style_context().add_class("ok")
        self.btn_upd.connect("clicked", self._start_install)
        row1.pack_end(self.btn_upd, False, False, 0); row1.pack_end(btn_later, False, False, 0)
        p1.pack_end(row1, False, False, 0)
        self.stack.add_named(p1, "info")

        # Экран 2: Установка
        p2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        p2.set_valign(Gtk.Align.CENTER); p2.set_margin_start(36); p2.set_margin_end(36)
        p2_logo = make_spore_logo(48); p2_logo.set_halign(Gtk.Align.START)
        inst_h = Gtk.Label(xalign=0); inst_h.set_markup(f"<span size='x-large' weight='bold'>{self.t['installing']}</span>")
        inst_s = Gtk.Label(label=self.t["inst_sub"], xalign=0); inst_s.get_style_context().add_class("muted")
        self.pb = Gtk.ProgressBar(show_text=True)
        self.step_lbl = Gtk.Label(label="...", xalign=0); self.step_lbl.get_style_context().add_class("muted")
        for w in (p2_logo, inst_h, inst_s, self.pb, self.step_lbl): p2.pack_start(w, False, False, 0)
        self.stack.add_named(p2, "progress")

        # Экран 3: Готово + Предупреждение о перезагрузке
        p3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        p3.set_margin_top(28); p3.set_margin_bottom(22); p3.set_margin_start(28); p3.set_margin_end(28)

        ok_badge = Gtk.DrawingArea(); ok_badge.set_size_request(52, 52); ok_badge.set_halign(Gtk.Align.START)
        def _draw_ok(_w, cr):
            cr.set_source_rgba(0.494, 0.765, 0.043, 0.16); cr.arc(26, 26, 25, 0, 6.283); cr.fill()
            cr.set_source_rgb(0.639, 1.0, 0.071); cr.set_line_width(3.4); cr.set_line_cap(1)
            cr.move_to(16, 26); cr.line_to(23, 33); cr.line_to(37, 19); cr.stroke()
        ok_badge.connect("draw", _draw_ok)

        done_h = Gtk.Label(xalign=0); done_h.set_markup(f"<span size='xx-large' weight='bold'>{self.t['done_h']}</span>")
        warn_l = Gtk.Label(label=self.t["done_warn"], xalign=0); warn_l.set_line_wrap(True); warn_l.set_max_width_chars(54)
        warn_l.get_style_context().add_class("warn-box")

        row3 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_stay = Gtk.Button(label=self.t["btn_stay"]); btn_stay.connect("clicked", lambda *_: self.destroy())
        btn_reb = Gtk.Button(label=self.t["btn_reb"]); btn_reb.get_style_context().add_class("ok")
        btn_reb.connect("clicked", self._do_reboot)
        row3.pack_end(btn_reb, False, False, 0); row3.pack_end(btn_stay, False, False, 0)

        p3.pack_start(ok_badge, False, False, 0); p3.pack_start(done_h, False, False, 0)
        p3.pack_start(warn_l, False, False, 0); p3.pack_end(row3, False, False, 0)
        self.stack.add_named(p3, "done")

        self.connect("destroy", Gtk.main_quit)
        threading.Thread(target=self._load_info, daemon=True).start()

    def _load_info(self):
        if self.demo:
            data = {"current": "0.0.2", "remote": "0.0.2.1", "update_available": True, "manifest": {"changelog_ru": "• Улучшена стабильность панели SPORE Canopy\n• Ускорен запуск центра уведомлений и меню «Пуск»\n• Оптимизировано потребление оперативной памяти\n• Исправлены мелкие визуальные недочёты интерфейса", "changelog_en": "• Improved SPORE Canopy panel stability\n• Faster Notification Center and Start Menu startup\n• Optimized system RAM usage\n• Minor UI polish and bug fixes"}}
        else:
            out = subprocess.check_output(["python3", f"{OPT_DIR}/update/spore-update.py", "--check"], text=True)
            data = json.loads(out)
        def _ui():
            m = data.get("manifest", {})
            chg = m.get(f"changelog_{self.lang}") or m.get("changelog_ru") or "—"
            cn = m.get("codename", ""); suffix = f" ({cn})" if cn else ""; self.ver_lbl.set_text(f"v{data.get('current', '0.0.2')}   →   v{data.get('remote', '0.0.2')}{suffix}")
            self.chg_lbl.set_text(chg)
            if not data.get("update_available") and not self.demo:
                self.hdr_lbl.set_markup(f"<span size='x-large' weight='bold'>{self.t['uptodate']}</span>")
                self.btn_upd.set_sensitive(False)
        GLib.idle_add(_ui)

    def _set_prog(self, frac, msg):
        GLib.idle_add(lambda: (self.pb.set_fraction(frac), self.pb.set_text(f"{int(frac*100)}%"), self.step_lbl.set_text(msg)))

    def _start_install(self, _btn):
        self.stack.set_visible_child_name("progress")
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        try:
            self._set_prog(0.25, "Подключение к репозиторию SPORE OS..." if self.lang == "ru" else "Connecting to SPORE OS repository...")
            if self.demo:
                time.sleep(0.8); self._set_prog(0.65, "Установка компонентов..." if self.lang == "ru" else "Installing components...")
                time.sleep(0.8); self._set_prog(1.0, "Готово" if self.lang == "ru" else "Done")
            else:
                self._set_prog(0.55, "Скачивание и обновление системных файлов..." if self.lang == "ru" else "Downloading and applying update...")
                cmd = ["pkexec", "python3", f"{OPT_DIR}/update/spore-update.py", "--force"]
                if not self.chk_void.get_active(): cmd.append("--no-void")
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                for line in proc.stdout:
                    if line.startswith("STEP:"):
                        _, pct, msg = line.strip().split(":", 2)
                        self._set_prog(int(pct) / 100.0, msg)
                if proc.wait() != 0: raise RuntimeError("Update process failed")
                self._set_prog(1.0, "Готово" if self.lang == "ru" else "Done")
            time.sleep(0.3)
            GLib.idle_add(lambda: self.stack.set_visible_child_name("done"))
        except Exception as e:
            GLib.idle_add(lambda: self.step_lbl.set_markup(f"<span foreground='#ff6b6b'>Ошибка: {e}</span>"))

    def _do_reboot(self, _btn):
        if not self.demo: subprocess.Popen(["systemctl", "reboot"])
        self.destroy()

if __name__ == "__main__":
    w = UpdateWindow(demo_mode=("--demo" in sys.argv)); w.show_all(); Gtk.main()
