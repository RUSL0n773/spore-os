#!/usr/bin/env python3
import os, sys, json, time, shutil, threading, subprocess, gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib

DRY_RUN = ("--dry-run" in sys.argv) or (os.geteuid() != 0)

TXT = {
    "ru": {
        "title": "Установка SPORE OS v0.0.2",
        "steps": ["1. Язык", "2. Внимание", "3. Диск", "4. Профиль", "5. Система", "6. Установка", "7. Готово"],
        "p0_h": "Добро пожаловать в SPORE OS v0.0.2",
        "p0_s": "Поддерживаются только Русский и English. Выбор определит язык всей ОС и приложений SPORE.",
        "alpha_h": "⚠ ВНИМАНИЕ: ЭТО НЕ СТАБИЛЬНАЯ СИСТЕМА ⚠",
        "enter_hint": "[ ЕСЛИ ВЫ ТОЧНО ЗНАЕТЕ, ЧТО ДЕЛАЕТЕ — НАЖМИТЕ ENTER ]\n(ESC — вернуться к выбору языка)",
        "alpha_warn": "!!! КРИТИЧЕСКОЕ ПРЕДУПРЕЖДЕНИЕ // SPORE OS ALPHA v0.0.2 !!!\n\nВЫ ЗАПУСТИЛИ УСТАНОВЩИК РАННЕЙ ЭКСПЕРИМЕНТАЛЬНОЙ СБОРКИ.\n\n• ВЫБРАННЫЙ ВАМИ ЖЁСТКИЙ ДИСК БУДЕТ ПОЛНОСТЬЮ УНИЧТОЖЕН И ОТФОРМАТИРОВАН.\n• ВОЗМОЖНЫ КРИТИЧЕСКИЕ СБОИ, БАГИ ИНТЕРФЕЙСА И ПОТЕРЯ ЛИЧНЫХ ФАЙЛОВ.\n• РАЗРАБОТЧИК НЕ НЕСЁТ ОТВЕТСТВЕННОСТИ ЗА ВАШЕ ЖЕЛЕЗО И ДАННЫЕ.\n\nОДУМАЙТЕСЬ, ПРЕЖДЕ ЧЕМ ПРОДОЛЖИТЬ. ЕСЛИ НЕ УВЕРЕНЫ — ЗАКРОЙТЕ ОКНО СЕЙЧАС (ESC).",
        "p1_h": "Выберите диск для установки",
        "p1_w": "Внимание: выбранный диск будет полностью очищен (GPT + ext4).",
        "ref": "Обновить",
        "p2_h": "Создание пользователя",
        "full": "Имя:", "user": "Логин (латиницей):", "pwd": "Пароль:",
        "host": "Имя ПК:", "tz": "Часовой пояс:",
        "auto": "Бесшовный вход со Spore Lock",
        "back": "Назад", "next": "Далее", "inst": "Установить", "reb": "Перезагрузить", "cls": "Закрыть",
        "p3s_h": "Настройка оборудования и системы", "gpu_l": "Обнаруженная видеокарта:",
        "nv_chk": "Установить проприетарный драйвер NVIDIA (требуется интернет)",
        "kb_l": "Переключение раскладки (EN/RU):", "swap_l": "Файл подкачки (Swap):",
        "swap_opts": ["Без файла подкачки", "2 ГБ (рекомендуется)", "4 ГБ (для тяжёлых задач)"],
        "p3_h": "Установка SPORE OS v0.0.2...", "log_btn": "Подробный журнал установки",
        "p4_h": "SPORE OS v0.0.2 установлена!",
        "p4_s": "Извлеките носитель и перезагрузите ПК.",
        "err_d": "Выберите диск.",
        "err_u": "Введите логин (строчные латинские) и пароль.",
        "dry": "ТЕСТОВЫЙ РЕЖИМ (--dry-run): изменения на диск не записываются",
        "res_warn": "Внимание: разрешение экрана ниже минимального (1024×764). Система может работать нестабильно."
    },
    "en": {
        "title": "Install SPORE OS v0.0.2",
        "steps": ["1. Language", "2. Warning", "3. Disk", "4. Profile", "5. System", "6. Installing", "7. Done"],
        "p0_h": "Welcome to SPORE OS v0.0.2",
        "p0_s": "Only Russian and English are supported. Sets the language for the OS and all SPORE apps.",
        "alpha_h": "⚠ WARNING: UNSTABLE ALPHA SOFTWARE ⚠",
        "enter_hint": "[ IF YOU KNOW WHAT YOU ARE DOING — PRESS ENTER ]\n(ESC — return to language selection)",
        "alpha_warn": "!!! CRITICAL WARNING // SPORE OS ALPHA v0.0.2 !!!\n\nYOU ARE ABOUT TO INSTALL AN EARLY EXPERIMENTAL ALPHA BUILD.\n\n• YOUR TARGET DRIVE AND ALL PARTITIONS WILL BE COMPLETELY WIPED.\n• SYSTEM CRASHES, BUGS, AND PERMANENT DATA LOSS MAY OCCUR.\n• PROCEED STRICTLY AT YOUR OWN RISK. NO WARRANTY PROVIDED.\n\nTHINK TWICE BEFORE CONTINUING. CLOSE THIS WINDOW NOW IF UNSURE (ESC).",
        "p1_h": "Select Target Drive",
        "p1_w": "Warning: the selected drive will be completely erased (GPT + ext4).",
        "ref": "Refresh",
        "p2_h": "Create User Account",
        "full": "Full Name:", "user": "Username (lowercase):", "pwd": "Password:",
        "host": "Hostname:", "tz": "Timezone:",
        "auto": "Seamless login with Spore Lock",
        "back": "Back", "next": "Next", "inst": "Install", "reb": "Reboot Now", "cls": "Close",
        "p3s_h": "Hardware &amp; System Configuration", "gpu_l": "Detected Graphics:",
        "nv_chk": "Install proprietary NVIDIA driver (internet required)",
        "kb_l": "Keyboard layout switch (EN/RU):", "swap_l": "Swap file:",
        "swap_opts": ["No swap file", "2 GB (recommended)", "4 GB (heavy workloads)"],
        "p3_h": "Installing SPORE OS v0.0.2...", "log_btn": "Detailed installation log",
        "p4_h": "SPORE OS v0.0.2 Installed!",
        "p4_s": "Remove media and restart your computer.",
        "err_d": "Select a drive.",
        "err_u": "Enter a lowercase username and password.",
        "dry": "TEST MODE (--dry-run): no changes written to disk",
        "res_warn": "Warning: screen resolution is below minimum (1024×764). The system may run unstably."
    }
}

