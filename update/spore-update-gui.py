#!/usr/bin/env python3
import os, sys, json, time, shutil, tempfile, threading, subprocess, gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib

ETC_CFG = "/etc/spore/update.json"
OPT_DIR = "/opt/spore"
LANG_FILE = os.path.expanduser("~/.config/spore/lang.json")

TXT = {
    "ru": {
        "title": "Обновление SPORE OS",
        "avail": "Доступна новая версия SPORE OS",
        "uptodate": "Установлена актуальная версия",
        "whats_new": "Что нового в этом выпуске:",
        "btn_upd": "Обновить",
        "btn_later": "Позже",
        "installing": "Загрузка и установка обновления...",
        "done_h": "Обновление установлено!",
        "done_warn": "Чтобы все изменения вступили в силу, необходимо перезагрузить компьютер.\nВы можете перезагрузить его сейчас или остаться в системе и перезагрузиться позже.",
        "btn_reb": "Перезагрузить сейчас",
        "btn_stay": "Перезагрузить позже"
    },
    "en": {
        "title": "SPORE OS Update",
        "avail": "New SPORE OS version available",
        "uptodate": "Your system is up to date",
        "whats_new": "What's new in this release:",
        "btn_upd": "Update",
        "btn_later": "Later",
        "installing": "Downloading and installing update...",
        "done_h": "Update Installed!",
        "done_warn": "A system restart is required for all changes to take effect.\nYou can restart now or stay in your session and reboot later.",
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

class UpdateWindow(Gtk.Window):
    def __init__(self, demo_mode=False):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.lang = get_lang()
        self.t = TXT[self.lang]
        self.demo = demo_mode
        self.info = None

        self.set_title(self.t["title"])
        self.set_default_size(460, 340)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)

        css = Gtk.CssProvider()
        css.load_from_data(b"""
        window { background: #12151b; color: #eef2f0; font-family: "IBM Plex Sans", sans-serif; }
        .card { background: #181c24; border: 1px solid #282e3b; border-radius: 12px; padding: 14px; }
        .ver-badge { background: rgba(126, 195, 11, 0.16); color: #a3ff12; border-radius: 7px; padding: 4px 10px; font-family: "IBM Plex Mono", monospace; font-weight: 700; }
        .warn-box { background: rgba(235, 160, 40, 0.12); border: 1px solid rgba(235, 160, 40, 0.35); border-radius: 10px; padding: 12px; color: #f6c46a; }
        button { background: #202530; color: #eef2f0; border: 1px solid #303746; border-radius: 9px; padding: 8px 18px; font-weight: 600; }
        button:hover { background: #29303e; }
        button.ok { background: #7ec30b; color: #0a0c0e; border-color: #93e014; font-weight: 700; }
        button.ok:hover { background: #93e014; }
        progressbar trough { min-height: 10px; border-radius: 5px; background: #1e232d; }
        progressbar progress { min-height: 10px; border-radius: 5px; background: #7ec30b; }
        """)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT, transition_duration=220)
        self.add(self.stack)

        # Экран 1: Описание новой версии и кнопка «Обновить»
        p1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        p1.set_margin_top(20); p1.set_margin_bottom(18); p1.set_margin_start(22); p1.set_margin_end(22)
        self.hdr_lbl = Gtk.Label(xalign=0); self.hdr_lbl.set_markup(f"<span size='x-large' weight='bold'>{self.t['avail']}</span>")
        self.ver_lbl = Gtk.Label(xalign=0); self.ver_lbl.get_style_context().add_class("ver-badge"); self.ver_lbl.set_halign(Gtk.Align.START)
        sub_lbl = Gtk.Label(label=self.t["whats_new"], xalign=0)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); card.get_style_context().add_class("card")
        sw = Gtk.ScrolledWindow(); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sw.set_min_content_height(130)
        self.chg_lbl = Gtk.Label(xalign=0, yalign=0); self.chg_lbl.set_line_wrap(True); self.chg_lbl.set_max_width_chars(46)
        sw.add(self.chg_lbl); card.pack_start(sw, True, True, 0)

        row1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_later = Gtk.Button(label=self.t["btn_later"]); btn_later.connect("clicked", lambda *_: self.destroy())
        self.btn_upd = Gtk.Button(label=self.t["btn_upd"]); self.btn_upd.get_style_context().add_class("ok")
        self.btn_upd.connect("clicked", self._start_install)
        row1.pack_end(self.btn_upd, False, False, 0); row1.pack_end(btn_later, False, False, 0)

        for w in (self.hdr_lbl, self.ver_lbl, sub_lbl, card): p1.pack_start(w, False, False, 0)
        p1.pack_end(row1, False, False, 0)
        self.stack.add_named(p1, "info")

        # Экран 2: Идёт обновление...
        p2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        p2.set_valign(Gtk.Align.CENTER); p2.set_margin_start(28); p2.set_margin_end(28)
        self.inst_lbl = Gtk.Label(xalign=0); self.inst_lbl.set_markup(f"<span size='large' weight='bold'>{self.t['installing']}</span>")
        self.pb = Gtk.ProgressBar(show_text=True)
        self.step_lbl = Gtk.Label(label="...", xalign=0)
        p2.pack_start(self.inst_lbl, False, False, 0); p2.pack_start(self.pb, False, False, 0); p2.pack_start(self.step_lbl, False, False, 0)
        self.stack.add_named(p2, "progress")

        # Экран 3: Готово! Предупреждение + Перезагрузить сейчас / позже
        p3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        p3.set_margin_top(22); p3.set_margin_bottom(18); p3.set_margin_start(22); p3.set_margin_end(22)
        done_h = Gtk.Label(xalign=0); done_h.set_markup(f"<span size='x-large' weight='bold' foreground='#a3ff12'>✓ {self.t['done_h']}</span>")
        warn_l = Gtk.Label(label=self.t["done_warn"], xalign=0); warn_l.set_line_wrap(True); warn_l.set_max_width_chars(46)
        warn_l.get_style_context().add_class("warn-box")

        row3 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_stay = Gtk.Button(label=self.t["btn_stay"]); btn_stay.connect("clicked", lambda *_: self.destroy())
        btn_reb = Gtk.Button(label=self.t["btn_reb"]); btn_reb.get_style_context().add_class("ok")
        btn_reb.connect("clicked", self._do_reboot)
        row3.pack_end(btn_reb, False, False, 0); row3.pack_end(btn_stay, False, False, 0)

        p3.pack_start(done_h, False, False, 0); p3.pack_start(warn_l, False, False, 0); p3.pack_end(row3, False, False, 0)
        self.stack.add_named(p3, "done")

        self.connect("destroy", Gtk.main_quit)
        threading.Thread(target=self._load_info, daemon=True).start()

    def _load_info(self):
        if self.demo:
            data = {"current": "0.0.2", "remote": "0.0.2.1", "update_available": True, "manifest": {"changelog_ru": "• Улучшена стабильность панели SPORE Canopy\n• Исправлена скорость отклика меню Пуск\n• Оптимизировано потребление оперативной памяти", "changelog_en": "• Improved SPORE Canopy panel stability\n• Faster Start Menu response\n• Optimized RAM usage"}}
        else:
            out = subprocess.check_output(["python3", f"{OPT_DIR}/update/spore-update.py", "--check"], text=True)
            data = json.loads(out)
        self.info = data
        def _ui():
            m = data.get("manifest", {})
            chg = m.get(f"changelog_{self.lang}") or m.get("changelog_ru") or "—"
            self.ver_lbl.set_text(f"v{data.get('current', '0.0.2')}  →  v{data.get('remote', '0.0.2')}")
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
                subprocess.run(["pkexec", "python3", f"{OPT_DIR}/update/spore-update.py", "--force", "--no-reload"], check=True)
                self._set_prog(1.0, "Готово" if self.lang == "ru" else "Done")
            time.sleep(0.3)
            GLib.idle_add(lambda: self.stack.set_visible_child_name("done"))
        except Exception as e:
            GLib.idle_add(lambda: self.step_lbl.set_markup(f"<span foreground='#ff6b6b'>Ошибка: {e}</span>"))

    def _do_reboot(self, _btn):
        if not self.demo:
            subprocess.Popen(["systemctl", "reboot"])
        self.destroy()

if __name__ == "__main__":
    w = UpdateWindow(demo_mode=("--demo" in sys.argv))
    w.show_all()
    Gtk.main()