KB_OPTIONS = [
    ("Alt + Shift", "grp:alt_shift_toggle"),
    ("Ctrl + Shift", "grp:ctrl_shift_toggle"),
    ("Super + Space", "grp:win_space_toggle")
]

def play_warn_beep():
    def _worker():
        try:
            import math, struct, wave
            wav_p = "/tmp/spore_warn_beep.wav"
            sr, dur, freq = 44100, 2.0, 880.0
            n = int(sr * dur)
            with wave.open(wav_p, "w") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sr)
                frames = bytearray()
                for i in range(n):
                    t = i / sr
                    sq = 1.0 if math.sin(2.0 * math.pi * freq * t) >= 0 else -1.0
                    val = int(32767 * 0.045 * sq)
                    frames += struct.pack("<h", val)
                wf.writeframes(frames)
            for player in (["pw-play", wav_p], ["paplay", wav_p], ["aplay", "-q", wav_p]):
                if shutil.which(player[0]):
                    subprocess.run(player, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    break
        except Exception:
            pass
    threading.Thread(target=_worker, daemon=True).start()

def detect_gpu():
    try:
        out = subprocess.check_output(["lspci"], text=True, stderr=subprocess.DEVNULL)
        gpus, has_nv = [], False
        for line in out.splitlines():
            if any(k in line for k in ("VGA compatible controller", "3D controller", "Display controller")):
                desc = line.split(":", 2)[-1].strip()
                gpus.append(desc)
                if "nvidia" in desc.lower():
                    has_nv = True
        return (", ".join(gpus) if gpus else "Generic VESA / Framebuffer"), has_nv
    except Exception:
        return "Generic Graphics", False

def get_disks():
    try:
        out = json.loads(subprocess.check_output(["lsblk", "-J", "-b", "-o", "NAME,SIZE,TYPE,MODEL"], text=True))
        res = []
        for d in out.get("blockdevices", []):
            if d.get("type") == "disk" and not d["name"].startswith(("loop", "zram", "sr", "fd")):
                gb = round(int(d["size"]) / (1024 ** 3), 1)
                mdl = (d.get("model") or "Disk").strip()
                res.append({"path": f"/dev/{d['name']}", "label": f"/dev/{d['name']} — {mdl} ({gb} GB)"})
        return res
    except Exception:
        return []

class Installer(Gtk.Window):
    def __init__(self):
        super().__init__()
        if shutil.which('xsetroot'):
            subprocess.Popen(['xsetroot', '-cursor_name', 'left_ptr'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)
        self.lang, self.step, self.disks = "ru", 0, []
        self._last_layout_mode = None
        self.gpu_desc, self.has_nv = detect_gpu()
        mon = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        geo = mon.get_geometry() if mon else None
        sw, sh = (geo.width, geo.height) if geo else (1280, 720)
        self.low_res = (sw < 1024 or sh < 764)
        self.set_default_size(sw, sh)
        self.set_decorated(False)
        self.fullscreen()

        css = Gtk.CssProvider()
        css.load_from_data(b"""
        window { background: #101216; color: #eef2f0; font-family: "IBM Plex Sans", "Inter", sans-serif; }
        .side { background: #0b0d10; border-right: 1px solid #1d2129; border-radius: 14px; padding: 14px 10px; }
        .brand-box { padding: 4px 8px 14px 8px; }
        .st { color: #7c8594; padding: 10px 12px; border-radius: 10px; font-size: 13px; }
        .st-act { background: rgba(126, 195, 11, 0.15); color: #a3ff12; font-weight: 700; border-left: 3px solid #7ec30b; }
        .card { background: #161920; border: 1px solid #242934; border-radius: 12px; padding: 18px; }
        entry, combobox button { background: #1d2129; color: #eef2f0; border: 1px solid #2e3442; border-radius: 9px; padding: 8px 12px; }
        entry:focus, combobox button:focus { border-color: #7ec30b; }
        button { background: #1e232c; color: #eef2f0; border: 1px solid #2d3442; border-radius: 9px; padding: 9px 18px; font-weight: 600; }
        button:hover { background: #262c37; }
        button.ok { background: #7ec30b; color: #0a0c0e; border-color: #93e014; font-weight: 700; }
        button.ok:hover { background: #93e014; }
        .danger-box { background: #000000; border: 4px solid #ff1e1e; border-radius: 0px; padding: 20px; }
        .danger-title { color: #ff1e1e; font-family: "IBM Plex Mono", "DejaVu Sans Mono", monospace; font-size: 28px; font-weight: 900; letter-spacing: 2px; }
        .danger-text { color: #ff3333; font-family: "IBM Plex Mono", "DejaVu Sans Mono", monospace; font-size: 17px; font-weight: 700; }
        .warn { background: rgba(235, 160, 40, 0.12); border: 1px solid rgba(235, 160, 40, 0.38); border-radius: 10px; padding: 11px 14px; color: #f6c46a; }
        progressbar trough { min-height: 12px; border-radius: 6px; background: #1c2028; }
        progressbar progress { min-height: 12px; border-radius: 6px; background: #7ec30b; }
        textview text { background: #090b0d; color: #9ee37d; font-family: "IBM Plex Mono", monospace; font-size: 11px; }
        """)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.top_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.add(self.top_stack)
        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.top_stack.add_named(root, "main")

        self.side_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        side = self.side_box
        side.get_style_context().add_class("side")
        side.set_margin_top(14); side.set_margin_bottom(14); side.set_margin_start(12); side.set_margin_end(10)

        brand_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        brand_row.get_style_context().add_class("brand-box")
        logo_da = Gtk.DrawingArea()
        logo_da.set_size_request(36, 36)
        def _draw_spore_logo(w, cr):
            cr.set_source_rgb(0.494, 0.765, 0.043)
            cr.arc(13, 19, 9.2, 0, 6.283); cr.fill()
            cr.set_source_rgb(0.88, 0.92, 0.90)
            cr.arc(25, 9.5, 4.8, 0, 6.283); cr.fill()
            cr.arc(27, 26.5, 3.6, 0, 6.283); cr.fill()
        logo_da.connect("draw", _draw_spore_logo)
        b = Gtk.Label(xalign=0)
        b.set_markup("<span size='large' weight='bold' foreground='#ffffff'>SPORE OS</span>  <span size='small' weight='bold' foreground='#facc15'>ALPHA</span>\n<span size='small' foreground='#8b949e'>Build v0.0.2</span>")
        brand_row.pack_start(logo_da, False, False, 0)
        brand_row.pack_start(b, True, True, 0)
        side.pack_start(brand_row, False, False, 6)

        self.st_lbls = [Gtk.Label(xalign=0) for _ in range(7)]
        for l in self.st_lbls:
            l.get_style_context().add_class("st")
            side.pack_start(l, False, False, 0)
        root.pack_start(side, False, False, 0)

        self.right_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        right = self.right_box
        root.pack_start(right, True, True, 0)

        self.res_l = Gtk.Label(xalign=0)
        self.res_l.set_line_wrap(True)
        self.res_l.get_style_context().add_class("warn")
        self.res_l.set_no_show_all(True)
        right.pack_start(self.res_l, False, False, 0)

        if DRY_RUN and "--demo" not in sys.argv:
            self.dry_l = Gtk.Label(xalign=0)
            self.dry_l.get_style_context().add_class("warn")
            right.pack_start(self.dry_l, False, False, 0)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        main_sw = Gtk.ScrolledWindow()
        main_sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        main_sw.add(self.stack)
        right.pack_start(main_sw, True, True, 0)
        self._build_ui()

        self.nav_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        nav = self.nav_box
        self.err = Gtk.Label(xalign=0)
        self.err.set_line_wrap(True)
        nav.pack_start(self.err, True, True, 0)
        self.b_back, self.b_next = Gtk.Button(), Gtk.Button()
        self.b_next.get_style_context().add_class("ok")
        self.b_next.set_can_default(True)
        self.b_back.connect("clicked", lambda *_: self.go(-1))
        self.b_next.connect("clicked", self.on_next)
        nav.pack_end(self.b_next, False, False, 0)
        nav.pack_end(self.b_back, False, False, 0)
        right.pack_end(nav, False, False, 0)

        self.connect("size-allocate", self._on_resize)
        self.refresh_i18n()
        self.sync_step()

        def _on_key(w, ev):
            if self.step == 1 and ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
                self.go(1)
                return True
            if ev.keyval == Gdk.KEY_Escape:
                if self.step == 1:
                    self.go(-1)
                    return True
                if DRY_RUN:
                    Gtk.main_quit()
                    return True
            return False
        self.connect("key-press-event", _on_key)
        self.connect("destroy", Gtk.main_quit)

    def _on_resize(self, _w, alloc):
        w, h = alloc.width, alloc.height
        self.low_res = (w < 1024 or h < 764)
        self.res_l.set_visible(self.low_res)
        mode = "compact" if w < 900 else ("medium" if w < 1200 else "wide")
        if mode == self._last_layout_mode:
            return
        self._last_layout_mode = mode
        if mode == "compact":
            self.side_box.set_size_request(175, -1)
            self.right_box.set_margin_top(14); self.right_box.set_margin_bottom(12)
            self.right_box.set_margin_start(16); self.right_box.set_margin_end(16)
            self.alpha_lbl.set_max_width_chars(52)
        elif mode == "medium":
            self.side_box.set_size_request(215, -1)
            self.right_box.set_margin_top(26); self.right_box.set_margin_bottom(22)
            self.right_box.set_margin_start(32); self.right_box.set_margin_end(32)
            self.alpha_lbl.set_max_width_chars(68)
        else:
            self.side_box.set_size_request(255, -1)
            self.right_box.set_margin_top(42); self.right_box.set_margin_bottom(36)
            self.right_box.set_margin_start(56); self.right_box.set_margin_end(56)
            self.alpha_lbl.set_max_width_chars(80)

    def _build_ui(self):
        p0 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.p0_h, self.p0_s = Gtk.Label(xalign=0), Gtk.Label(xalign=0)
        self.p0_h.set_line_wrap(True)
        self.p0_s.set_line_wrap(True)
        c0 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        c0.get_style_context().add_class("card")
        r_ru = Gtk.RadioButton.new_with_label_from_widget(None, "Русский (ru_RU.UTF-8)")
        r_en = Gtk.RadioButton.new_with_label_from_widget(r_ru, "English (en_US.UTF-8)")
        r_ru.connect("toggled", lambda w: self.set_lang("ru") if w.get_active() else None)
        r_en.connect("toggled", lambda w: self.set_lang("en") if w.get_active() else None)
        c0.pack_start(r_ru, False, False, 0); c0.pack_start(r_en, False, False, 0)
        p0.pack_start(self.p0_h, False, False, 0); p0.pack_start(self.p0_s, False, False, 0); p0.pack_start(c0, False, False, 0)

        p_warn = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        p_warn.get_style_context().add_class("danger-box")
        p_warn.set_can_focus(True)
        self.p_warn_box = p_warn
        center_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22)
        center_box.set_valign(Gtk.Align.CENTER)
        center_box.set_halign(Gtk.Align.CENTER)
        self.alpha_h_lbl = Gtk.Label(xalign=0.5); self.alpha_h_lbl.set_justify(Gtk.Justification.CENTER); self.alpha_h_lbl.set_line_wrap(True)
        self.alpha_h_lbl.get_style_context().add_class("danger-title")
        self.alpha_lbl = Gtk.Label(xalign=0.5); self.alpha_lbl.set_justify(Gtk.Justification.CENTER)
        self.alpha_lbl.set_line_wrap(True); self.alpha_lbl.set_max_width_chars(64)
        self.alpha_lbl.get_style_context().add_class("danger-text")
        self.enter_lbl = Gtk.Label(xalign=0.5); self.enter_lbl.set_justify(Gtk.Justification.CENTER); self.enter_lbl.set_line_wrap(True)
        self.enter_lbl.get_style_context().add_class("danger-title")
        self._blink_on = True
        def _blink_tick():
            if self.step == 1:
                self._blink_on = not self._blink_on
                self.enter_lbl.set_opacity(1.0 if self._blink_on else 0.15)
            return True
        GLib.timeout_add(500, _blink_tick)
        center_box.pack_start(self.alpha_h_lbl, False, False, 0)
        center_box.pack_start(self.alpha_lbl, False, False, 0)
        center_box.pack_start(self.enter_lbl, False, False, 10)
        p_warn.pack_start(center_box, True, True, 0)
        self.top_stack.add_named(p_warn, "warn_full")
        self.stack.add_named(p0, "s0")

        p1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.p1_h, self.p1_w = Gtk.Label(xalign=0), Gtk.Label(xalign=0)
        self.p1_h.set_line_wrap(True); self.p1_w.set_line_wrap(True)
        self.p1_w.get_style_context().add_class("warn")
        rd = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.d_cb = Gtk.ComboBoxText(); self.b_ref = Gtk.Button()
        self.b_ref.connect("clicked", lambda *_: self.load_disks())
        rd.pack_start(self.d_cb, True, True, 0); rd.pack_end(self.b_ref, False, False, 0)
        p1.pack_start(self.p1_h, False, False, 0); p1.pack_start(rd, False, False, 0); p1.pack_start(self.p1_w, False, False, 0)
        self.stack.add_named(p1, "s1"); self.load_disks()

        p2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.p2_h = Gtk.Label(xalign=0); self.p2_h.set_line_wrap(True)
        g = Gtk.Grid(column_spacing=10, row_spacing=8)
        self.l_f, self.e_f = Gtk.Label(xalign=0), Gtk.Entry(text="SPORE User")
        self.l_u, self.e_u = Gtk.Label(xalign=0), Gtk.Entry(text="spore")
        self.l_p, self.e_p = Gtk.Label(xalign=0), Gtk.Entry(); self.e_p.set_visibility(False)
        self.l_h, self.e_h = Gtk.Label(xalign=0), Gtk.Entry(text="spore-os")
        self.l_t, self.c_t = Gtk.Label(xalign=0), Gtk.ComboBoxText()
        for tz in ("Europe/Moscow", "Europe/Amsterdam", "Europe/London", "America/New_York", "Asia/Tokyo", "UTC"):
            self.c_t.append_text(tz)
        self.c_t.set_active(0)
        for i, (l, w) in enumerate([(self.l_f, self.e_f), (self.l_u, self.e_u), (self.l_p, self.e_p), (self.l_h, self.e_h), (self.l_t, self.c_t)]):
            w.set_hexpand(True); g.attach(l, 0, i, 1, 1); g.attach(w, 1, i, 1, 1)
        self.chk = Gtk.CheckButton(); self.chk.set_active(True)
        p2.pack_start(self.p2_h, False, False, 0); p2.pack_start(g, False, False, 0); p2.pack_start(self.chk, False, False, 0)
        self.stack.add_named(p2, "s2")

        p3s = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.p3s_h = Gtk.Label(xalign=0); self.p3s_h.set_line_wrap(True)
        card_s = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); card_s.get_style_context().add_class("card")
        self.gpu_lbl, self.gpu_val = Gtk.Label(xalign=0), Gtk.Label(xalign=0)
        self.gpu_val.set_line_wrap(True)
        self.gpu_val.set_markup(f"<span foreground='#9ee37d'>{GLib.markup_escape_text(self.gpu_desc)}</span>")
        self.nv_chk = Gtk.CheckButton(); self.nv_chk.set_active(self.has_nv); self.nv_chk.set_sensitive(self.has_nv)
        grid_s = Gtk.Grid(column_spacing=12, row_spacing=10)
        self.kb_lbl, self.kb_cb = Gtk.Label(xalign=0), Gtk.ComboBoxText()
        for lbl, _ in KB_OPTIONS:
            self.kb_cb.append_text(lbl)
        self.kb_cb.set_active(0); self.kb_cb.set_hexpand(True)
        self.swap_lbl, self.swap_cb = Gtk.Label(xalign=0), Gtk.ComboBoxText(); self.swap_cb.set_hexpand(True)
        grid_s.attach(self.kb_lbl, 0, 0, 1, 1); grid_s.attach(self.kb_cb, 1, 0, 1, 1)
        grid_s.attach(self.swap_lbl, 0, 1, 1, 1); grid_s.attach(self.swap_cb, 1, 1, 1, 1)
        for w in (self.gpu_lbl, self.gpu_val, self.nv_chk, grid_s):
            card_s.pack_start(w, False, False, 0)
        p3s.pack_start(self.p3s_h, False, False, 0); p3s.pack_start(card_s, False, False, 0)
        self.stack.add_named(p3s, "s2_5")

        p3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.p3_h = Gtk.Label(xalign=0); self.p3_h.set_line_wrap(True)
        card_p3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); card_p3.get_style_context().add_class("card")
        self.status_lbl = Gtk.Label(xalign=0); self.status_lbl.set_line_wrap(True)
        self.status_lbl.set_markup("<span foreground='#9aa3b2'>...</span>")
        self.pb = Gtk.ProgressBar(show_text=True)
        card_p3.pack_start(self.status_lbl, False, False, 0)
        card_p3.pack_start(self.pb, False, False, 0)
        self.log_exp = Gtk.Expander(label="Detailed log")
        sw = Gtk.ScrolledWindow(); sw.set_min_content_height(160)
        self.tv = Gtk.TextView(editable=False, wrap_mode=Gtk.WrapMode.WORD_CHAR); sw.add(self.tv)
        self.log_exp.add(sw)
        p3.pack_start(self.p3_h, False, False, 0)
        p3.pack_start(card_p3, False, False, 0)
        p3.pack_start(self.log_exp, True, True, 0)
        self.stack.add_named(p3, "s3")

        p4 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.p4_h, self.p4_s = Gtk.Label(xalign=0), Gtk.Label(xalign=0)
        self.p4_h.set_line_wrap(True); self.p4_s.set_line_wrap(True)
        p4.pack_start(self.p4_h, False, False, 0); p4.pack_start(self.p4_s, False, False, 0)
        self.stack.add_named(p4, "s4")

    def set_lang(self, l):
        self.lang = l
        self.refresh_i18n()
        self.sync_step()

    def refresh_i18n(self):
        t = TXT[self.lang]
        self.set_title(t["title"])
        self.res_l.set_text(t["res_warn"])
        if DRY_RUN and "--demo" not in sys.argv:
            self.dry_l.set_text(t["dry"])
        for i, s in enumerate(t["steps"]):
            self.st_lbls[i].set_text(s)
        self.p0_h.set_markup(f"<span size='x-large' weight='bold'>{t['p0_h']}</span>")
        self.p0_s.set_text(t["p0_s"])
        self.alpha_h_lbl.set_text(t["alpha_h"])
        self.alpha_lbl.set_text(t["alpha_warn"])
        self.enter_lbl.set_text(t["enter_hint"])
        self.p1_h.set_markup(f"<b>{t['p1_h']}</b>"); self.p1_w.set_text(t["p1_w"]); self.b_ref.set_label(t["ref"])
        self.p2_h.set_markup(f"<b>{t['p2_h']}</b>"); self.l_f.set_text(t["full"]); self.l_u.set_text(t["user"])
        self.l_p.set_text(t["pwd"]); self.l_h.set_text(t["host"]); self.l_t.set_text(t["tz"]); self.chk.set_label(t["auto"])
        self.p3s_h.set_markup(f"<b>{t['p3s_h']}</b>"); self.gpu_lbl.set_markup(f"<b>{t['gpu_l']}</b>")
        self.nv_chk.set_label(t["nv_chk"]); self.kb_lbl.set_text(t["kb_l"]); self.swap_lbl.set_text(t["swap_l"])
        cur_sw = self.swap_cb.get_active(); self.swap_cb.remove_all()
        for opt in t["swap_opts"]:
            self.swap_cb.append_text(opt)
        self.swap_cb.set_active(cur_sw if cur_sw >= 0 else 1)
        self.p3_h.set_markup(f"<span size='x-large' weight='bold'>{t['p3_h']}</span>")
        self.log_exp.set_label(t["log_btn"])
        self.p4_h.set_markup(f"<b>{t['p4_h']}</b>"); self.p4_s.set_text(t["p4_s"])
        self.b_back.set_label(t["back"])

    def load_disks(self):
        self.disks = get_disks()
        self.d_cb.remove_all()
        for d in self.disks:
            self.d_cb.append_text(d["label"])
        if self.disks:
            self.d_cb.set_active(0)

    def sync_step(self):
        t = TXT[self.lang]
        for i, l in enumerate(self.st_lbls):
            sc = l.get_style_context()
            sc.add_class("st-act") if i == self.step else sc.remove_class("st-act")
        names = ["s0", "s_warn", "s1", "s2", "s2_5", "s3", "s4"]
        if names[self.step] != "s_warn": self.stack.set_visible_child_name(names[self.step])
        self.err.set_text("")
        self.b_back.set_visible(self.step in (1, 2, 3, 4))
        self.b_next.set_visible(self.step not in (1, 5))
        lbl = t["inst"] if self.step == 4 else ((t["cls"] if DRY_RUN else t["reb"]) if self.step == 6 else t["next"])
        self.b_next.set_label(lbl)
        self.top_stack.set_visible_child_name("warn_full" if self.step == 1 else "main")
        if self.step == 1:
            self.p_warn_box.grab_focus()
            play_warn_beep()
        elif self.b_next.get_visible():
            self.b_next.grab_default()
            self.b_next.grab_focus()

    def go(self, d):
        self.step += d
        self.sync_step()

    def on_next(self, _):
        t = TXT[self.lang]
        if self.step == 2 and (self.d_cb.get_active() < 0 or not self.disks):
            self.err.set_markup(f"<span foreground='#ff6b6b'>{t['err_d']}</span>"); return
        if self.step == 3:
            u, p = self.e_u.get_text().strip(), self.e_p.get_text()
            if not u or not u.isalnum() or not u.islower() or not p:
                self.err.set_markup(f"<span foreground='#ff6b6b'>{t['err_u']}</span>"); return
            self.go(1); return
        if self.step == 4:
            self.step = 5; self.sync_step()
            threading.Thread(target=self.install, daemon=True).start(); return
        if self.step == 6:
            if not DRY_RUN:
                subprocess.Popen(["reboot"])
            Gtk.main_quit(); return
        self.go(1)

    def log(self, m, f=None):
        def _u():
            b = self.tv.get_buffer(); b.insert(b.get_end_iter(), m + "\n")
            if f is not None:
                self.pb.set_fraction(f); self.pb.set_text(f"{int(f*100)}%")
                self.status_lbl.set_markup(f"<span foreground='#eef2f0' weight='bold'>{GLib.markup_escape_text(m)}</span>")
        GLib.idle_add(_u)

    def run(self, cmd, ok_codes=(0,)):
        self.log("$ " + " ".join(cmd))
        if DRY_RUN:
            time.sleep(0.2); return
        res = subprocess.run(cmd)
        if res.returncode not in ok_codes:
            raise subprocess.CalledProcessError(res.returncode, cmd)

    def install(self):
        disk = self.disks[self.d_cb.get_active()]["path"]
        u, full, pwd = self.e_u.get_text().strip(), self.e_f.get_text().strip(), self.e_p.get_text()
        host, tz, auto = self.e_h.get_text().strip() or "spore-os", self.c_t.get_active_text() or "UTC", self.chk.get_active()
        install_nv = self.nv_chk.get_active() and self.has_nv
        kb_opt = KB_OPTIONS[max(0, self.kb_cb.get_active())][1]
        swap_gb = (0, 2, 4)[max(0, self.swap_cb.get_active())]
        efi = os.path.isdir("/sys/firmware/efi")
        pfx = f"{disk}p" if ("nvme" in disk or "mmcblk" in disk) else disk
        try:
            self.log(f"[1/5] Partitioning {disk}...", 0.15)
            if not DRY_RUN:
                subprocess.run(["umount", "-R", "/mnt"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                subprocess.run(["swapoff", "-a"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.run(["wipefs", "-a", disk])
            self.run(["parted", "-s", disk, "mklabel", "gpt"])
            if efi:
                self.run(["parted", "-s", disk, "mkpart", "ESP", "fat32", "1MiB", "513MiB"])
                self.run(["parted", "-s", disk, "set", "1", "esp", "on"])
                self.run(["parted", "-s", disk, "mkpart", "root", "ext4", "513MiB", "100%"])
                ep, rp = f"{pfx}1", f"{pfx}2"
            else:
                self.run(["parted", "-s", disk, "mkpart", "bios", "1MiB", "3MiB"])
                self.run(["parted", "-s", disk, "set", "1", "bios_grub", "on"])
                self.run(["parted", "-s", disk, "mkpart", "root", "ext4", "3MiB", "100%"])
                ep, rp = None, f"{pfx}2"
            if not DRY_RUN:
                subprocess.run(["partprobe", disk], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                subprocess.run(["udevadm", "settle"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if ep:
                self.run(["mkfs.vfat", "-F32", ep])
            self.run(["mkfs.ext4", "-F", rp])
            self.run(["mount", rp, "/mnt"])
            if ep:
                self.run(["mkdir", "-p", "/mnt/boot/efi"])
                self.run(["mount", ep, "/mnt/boot/efi"])

            self.log("[2/5] Copying SPORE OS files...", 0.45)
            self.run([
                "rsync", "-aAHX",
                "--exclude=/dev/*", "--exclude=/proc/*", "--exclude=/sys/*",
                "--exclude=/tmp/*", "--exclude=/run/*", "--exclude=/mnt/*",
                "--exclude=/media/*", "--exclude=/lost+found", "--exclude=/boot/efi/*",
                "--exclude=/live/*", "--exclude=/bootmnt/*", "--exclude=/overlay/*",
                "/", "/mnt/"
            ], ok_codes=(0, 23, 24))

            loc = "ru_RU.UTF-8" if self.lang == "ru" else "en_US.UTF-8"
            self.log(f"[3/5] Configuring {self.lang.upper()} ({loc}) & user '{u}'...", 0.75)
            if not DRY_RUN:
                for d in ("dev", "proc", "sys", "run", "tmp", "mnt", "media"):
                    os.makedirs(f"/mnt/{d}", exist_ok=True)
                os.chmod("/mnt/tmp", 0o1777)
                open("/mnt/etc/hostname", "w").write(host + "\n")
                open("/mnt/etc/locale.conf", "w").write(f"LANG={loc}\nLC_COLLATE=C\n")
                os.makedirs("/mnt/etc/X11/xorg.conf.d", exist_ok=True)
                open("/mnt/etc/X11/xorg.conf.d/00-keyboard.conf", "w").write(
                    f'Section "InputClass"\n    Identifier "system-keyboard"\n    MatchIsKeyboard "on"\n    Option "XkbLayout" "us,ru"\n    Option "XkbOptions" "{kb_opt}"\nEndSection\n'
                )
                libc_loc = "/mnt/etc/default/libc-locales"
                if os.path.exists(libc_loc):
                    txt_l = open(libc_loc, encoding="utf-8", errors="ignore").read()
                    for code_l in ("en_US.UTF-8 UTF-8", "ru_RU.UTF-8 UTF-8"):
                        txt_l = txt_l.replace(f"#{code_l}", code_l)
                    open(libc_loc, "w", encoding="utf-8").write(txt_l)
                for d in ("dev", "proc", "sys", "run"):
                    subprocess.run(["mount", "--rbind", f"/{d}", f"/mnt/{d}"], check=True)
                subprocess.run(["chroot", "/mnt", "xbps-reconfigure", "-f", "glibc-locales"], check=True)
                subprocess.run(["chroot", "/mnt", "ln", "-sf", f"/usr/share/zoneinfo/{tz}", "/etc/localtime"], check=True)
                subprocess.run(["chroot", "/mnt", "userdel", "-r", "anon"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                subprocess.run(["chroot", "/mnt", "groupadd", "-f", "autologin"], check=True)
                for skel_ic in ("/mnt/etc/skel/Desktop/Install-SPORE-OS.desktop", "/mnt/etc/skel/.config/autostart/spore-installer.desktop"):
                    if os.path.exists(skel_ic):
                        os.unlink(skel_ic)
                subprocess.run(["chroot", "/mnt", "useradd", "-m", "-G", "wheel,audio,video,input,network,bluetooth,storage,autologin", "-c", full, "-s", "/bin/bash", u], check=True)
                hashed = subprocess.check_output(["openssl", "passwd", "-6", pwd], text=True).strip()
                subprocess.run(["chroot", "/mnt", "usermod", "-p", hashed, u], check=True)
                subprocess.run(["chroot", "/mnt", "usermod", "-p", hashed, "root"], check=True)
                os.makedirs("/mnt/etc/sudoers.d", exist_ok=True)
                if os.path.exists("/mnt/etc/sudoers.d/99-live-anon"):
                    os.unlink("/mnt/etc/sudoers.d/99-live-anon")
                open("/mnt/etc/sudoers.d/wheel", "w").write("%wheel ALL=(ALL:ALL) ALL\n")
                if os.path.isdir("/opt/spore"):
                    shutil.copytree("/opt/spore", f"/mnt/home/{u}/spore", dirs_exist_ok=True)
                os.makedirs(f"/mnt/home/{u}/.config/spore", exist_ok=True)
                open(f"/mnt/home/{u}/.config/spore/lang.json", "w").write(json.dumps({"lang": self.lang}))
                os.makedirs(f"/mnt/home/{u}/.config/autostart", exist_ok=True)
                open(f"/mnt/home/{u}/.config/autostart/spore-support.desktop", "w").write("[Desktop Entry]\nType=Application\nName=SPORE Support\nExec=python3 /opt/spore/widgets/spore-support-popup.py\nX-GNOME-Autostart-enabled=true\n")
                open(f"/mnt/home/{u}/.config/autostart/spore-update.desktop", "w").write("[Desktop Entry]\nType=Application\nName=SPORE Update Notifier\nExec=python3 /opt/spore/update/spore-update-notify.py\nX-GNOME-Autostart-enabled=true\n")
                os.makedirs("/mnt/etc/spore", exist_ok=True)
                open("/mnt/etc/spore/update.json", "w").write(json.dumps({"version": "0.0.2", "repo_url": "https://github.com/RUSL0n773/spore-os", "branch": "main"}, indent=2))
                subprocess.run(["chroot", "/mnt", "chown", "-R", f"{u}:{u}", f"/home/{u}"], check=True)
                os.makedirs("/mnt/etc/lightdm/lightdm.conf.d", exist_ok=True)
                open("/mnt/etc/lightdm/lightdm.conf.d/99-spore.conf", "w").write(
                    f"[Seat:*]\nautologin-user={u}\nautologin-user-timeout=0\nuser-session=xfce\n"
                )
                if not auto:
                    open(f"/mnt/home/{u}/.config/spore/no_boot_lock", "w").close()
                ldm_conf = "/mnt/etc/lightdm/lightdm.conf"
                open(ldm_conf, "w", encoding="utf-8").write(
                    "[LightDM]\nrun-directory=/run/lightdm\n\n[Seat:*]\ngreeter-session=lightdm-gtk-greeter\nsession-wrapper=/etc/lightdm/Xsession\nuser-session=xfce\n"
                    + (f"autologin-user={u}\nautologin-user-timeout=0\n" if auto else "#autologin-user=\n")
                )
                if False and os.path.exists(ldm_conf):
                    ldm_lines = open(ldm_conf, encoding="utf-8", errors="ignore").read().splitlines()
                    new_ldm = []
                    for line in ldm_lines:
                        s = line.strip()
                        if s.startswith("autologin-user=") or s.startswith("#autologin-user="):
                            new_ldm.append(f"autologin-user={u}" if auto else "#autologin-user=")
                        elif s.startswith("autologin-user-timeout=") or s.startswith("#autologin-user-timeout="):
                            new_ldm.append("autologin-user-timeout=0" if auto else "#autologin-user-timeout=0")
                        else:
                            new_ldm.append(line)
                    open(ldm_conf, "w", encoding="utf-8").write("\n".join(new_ldm) + "\n")
                os_rel = 'NAME="SPORE OS"\nID="spore"\nID_LIKE="void"\nPRETTY_NAME="SPORE OS v0.0.2"\nVERSION_ID="0.0.2"\nHOME_URL="https://voidlinux.org"\n'
                open("/mnt/etc/os-release", "w", encoding="utf-8").write(os_rel)
                os.makedirs("/mnt/etc/runit/runsvdir/default", exist_ok=True)
                for srv in ("dbus", "polkitd", "NetworkManager", "lightdm", "bluetoothd", "chronyd", "zramen"):
                    if os.path.isdir(f"/mnt/etc/sv/{srv}"):
                        dst_sv = f"/mnt/etc/runit/runsvdir/default/{srv}"
                        if not os.path.lexists(dst_sv):
                            os.symlink(f"/etc/sv/{srv}", dst_sv)
            if install_nv:
                self.log("[4/5] Installing NVIDIA driver (nonfree)...", 0.84)
                if not DRY_RUN:
                    if os.path.exists("/etc/resolv.conf"):
                        shutil.copy2("/etc/resolv.conf", "/mnt/etc/resolv.conf")
                    subprocess.run(["chroot", "/mnt", "xbps-install", "-Sy", "void-repo-nonfree"], check=False)
                    subprocess.run(["chroot", "/mnt", "xbps-install", "-Sy", "nvidia"], check=False)
            self.log("[5/5] Configuring fstab, swap & GRUB bootloader...", 0.95)
            if not DRY_RUN:
                ruuid = subprocess.check_output(["blkid", "-s", "UUID", "-o", "value", rp], text=True).strip()
                fstab = f"UUID={ruuid} / ext4 defaults,noatime 0 1\n"
                if ep:
                    euuid = subprocess.check_output(["blkid", "-s", "UUID", "-o", "value", ep], text=True).strip()
                    fstab += f"UUID={euuid} /boot/efi vfat defaults 0 2\n"
                if swap_gb > 0:
                    subprocess.run(["dd", "if=/dev/zero", "of=/mnt/swapfile", "bs=1M", f"count={swap_gb * 1024}"], check=True)
                    os.chmod("/mnt/swapfile", 0o600)
                    subprocess.run(["mkswap", "/mnt/swapfile"], check=True)
                    fstab += "/swapfile none swap sw 0 0\n"
                open("/mnt/etc/fstab", "w").write(fstab)
                subprocess.run(["chroot", "/mnt", "grub-install", "--target=x86_64-efi" if efi else "--target=i386-pc", "--efi-directory=/boot/efi" if efi else disk], check=True)
                if os.path.exists("/mnt/etc/default/grub"):
                    gt = open("/mnt/etc/default/grub", encoding="utf-8").read()
                    gt = "\n".join([f'GRUB_DISTRIBUTOR="SPORE OS"' if l.startswith("GRUB_DISTRIBUTOR=") else l for l in gt.splitlines()]) + "\n"
                    open("/mnt/etc/default/grub", "w", encoding="utf-8").write(gt)
                subprocess.run(["chroot", "/mnt", "grub-mkconfig", "-o", "/boot/grub/grub.cfg"], check=True)
                subprocess.run(["umount", "-l", "/mnt/dev", "/mnt/proc", "/mnt/sys", "/mnt/run"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.log("DONE!", 1.0)
            GLib.idle_add(lambda: self.go(1))
        except Exception as e:
            self.log(f"ERROR: {e}")

if __name__ == "__main__":
    w = Installer(); w.show_all(); Gtk.main()
