import re
import os, sys, glob, signal, threading, subprocess
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf, Pango
import cairo

signal.signal(signal.SIGINT, signal.SIG_DFL)
sys.path.insert(0, "/opt/spore/installer")
import recovery_net as rnet
import recovery_backend as rback

DRY_RUN = ("--dry-run" in sys.argv) or (os.geteuid() != 0)
DEV_SIMULATE_OFFLINE = True

def _init_locales(s):
    import json
    s["ru"]["m0_locked_tip"] = "Подключитесь к интернету, чтобы продолжить установку."
    s["en"]["m0_locked_tip"] = "Connect to the internet to continue installation."
    s["de"]["m0_locked_tip"] = "Stellen Sie eine Internetverbindung her, um fortzufahren."
    for k, v in s.items():
        fp = f"/opt/spore/installer/locales/{k}.json"
        if not os.path.exists(fp):
            open(fp, "w", encoding="utf-8").write(json.dumps(v, ensure_ascii=False, indent=2))
    for fp in glob.glob("/opt/spore/installer/locales/*.json"):
        c = os.path.splitext(os.path.basename(fp))[0]
        s.setdefault(c, {}).update(json.load(open(fp, encoding="utf-8")))
    return s

STRINGS = {
    "ru": {
        "m0_t": "Установить SPORE OS", "m0_s": "Установить новую копию SPORE OS v0.0.3 «Lichen» на компьютер.",
        "m1_t": "Сеть и Wi-Fi", "m1_s": "Подключиться к беспроводной или проводной сети для загрузки ОС.",
        "m2_t": "Документация и помощь", "m2_s": "Руководство по установке, требования и QR-код на сайт SPORE OS.",
        "m3_t": "Терминал", "m3_s": "Открыть командную строку bash для диагностики и логов.",
        "doc_hdr": "Документация SPORE OS",
        "doc_sub": "Отсканируйте QR-код с телефона, чтобы открыть инструкцию по разметке, драйверам и решению проблем.",
        "cont": "Продолжить", "back": "Назад", "inst": "Установить",
        "net_ok": "Подключено", "net_no": "Нет сети",
        "wifi_hdr": "Подключение к Wi-Fi", "scan": "Обновить", "pass": "Пароль сети", "conn": "Подключить",
        "chk_hdr": "Проверка подключения к интернету...", "chk_sub": "Связь с репозиторием SPORE OS на GitHub", "chk_fail": "Нет подключения к интернету. Настройте Wi-Fi или подключите кабель.", "to_wifi": "Настроить Wi-Fi", "ver_hdr": "Выберите версию SPORE OS", "ver_sub": "Свежая сборка загружается напрямую из репозитория GitHub.", "disk_hdr": "Выберите диск для установки", "disk_warn": "Все данные на выбранном диске будут безвозвратно удалены.",
        "prof_hdr": "Создание учётной записи", "user": "Логин (латиница)", "pwd": "Пароль", "host": "Имя компьютера",
        "auto": "Бесшовный вход через Spore Lock", "nv": "Установить драйвер видеокарты NVIDIA",
        "done_hdr": "SPORE OS установлена", "done_sub": "Извлеките установочный носитель и перезагрузите компьютер.",
        "reboot": "Перезагрузить"
    },
    "en": {
        "m0_t": "Install SPORE OS", "m0_s": "Install a new copy of SPORE OS v0.0.3 «Lichen» onto your PC.",
        "m1_t": "Network & Wi-Fi", "m1_s": "Connect to a wireless or wired network to download the OS.",
        "m2_t": "Documentation & Help", "m2_s": "Installation guide, requirements, and QR code for SPORE OS website.",
        "m3_t": "Terminal", "m3_s": "Open a bash command line for diagnostics and system logs.",
        "doc_hdr": "SPORE OS Documentation",
        "doc_sub": "Scan the QR code with your phone to open the setup guide, driver notes, and troubleshooting.",
        "cont": "Continue", "back": "Back", "inst": "Install",
        "net_ok": "Online", "net_no": "Offline",
        "wifi_hdr": "Select a Wi-Fi Network", "scan": "Refresh", "pass": "Network Password", "conn": "Connect",
        "chk_hdr": "Checking Internet Connection...", "chk_sub": "Connecting to SPORE OS repository on GitHub", "chk_fail": "No internet connection. Configure Wi-Fi or plug in Ethernet.", "to_wifi": "Configure Wi-Fi", "ver_hdr": "Select SPORE OS Version", "ver_sub": "Latest build is downloaded directly from the GitHub repository.", "disk_hdr": "Select Destination Disk", "disk_warn": "All data on the selected drive will be erased.",
        "prof_hdr": "Account & System Setup", "user": "Username (lowercase)", "pwd": "Password", "host": "Computer Name",
        "auto": "Seamless login with Spore Lock", "nv": "Install proprietary NVIDIA GPU driver",
        "done_hdr": "SPORE OS Installed", "done_sub": "Remove installation media and restart your computer.",
        "reboot": "Restart"
    },
    "de": {
        "m0_t": "SPORE OS installieren", "m0_s": "Eine neue Kopie von SPORE OS v0.0.3 «Lichen» installieren.",
        "m1_t": "Netzwerk & WLAN", "m1_s": "Mit einem WLAN- oder Kabelnetzwerk verbinden.",
        "m2_t": "Dokumentation & Hilfe", "m2_s": "Installationsanleitung, Anforderungen und QR-Code.",
        "m3_t": "Terminal", "m3_s": "Bash-Befehlszeile für Diagnose und Protokolle öffnen.",
        "cont": "Fortfahren", "back": "Zurück", "inst": "Installieren",
        "net_ok": "Verbunden", "net_no": "Offline",
        "wifi_hdr": "WLAN-Netzwerk auswählen", "scan": "Aktualisieren", "pass": "Netzwerkpasswort", "conn": "Verbinden",
        "ver_hdr": "SPORE OS-Version wählen", "ver_sub": "Aktueller Build wird direkt von GitHub geladen.",
        "chk_hdr": "Internetverbindung wird geprüft...", "chk_sub": "Verbindung zum SPORE OS-Repository auf GitHub",
        "chk_fail": "Keine Internetverbindung. Bitte WLAN einrichten oder Kabel anschließen.", "to_wifi": "WLAN einrichten",
        "disk_hdr": "Zielvolume auswählen", "disk_warn": "Alle Daten auf dem ausgewählten Laufwerk werden gelöscht.",
        "prof_hdr": "Benutzerkonto erstellen", "user": "Benutzername (Kleinbuchstaben)", "pwd": "Passwort", "host": "Computername",
        "done_hdr": "SPORE OS installiert", "done_sub": "Installationsmedium entfernen und Computer neu starten.",
        "reboot": "Neustart",
        "doc_hdr": "SPORE OS-Dokumentation", "doc_sub": "QR-Code scannen, um die Anleitung und Hilfe zu öffnen."
    }
}

STRINGS = _init_locales(STRINGS)
CSS = """
.mac-row-disabled { opacity: 0.42; background-color: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.06); border-radius: 10px; padding: 10px 14px; }
.mac-row-disabled-sel { opacity: 0.58; background-color: rgba(255,255,255,0.06); border: 1px solid rgba(255,105,97,0.5); border-radius: 10px; padding: 10px 14px; }
.net-lock-banner { background-color: rgba(255,105,97,0.14); border: 1px solid rgba(255,105,97,0.4); border-radius: 8px; padding: 6px 12px; color: #ff8a84; font-size: 12px; }
.ava-sheet { background-color: #282a2f; border: none; }
combobox button { background-image: none; background-color: rgba(22, 23, 27, 0.92); border: 1px solid rgba(255,255,255,0.16); border-radius: 7px; padding: 6px 10px; color: #ffffff; font-size: 13px; }
.warn-box-red { background-color: rgba(255, 105, 97, 0.12); border: 1px solid rgba(255, 105, 97, 0.35); border-radius: 10px; padding: 10px 12px; }
.warn-box-amber { background-color: rgba(255, 209, 102, 0.12); border: 1px solid rgba(255, 209, 102, 0.35); border-radius: 10px; padding: 10px 12px; }
.log-view, .log-view text { background-color: #121418; color: #c8d2dc; font-family: monospace; font-size: 11px; } .log-view { padding: 8px; }
popover.background { background-color: rgba(34, 36, 41, 0.96); border: 1px solid rgba(255,255,255,0.16); border-radius: 12px; padding: 8px; }
.ava-item { background: transparent; border: 2px solid transparent; border-radius: 99px; padding: 2px; }
.ava-item:hover { border-color: #a3ff12; }
window { background-color: transparent; color: #f5f5f7; font-family: "IBM Plex Sans", sans-serif; }
.top-bar { background-color: rgba(16, 17, 20, 0.88); border-bottom: 1px solid rgba(255,255,255,0.08); padding: 0 12px; min-height: 24px; }
.top-item { background: transparent; border: none; color: #eef2f8; font-size: 11.5px; font-weight: 600; min-height: 0; min-width: 0; padding: 1px 7px; border-radius: 4px; }
.top-item:hover { background-color: rgba(255,255,255,0.14); }
.mac-card {
    background-color: rgba(44, 45, 48, 0.92);
    border: 1px solid rgba(255,255,255,0.16);
    border-radius: 16px;
    padding: 22px 24px;
    box-shadow: 0 28px 70px rgba(0, 0, 0, 0.72);
}
.mac-row { background-color: transparent; border: 1px solid transparent; border-radius: 11px; padding: 10px 14px; }
.mac-row:hover { background-color: rgba(255,255,255,0.05); }
.mac-row-sel {
    background-color: rgba(255,255,255,0.14);
    border: 1px solid rgba(255,255,255,0.15);
    border-radius: 11px;
    padding: 10px 14px;
}
.row-title { font-size: 15px; font-weight: 600; color: #ffffff; }
.row-sub { font-size: 12.5px; color: #b0b0b5; }
.h-title { font-size: 18px; font-weight: 700; color: #ffffff; }
.warn-txt { font-size: 12.5px; color: #ff6961; }
entry { background-color: rgba(24, 25, 28, 0.92); border: 1px solid rgba(255,255,255,0.18); border-radius: 7px; padding: 7px 11px; color: #ffffff; font-size: 13px; }
entry:focus { border-color: #a3ff12; }
.btn-mac { background-image: none; background-color: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.12); border-radius: 8px; padding: 7px 18px; color: #f5f5f7; font-size: 13px; font-weight: 500; box-shadow: none; text-shadow: none; }
.btn-mac:hover { background-color: rgba(118, 118, 128, 0.52); }
.btn-lime { background-image: none; background-color: #a3ff12; border: none; border-radius: 8px; padding: 7px 20px; color: #0b0d10; font-size: 13px; font-weight: 700; box-shadow: none; text-shadow: none; }
.btn-lime:hover { background-image: none; background-color: #b5ff3b; }
.btn-lime:disabled { background-image: none; background-color: rgba(255,255,255,0.08); border: none; color: #6e6e73; }
progressbar trough { background-color: rgba(255,255,255,0.12); border-radius: 5px; min-height: 6px; }
progressbar progress { background-color: #a3ff12; border-radius: 5px; }
.list-frame { background-color: rgba(24, 25, 29, 0.72); border: 1px solid rgba(255,255,255,0.11); border-radius: 11px; padding: 4px; }
.net-row { border-radius: 8px; padding: 8px 12px; }
.net-row:hover { background-color: rgba(255,255,255,0.06); }
.net-row-sel { background-color: rgba(163, 255, 18, 0.14); border: 1px solid rgba(163, 255, 18, 0.35); border-radius: 8px; padding: 8px 12px; }
.field-lbl { font-size: 12px; font-weight: 600; color: #a1a1a6; }
checkbutton check { background-color: rgba(24, 25, 29, 0.9); border: 1px solid rgba(255,255,255,0.22); border-radius: 5px; min-width: 16px; min-height: 16px; }
checkbutton:checked check { background-color: #a3ff12; border-color: #a3ff12; color: #0e1013; }
"""

def _load_svg_pb(paths, size):
    for path in paths:
        if os.path.exists(path):
            try:
                return GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, True)
            except Exception:
                pass
    return None

OS_LANGUAGES = [
    {"id": "ru", "code": "RU", "name": "Русский", "status": "Полностью поддерживается (система и оболочка)", "level": "full"},
    {"id": "en", "code": "EN", "name": "English", "status": "Полностью поддерживается (система и оболочка)", "level": "full"},
    {"id": "uk", "code": "UK", "name": "Українська", "status": "Частичная поддержка (локаль ОС, оболочка RU/EN)", "level": "part"},
    {"id": "be", "code": "BE", "name": "Беларуская", "status": "Частичная поддержка (локаль ОС, оболочка RU/EN)", "level": "part"},
    {"id": "kk", "code": "KK", "name": "Қазақша", "status": "Частичная поддержка (локаль ОС, оболочка RU/EN)", "level": "part"},
    {"id": "de", "code": "DE", "name": "Deutsch", "status": "Базовая локаль Linux (перевод оболочки в планах)", "level": "base"},
]

def make_lang_badge(code, level):
    da = Gtk.DrawingArea()
    da.set_size_request(40, 40)
    def on_draw(_, cr):
        cr.arc(20, 20, 18, 0, 6.283)
        if level == "full":
            cr.set_source_rgba(0.64, 1.0, 0.07, 0.16)
        elif level == "part":
            cr.set_source_rgba(1.0, 0.82, 0.40, 0.16)
        else:
            cr.set_source_rgba(0.55, 0.60, 0.68, 0.16)
        cr.fill_preserve()
        if level == "full":
            cr.set_source_rgba(0.64, 1.0, 0.07, 0.65)
        elif level == "part":
            cr.set_source_rgba(1.0, 0.82, 0.40, 0.55)
        else:
            cr.set_source_rgba(0.55, 0.60, 0.68, 0.40)
        cr.set_line_width(1.3); cr.stroke()
        cr.select_font_face("IBM Plex Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(12.5)
        ext = cr.text_extents(code)
        cr.set_source_rgb(0.95, 0.96, 0.98)
        cr.move_to(20 - ext.width/2.0 - ext.x_bearing, 20 - ext.height/2.0 - ext.y_bearing)
        cr.show_text(code)
        return False
    da.connect("draw", on_draw)
    return da

def fetch_os_size_gb():
    import json, urllib.request
    try:
        req = urllib.request.Request("https://githubusercontent.com", headers={"User-Agent": "SPORE-Recovery"})
        with urllib.request.urlopen(req, timeout=3) as r:
            data = json.loads(r.read().decode())
            return float(data.get("size_gb", 6.5)), float(data.get("min_disk_gb", 12.0))
    except Exception:
        return 6.5, 12.0

def fetch_github_releases(lang="en"):
    import json, urllib.request
    fb = [
        {"id": "0.0.3", "name": "SPORE OS 0.0.3 «Lichen»", "desc": {"ru": "Актуальный релиз • 1.8 ГБ • Мин: 2 ГБ ОЗУ, 12 ГБ диск", "en": "Latest release • 1.8 GB • Min: 2 GB RAM, 12 GB disk", "de": "Aktuelles Release • 1,8 GB • Min: 2 GB RAM, 12 GB Speicher"}.get(lang, "Latest release • 1.8 GB • Min: 2 GB RAM, 12 GB disk"), "color": (0.64, 1.0, 0.07), "branch": "main", "url": ""},
        {"id": "0.0.2", "name": "SPORE OS 0.0.2 «Sprout»", "desc": {"ru": "Предыдущая сборка • 1.6 ГБ • Мин: 2 ГБ ОЗУ, 10 ГБ диск", "en": "Previous build • 1.6 GB • Min: 2 GB RAM, 10 GB disk", "de": "Vorheriger Build • 1,6 GB • Min: 2 GB RAM, 10 GB Speicher"}.get(lang, "Previous build • 1.6 GB • Min: 2 GB RAM, 10 GB disk"), "color": (0.35, 0.78, 1.0), "branch": "v0.0.2", "url": ""}
    ]
    try:
        req = urllib.request.Request("https://githubusercontent.com", headers={"User-Agent": "SPORE-Recovery"})
        with urllib.request.urlopen(req, timeout=4) as r:
            items = json.loads(r.read().decode()).get("releases", [])
            if items:
                out = []
                for idx, rel in enumerate(items):
                    dm = rel.get("desc", {})
                    dt = dm.get(lang, dm.get("en", "")) if isinstance(dm, dict) else str(dm)
                    rq = rel.get("requirements", {})
                    if rq:
                        sz = f" • {rel['size']}" if rel.get("size") else ""
                        dt = f"{dt}{sz} • RAM {rq.get('ram','2 GB')} / Disk {rq.get('disk','12 GB')}"
                    col = tuple(rel.get("color", [0.64, 1.0, 0.07] if idx == 0 else [0.35, 0.78, 1.0]))
                    out.append({"id": rel.get("version", f"r{idx}"), "name": rel.get("name", ""), "desc": dt, "color": col, "branch": rel.get("branch", "main"), "url": rel.get("sfs_url", "")})
                return out
    except Exception:
        pass
    return fb

def make_round_ver_icon(rgb):
    da = Gtk.DrawingArea()
    da.set_size_request(44, 44)
    def on_draw(_, cr):
        cr.arc(22, 22, 20, 0, 6.283)
        g = cairo.LinearGradient(0, 2, 0, 42)
        g.add_color_stop_rgb(0, min(1.0, rgb[0]*1.15), min(1.0, rgb[1]*1.15), min(1.0, rgb[2]*1.15))
        g.add_color_stop_rgb(1, rgb[0]*0.45, rgb[1]*0.45, rgb[2]*0.45)
        cr.set_source(g); cr.fill_preserve()
        cr.set_source_rgba(1, 1, 1, 0.25); cr.set_line_width(1.2); cr.stroke()
        cr.set_source_rgb(0.07, 0.09, 0.08)
        for cx, cy, r in [(18.5, 23.5, 5.2), (27.5, 17.5, 3.3), (28.2, 27.8, 2.5)]:
            cr.arc(cx, cy, r, 0, 6.283); cr.fill()
        return False
    da.connect("draw", on_draw)
    return da

def make_qr_widget():
    da = Gtk.DrawingArea()
    da.set_size_request(190, 190)
    da.set_halign(Gtk.Align.CENTER)
    def on_draw(_, cr):
        s, r = 190, 16
        cr.new_sub_path()
        cr.arc(s - r, r, r, -1.5708, 0); cr.arc(s - r, s - r, r, 0, 1.5708)
        cr.arc(r, s - r, r, 1.5708, 3.1416); cr.arc(r, r, r, 3.1416, 4.7124)
        cr.close_path()
        cr.set_source_rgb(0.95, 0.96, 0.98); cr.fill()

        n, cell, pad = 21, 7.4, 17.3
        cr.set_source_rgb(0.08, 0.09, 0.11)
        def finder(ox, oy):
            cr.rectangle(pad + ox*cell, pad + oy*cell, 7*cell, 7*cell); cr.fill()
            cr.set_source_rgb(0.95, 0.96, 0.98)
            cr.rectangle(pad + (ox+1)*cell, pad + (oy+1)*cell, 5*cell, 5*cell); cr.fill()
            cr.set_source_rgb(0.08, 0.09, 0.11)
            cr.rectangle(pad + (ox+2)*cell, pad + (oy+2)*cell, 3*cell, 3*cell); cr.fill()
        finder(0, 0); finder(14, 0); finder(0, 14)

        seed = 7732026
        for row in range(n):
            for col in range(n):
                if (row < 8 and col < 8) or (row < 8 and col > 12) or (row > 12 and col < 8):
                    continue
                if 8 <= row <= 12 and 8 <= col <= 12:
                    continue
                if ((row * 31 + col * 17 + seed) ^ (row * col)) % 3 == 0:
                    cr.rectangle(pad + col*cell, pad + row*cell, cell - 0.7, cell - 0.7)
                    cr.fill()
        cr.set_source_rgb(0.64, 1.0, 0.07)
        cr.arc(s/2.0, s/2.0, 13, 0, 6.283); cr.fill()
        cr.set_source_rgb(0.08, 0.09, 0.11)
        cr.arc(s/2.0 - 2.8, s/2.0 - 2.0, 3.2, 0, 6.283); cr.fill()
        cr.arc(s/2.0 + 3.8, s/2.0 + 2.5, 2.3, 0, 6.283); cr.fill()
        return False
    da.connect("draw", on_draw)
    return da

def make_icon_widget(kind):
    da = Gtk.DrawingArea()
    da.set_size_request(56, 56)
    pb_map = {
        "disk": _load_svg_pb(["/opt/spore/installer/icons/recovery-disk.svg"], 56),
        "wifi": _load_svg_pb(["/opt/spore/installer/icons/recovery-wifi.svg"], 56),
        "doc":  _load_svg_pb(["/opt/spore/installer/icons/recovery-doc.svg"], 56),
        "term": _load_svg_pb(["/opt/spore/installer/icons/recovery-term.svg"], 56),
    }
    pb = pb_map.get(kind)
    def _sq(cr, x, y, s, r):
        cr.new_sub_path()
        cr.arc(x + s - r, y + r, r, -1.5708, 0); cr.arc(x + s - r, y + s - r, r, 0, 1.5708)
        cr.arc(x + r, y + s - r, r, 1.5708, 3.1416); cr.arc(x + r, y + r, r, 3.1416, 4.7124)
        cr.close_path()

    def on_draw(_, cr):
        if kind == "spore":
            _sq(cr, 2, 2, 52, 14)
            rim = cairo.LinearGradient(0, 2, 0, 54)
            rim.add_color_stop_rgb(0, 0.81, 1.0, 0.40); rim.add_color_stop_rgb(1, 0.41, 0.69, 0.0)
            cr.set_source(rim); cr.fill()
            _sq(cr, 5.5, 5.5, 45, 11)
            core = cairo.LinearGradient(0, 5, 0, 51)
            core.add_color_stop_rgb(0, 0.13, 0.16, 0.12); core.add_color_stop_rgb(1, 0.07, 0.09, 0.07)
            cr.set_source(core); cr.fill()
            cr.set_source_rgb(0.64, 1.0, 0.07)
            for cx, cy, rad in [(21.5, 29.0, 7.6), (34.5, 20.5, 4.8), (35.5, 35.5, 3.6)]:
                cr.arc(cx, cy, rad, 0, 6.283); cr.fill()
        elif kind in ("disk", "doc"):
            _sq(cr, 2, 2, 52, 14)
            rim = cairo.LinearGradient(0, 2, 0, 54)
            rim.add_color_stop_rgb(0, 0.93, 0.95, 0.97); rim.add_color_stop_rgb(1, 0.55, 0.59, 0.65)
            cr.set_source(rim); cr.fill()
            _sq(cr, 5.5, 5.5, 45, 11)
            core = cairo.LinearGradient(0, 5, 0, 51)
            core.add_color_stop_rgb(0, 0.16, 0.18, 0.22); core.add_color_stop_rgb(1, 0.09, 0.10, 0.13)
            cr.set_source(core); cr.fill()
        if pb:
            x = (56 - pb.get_width()) / 2.0
            y = (56 - pb.get_height()) / 2.0 - (5.5 if kind == "disk" else 0.0)
            Gdk.cairo_set_source_pixbuf(cr, pb, x, y)
            cr.paint()
        return False
    da.connect("draw", on_draw)
    return da

def _svg_img(name, size=15):
    pb = _load_svg_pb([f"/opt/spore/installer/icons/{name}"], size)
    return Gtk.Image.new_from_pixbuf(pb) if pb else Gtk.Label()

def init_xkb_layouts():
    subprocess.run(["setxkbmap", "-layout", "us,ru", "-option", "grp:alt_shift_toggle"], stderr=subprocess.DEVNULL)

def get_current_xkb():
    try:
        out = subprocess.check_output(["xkblayout-state", "print", "%s"], text=True, stderr=subprocess.DEVNULL).strip().upper()
        if out in ("US", "RU"):
            return out
    except Exception:
        pass
    try:
        out = subprocess.check_output(["xset", "-q"], text=True, stderr=subprocess.DEVNULL)
        for line in out.splitlines():
            if "LED mask:" in line:
                mask = int(line.split("LED mask:")[1].strip().split()[0], 16)
                return "RU" if (mask & 0x1000) else "US"
    except Exception:
        pass
    return "US"

def list_spore_avatars():
    base = "/opt/spore/ava"
    if not os.path.isdir(base):
        return []
    res = []
    for root_d, _, files in os.walk(base):
        for fn in sorted(files):
            if fn.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".svg")):
                res.append(os.path.join(root_d, fn))
    return res

def make_round_avatar_da(path_getter, size=66, ring=True):
    da = Gtk.DrawingArea()
    da.set_size_request(size, size)
    def on_draw(_, cr):
        r = size / 2.0
        cr.save()
        cr.arc(r, r, r - 2, 0, 6.283); cr.clip()
        p_img = path_getter() if callable(path_getter) else path_getter
        pb = _load_svg_pb([p_img], size) if p_img else None
        if pb:
            Gdk.cairo_set_source_pixbuf(cr, pb, (size - pb.get_width())/2.0, (size - pb.get_height())/2.0)
            cr.paint()
        else:
            cr.set_source_rgb(0.14, 0.17, 0.14); cr.paint()
            cr.set_source_rgb(0.64, 1.0, 0.07)
            cr.arc(r - 4, r + 2, size * 0.15, 0, 6.283); cr.fill()
            cr.arc(r + 8, r - 6, size * 0.09, 0, 6.283); cr.fill()
        cr.restore()
        if ring:
            cr.arc(r, r, r - 1.5, 0, 6.283)
            cr.set_source_rgba(0.64, 1.0, 0.07, 0.75); cr.set_line_width(1.8); cr.stroke()
        return False
    da.connect("draw", on_draw)
    return da

def get_battery_text():
    for p in glob.glob("/sys/class/power_supply/BAT*/capacity"):
        try:
            return f"{open(p).read().strip()}%"
        except Exception:
            pass
    return ""

class SporeRecoveryApp(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.lang, self.online, self.menu_idx = "en", False, 0
        self.os_size_gb, self.min_disk_gb, self.split_gb = 6.5, 12.0, None
        self.sel_disk, self.sel_ssid, self.confirm_pwr = None, None, None

        self.set_decorated(False); self.set_app_paintable(True)
        scr = self.get_screen()
        if scr.get_rgba_visual():
            self.set_visual(scr.get_rgba_visual())
        self.set_size_request(900, 600); self.set_resizable(False); self.set_position(Gtk.WindowPosition.CENTER)
        self.connect("draw", self._draw_bg)
        self.connect("key-press-event", self._on_key)
        self.connect("destroy", Gtk.main_quit)

        prov = Gtk.CssProvider(); prov.load_from_data(CSS.encode())
        Gtk.StyleContext.add_provider_for_screen(scr, prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); self.add(root)
        root.pack_start(self._build_topbar(), False, False, 0)

        center = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        center.set_valign(Gtk.Align.CENTER); center.set_halign(Gtk.Align.CENTER)
        center.set_margin_bottom(28)
        root.pack_start(center, True, True, 0)

        self.card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.card.get_style_context().add_class("mac-card")
        self.card.set_size_request(505, 450)
        center.pack_start(self.card, False, False, 0)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.NONE, hhomogeneous=True, vhomogeneous=True)
        sw_lock = Gtk.ScrolledWindow()
        sw_lock.set_policy(Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.EXTERNAL)
        sw_lock.set_propagate_natural_width(False)
        sw_lock.set_propagate_natural_height(False)
        sw_lock.add(self.stack)
        self.card.pack_start(sw_lock, True, True, 0)
        self._build_pages()
        self.show_all()
        self._switch_page("welcome_lang")
        init_xkb_layouts()
        self._refresh_net_async()

    def t(self, k):
        return STRINGS[self.lang].get(k, k)

    def _draw_bg(self, w, cr):
        a = w.get_allocation()
        W, H = float(a.width), float(a.height)

        # Строгий серый графитовый фон
        base = cairo.LinearGradient(0, 0, W, H)
        base.add_color_stop_rgb(0.0, 0.09, 0.095, 0.105)
        base.add_color_stop_rgb(0.5, 0.12, 0.125, 0.135)
        base.add_color_stop_rgb(1.0, 0.06, 0.065, 0.075)
        cr.set_source(base); cr.paint()

        # Серые шёлковые волны с яркими чёткими гребнями
        waves = [
            (0.20, 0.62, 0.34, 0.82, (0.20, 0.21, 0.23, 0.55), (0.08, 0.085, 0.095, 0.0), (0.88, 0.90, 0.94, 0.22), 2.0),
            (0.45, 0.22, 0.72, 0.56, (0.24, 0.25, 0.28, 0.48), (0.07, 0.075, 0.085, 0.0), (0.92, 0.94, 0.98, 0.28), 2.2),
            (0.70, 0.78, 0.28, 0.36, (0.18, 0.19, 0.21, 0.52), (0.06, 0.065, 0.075, 0.0), (0.64, 1.00, 0.07, 0.32), 2.2),
        ]
        for y1, c1y, c2y, y2, c_top, c_bot, line_col, lw in waves:
            cr.save()
            cr.move_to(0, H)
            cr.line_to(0, H * y1)
            cr.curve_to(W * 0.33, H * c1y, W * 0.66, H * c2y, W, H * y2)
            cr.line_to(W, H)
            cr.close_path()
            wg = cairo.LinearGradient(0, H * min(y1, y2, c1y, c2y), 0, H)
            wg.add_color_stop_rgba(0.0, *c_top)
            wg.add_color_stop_rgba(1.0, *c_bot)
            cr.set_source(wg); cr.fill()

            cr.move_to(0, H * y1)
            cr.curve_to(W * 0.33, H * c1y, W * 0.66, H * c2y, W, H * y2)
            cr.set_source_rgba(*line_col)
            cr.set_line_width(lw); cr.stroke()
            cr.restore()
        return False

    def _on_key(self, _, ev):
        pg, k = self.stack.get_visible_child_name(), ev.keyval
        if pg == "welcome_lang":
            if k == Gdk.KEY_Up: self._sel_welcome_lang((self.wl_idx - 1) % 3); return True
            if k == Gdk.KEY_Down: self._sel_welcome_lang((self.wl_idx + 1) % 3); return True
            if k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter): self._apply_welcome_lang(); return True
        if pg == "menu":
            if k in (Gdk.KEY_Up, Gdk.KEY_ISO_Left_Tab): self._select_menu_row((self.menu_idx - 1) % 4); self.menu_ebs[self.menu_idx].grab_focus(); return True
            if k in (Gdk.KEY_Down, Gdk.KEY_Tab): self._select_menu_row((self.menu_idx + 1) % 4); self.menu_ebs[self.menu_idx].grab_focus(); return True
            if k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter): self._on_menu_continue(); return True
        elif pg == "versions":
            if k in (Gdk.KEY_Up, Gdk.KEY_Down, Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab) and getattr(self, "ver_rows", []):
                cur = next((i for i, r in enumerate(self.ver_rows) if r.get_style_context().has_class("mac-row-sel")), 0)
                nxt = (cur + (-1 if k in (Gdk.KEY_Up, Gdk.KEY_ISO_Left_Tab) else 1)) % len(self.ver_rows)
                self.ver_rows[nxt].get_parent().emit("button-press-event", Gdk.Event.new(Gdk.EventType.BUTTON_PRESS))
                return True
            if k == Gdk.KEY_Escape: self._switch_page("menu"); return True
            if k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter): self._go_disks(); return True
        elif pg == "disks":
            if k in (Gdk.KEY_Up, Gdk.KEY_Down) and getattr(self, "disk_devs", []):
                cur = self.disk_devs.index(self.sel_disk) if self.sel_disk in self.disk_devs else 0
                nxt = (cur + (1 if k == Gdk.KEY_Down else -1)) % len(self.disk_devs)
                self._pick_disk(self.disk_devs[nxt], self.disk_rows[nxt]); return True
            if k == Gdk.KEY_Escape: self._switch_page("versions"); return True
            if k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and self.b2_next.get_sensitive(): self._go_disk_opts(); return True
        elif pg == "disk_opts":
            if k == Gdk.KEY_Escape: self._go_disks(); return True
            if k == Gdk.KEY_Up: self.rb_wipe.set_active(True); return True
            if k == Gdk.KEY_Down and self.rb_split.get_sensitive(): self.rb_split.set_active(True); return True
            if k == Gdk.KEY_Left and self.rb_split.get_active(): self.scale_split.set_value(self.scale_split.get_value() - 5); return True
            if k == Gdk.KEY_Right and self.rb_split.get_active(): self.scale_split.set_value(self.scale_split.get_value() + 5); return True
            if k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and self.b_do_next.get_sensitive(): self._switch_page("profile"); return True
        elif pg in ("wifi", "docs") and k == Gdk.KEY_Escape:
            self._switch_page("menu"); return True
        elif pg == "profile" and k == Gdk.KEY_Escape:
            if getattr(self, "ava_open", False): self._toggle_ava_overlay(force_close=True)
            else: self._go_disk_opts()
            return True
        return False

    def _build_topbar(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        bar.get_style_context().add_class("top-bar")
        bar.set_size_request(-1, 24)

        brand = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        brand.pack_start(_svg_img("spore-mini.svg", 16), False, False, 0)
        lbl = Gtk.Label()
        lbl.set_markup("<b>SPORE INSTALLER</b>" + ("  <span foreground='#a3ff12' size='small'>[TEST]</span>" if DRY_RUN else ""))
        brand.pack_start(lbl, False, False, 0)
        bar.pack_start(brand, False, False, 0)

        self.sim_offline = False
        if DEV_SIMULATE_OFFLINE:
            self.btn_sim = Gtk.Button(label="SIM: LIVE"); self.btn_sim.get_style_context().add_class("top-item")
            self.btn_sim.set_tooltip_text("Тест: имитация отсутствия интернета")
            self.btn_sim.connect("clicked", self._toggle_sim); bar.pack_end(self.btn_sim, False, False, 0)
        self.btn_net = Gtk.Button(label="...")
        self.btn_net.get_style_context().add_class("top-item")
        self.btn_net.connect("clicked", lambda *_: self._go_wifi())

        b_reb = Gtk.Button()
        b_reb.set_image(_svg_img("reboot.svg", 15))
        b_reb.get_style_context().add_class("top-item")
        b_reb.connect("clicked", lambda *_: self._pwr("reboot"))

        b_off = Gtk.Button()
        b_off.set_image(_svg_img("power.svg", 15))
        b_off.get_style_context().add_class("top-item")
        b_off.connect("clicked", lambda *_: self._pwr("poweroff"))

        for w in (b_off, b_reb, self.btn_net):
            bar.pack_end(w, False, False, 0)
        bat = get_battery_text()
        if bat:
            bbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            bbox.get_style_context().add_class("top-item")
            bbox.pack_start(_svg_img("battery.svg", 17), False, False, 0)
            bbox.pack_start(Gtk.Label(label=bat), False, False, 0)
            bar.pack_end(bbox, False, False, 0)
        return bar

    def _pwr(self, act):
        if DRY_RUN:
            Gtk.main_quit(); return
        if self.confirm_pwr != act:
            self.confirm_pwr = act
            GLib.timeout_add(3000, lambda: setattr(self, "confirm_pwr", None) or False); return
        subprocess.run(["loginctl", act])

    def _sync_xkb_badge(self):
        cur = get_current_xkb()
        if self.b_lang.get_label() != cur:
            self.b_lang.set_label(cur)
        return True

    def _cycle_xkb(self, *_):
        nxt = "ru" if get_current_xkb() == "US" else "us"
        subprocess.run(["setxkbmap", nxt], stderr=subprocess.DEVNULL)
        subprocess.run(["setxkbmap", "-layout", "us,ru", "-option", "grp:alt_shift_toggle"], stderr=subprocess.DEVNULL)
        self.b_lang.set_label(nxt.upper())

    def _sel_welcome_lang(self, idx):
        self.wl_idx = idx
        lid, _, _, _, hdr = self.wl_langs[idx]
        self.lang = lid
        self.target_os_lang = lid
        if hasattr(self, "wl_h"):
            self.wl_h.set_text(hdr)
        self._update_net_badge()
        for i, r in enumerate(self.wl_rows):
            ctx = r.get_style_context(); ctx.remove_class("mac-row"); ctx.remove_class("mac-row-sel")
            ctx.add_class("mac-row-sel" if i == idx else "mac-row")

    def _apply_welcome_lang(self):
        chosen = self.wl_langs[self.wl_idx][0]
        self.lang = chosen
        self.target_os_lang = chosen
        for c in self.stack.get_children():
            self.stack.remove(c)
        self._build_pages()
        self.stack.show_all()
        self._update_net_badge()
        self._switch_page("menu")

    def _toggle_lang(self, *_):
        self.lang = "en" if self.lang == "ru" else "ru"
        cur = self.stack.get_visible_child_name()
        for c in self.stack.get_children():
            self.stack.remove(c)
        self._build_pages(); self.stack.show_all()
        self.stack.set_visible_child_name(cur); self._update_net_badge()

    def _eff_online(self): return bool(getattr(self, "online", False)) and not getattr(self, "sim_offline", False)
    def _toggle_sim(self, *_):
        self.sim_offline = not getattr(self, "sim_offline", False)
        if hasattr(self, "btn_sim"): self.btn_sim.set_label("SIM: OFFLINE" if self.sim_offline else "SIM: LIVE")
        if hasattr(self, "btn_sim_menu"): self.btn_sim_menu.set_label("Тест: Вернуть инет" if self.sim_offline else "Тест: Нет инета")
        self._update_net_badge(); self._select_menu_row(getattr(self, "menu_idx", 0))
    def _make_mac_row(self, kind, title, sub, idx):
        eb = Gtk.EventBox(); eb.set_can_focus(True)
        eb.connect("focus-in-event", lambda *_: (self._select_menu_row(idx), eb.trigger_tooltip_query() if (idx == 0 and not self._eff_online()) else None, False)[-1])
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=15)
        box.get_style_context().add_class("mac-row-sel" if self.menu_idx == idx else "mac-row")
        box.pack_start(make_icon_widget(kind), False, False, 0)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3); vb.set_valign(Gtk.Align.CENTER)
        l1 = Gtk.Label(label=title, xalign=0); l1.get_style_context().add_class("row-title")
        l2 = Gtk.Label(label=sub, xalign=0); l2.set_line_wrap(True); l2.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR); l2.set_max_width_chars(36); l2.set_width_chars(36); l2.get_style_context().add_class("row-sub")
        vb.pack_start(l1, False, False, 0); vb.pack_start(l2, False, False, 0)
        box.pack_start(vb, True, True, 0); eb.add(box)
        def on_click(_, ev):
            self._select_menu_row(idx)
            if ev.type == Gdk.EventType._2BUTTON_PRESS:
                self._on_menu_continue()
        eb.connect("button-press-event", on_click)
        return eb, box

    def _select_menu_row(self, idx):
        self.menu_idx = idx; ok = self._eff_online(); tip = self.t("m0_locked_tip") if not ok else ""
        for i, b in enumerate(self.menu_boxes):
            ctx = b.get_style_context()
            for c in ("mac-row", "mac-row-sel", "mac-row-disabled", "mac-row-disabled-sel"): ctx.remove_class(c)
            ctx.add_class(("mac-row-disabled-sel" if i == idx else "mac-row-disabled") if (i == 0 and not ok) else ("mac-row-sel" if i == idx else "mac-row"))
        if getattr(self, "menu_ebs", None): self.menu_ebs[0].set_tooltip_text(tip)
        if hasattr(self, "net_warn_lbl"): self.net_warn_lbl.set_text(tip); self.net_warn_lbl.set_visible(not ok)
        if hasattr(self, "b_menu_cont"):
            can = (idx != 0) or ok; self.b_menu_cont.set_sensitive(can); self.b_menu_cont.set_tooltip_text(tip if not can else "")

    def _build_pages(self):
        # -1. Initial Installer Language Chooser (EN -> RU -> DE)
        p_wl = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.wl_h = Gtk.Label(label="Choose Language", xalign=0)
        self.wl_h.get_style_context().add_class("h-title")
        p_wl.pack_start(self.wl_h, False, False, 0)

        wl_frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        wl_frame.get_style_context().add_class("list-frame")
        wl_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        self.wl_langs = [
            ("en", "EN", "English", "Full support (installer and SPORE OS system)", "Choose Language"),
            ("ru", "RU", "Русский", "Полная поддержка (установщик и система SPORE OS)", "Выберите язык"),
            ("de", "DE", "Deutsch", "Vollständige Unterstützung (Installer & SPORE OS)", "Sprache wählen")
        ]
        self.wl_idx = ["en", "ru", "de"].index(self.lang) if self.lang in ("en", "ru", "de") else 0
        self.wl_rows = []
        for idx, (lid, code, title, sub, _) in enumerate(self.wl_langs):
            eb = Gtk.EventBox()
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
            row.get_style_context().add_class("mac-row-sel" if idx == self.wl_idx else "mac-row")
            row.pack_start(make_lang_badge(code, "full"), False, False, 0)
            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); vb.set_valign(Gtk.Align.CENTER)
            l1 = Gtk.Label(label=title, xalign=0); l1.get_style_context().add_class("row-title")
            l2 = Gtk.Label(label=sub, xalign=0); l2.get_style_context().add_class("row-sub")
            vb.pack_start(l1, False, False, 0); vb.pack_start(l2, False, False, 0)
            row.pack_start(vb, True, True, 0); eb.add(row)
            def on_wl_click(_, ev, i=idx):
                self._sel_welcome_lang(i)
                if ev.type == Gdk.EventType._2BUTTON_PRESS:
                    self._apply_welcome_lang()
            eb.connect("button-press-event", on_wl_click)
            self.wl_rows.append(row)
            wl_list.pack_start(eb, False, False, 0)

        wl_frame.pack_start(wl_list, True, True, 0)
        p_wl.pack_start(wl_frame, True, True, 0)

        nav_wl = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        b_wl_go = Gtk.Button(label="→"); b_wl_go.get_style_context().add_class("btn-lime")
        b_wl_go.connect("clicked", lambda *_: self._apply_welcome_lang())
        nav_wl.pack_end(b_wl_go, False, False, 0)
        p_wl.pack_end(nav_wl, False, False, 0)
        self.stack.add_named(p_wl, "welcome_lang")

        p0 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.menu_boxes, self.menu_ebs = [], []
        items = [("spore", "m0_t", "m0_s"), ("wifi", "m1_t", "m1_s"), ("doc", "m2_t", "m2_s"), ("term", "m3_t", "m3_s")]
        for idx, (k, tk, sk) in enumerate(items):
            eb, box = self._make_mac_row(k, self.t(tk), self.t(sk), idx)
            self.menu_ebs.append(eb); self.menu_boxes.append(box); p0.pack_start(eb, False, False, 0)
        nav0 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.net_warn_lbl = Gtk.Label(xalign=0); self.net_warn_lbl.set_line_wrap(True); self.net_warn_lbl.get_style_context().add_class("net-lock-banner"); self.net_warn_lbl.set_no_show_all(True); p0.pack_start(self.net_warn_lbl, False, False, 2)
        self.b_menu_cont = Gtk.Button(label=self.t("cont")); self.b_menu_cont.get_style_context().add_class("btn-mac"); self.b_menu_cont.connect("clicked", self._on_menu_continue)
        if DEV_SIMULATE_OFFLINE:
            self.btn_sim_menu = Gtk.Button(label="Тест: Нет инета")
            self.btn_sim_menu.get_style_context().add_class("btn-mac")
            self.btn_sim_menu.connect("clicked", self._toggle_sim)
            nav0.pack_start(self.btn_sim_menu, False, False, 0)
        nav0.pack_end(self.b_menu_cont, False, False, 0); GLib.idle_add(lambda: self._select_menu_row(0) or False); p0.pack_end(nav0, False, False, 0)
        self.stack.add_named(p0, "menu")
        self._build_subpages()

    def _build_subpages(self):
        # 1. Wi-Fi (macOS grouped list style)
        p1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        wh = Gtk.Label(label=self.t("wifi_hdr"), xalign=0); wh.get_style_context().add_class("h-title")
        p1.pack_start(wh, False, False, 0)

        frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        frame.get_style_context().add_class("list-frame")
        sc = Gtk.ScrolledWindow(); sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.wifi_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        sc.add(self.wifi_box); frame.pack_start(sc, True, True, 0)
        p1.pack_start(frame, True, True, 0)

        wrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.wifi_pass = Gtk.Entry(placeholder_text=self.t("pass"), visibility=False)
        self.wifi_pass.connect("activate", self._on_wifi_connect)
        self.btn_wconn = Gtk.Button(label=self.t("conn")); self.btn_wconn.get_style_context().add_class("btn-mac")
        self.btn_wconn.connect("clicked", self._on_wifi_connect)
        wrow.pack_start(self.wifi_pass, True, True, 0); wrow.pack_start(self.btn_wconn, False, False, 0)
        p1.pack_start(wrow, False, False, 0)

        nav1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        bb1 = Gtk.Button(label=self.t("back")); bb1.get_style_context().add_class("btn-mac")
        bb1.connect("clicked", lambda *_: self._switch_page("menu"))
        bs1 = Gtk.Button(label=self.t("scan")); bs1.get_style_context().add_class("btn-mac")
        bs1.connect("clicked", lambda *_: self._populate_wifi())
        nav1.pack_start(bb1, False, False, 0); nav1.pack_end(bs1, False, False, 0)
        p1.pack_end(nav1, False, False, 0); self.stack.add_named(p1, "wifi")

        # 1.5 Versions (GitHub)
        p_ver = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        vh = Gtk.Label(label=self.t("ver_hdr"), xalign=0); vh.get_style_context().add_class("h-title")
        vs = Gtk.Label(label=self.t("ver_sub"), xalign=0); vs.get_style_context().add_class("row-sub")
        p_ver.pack_start(vh, False, False, 0); p_ver.pack_start(vs, False, False, 0)
        vframe = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); vframe.get_style_context().add_class("list-frame")
        vsc = Gtk.ScrolledWindow(); self.ver_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        vsc.add(self.ver_box); vframe.pack_start(vsc, True, True, 0); p_ver.pack_start(vframe, True, True, 0)
        nav_v = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        bbv = Gtk.Button(label=self.t("back")); bbv.get_style_context().add_class("btn-mac")
        bbv.connect("clicked", lambda *_: self._switch_page("menu"))
        self.bv_next = Gtk.Button(label=self.t("cont")); self.bv_next.get_style_context().add_class("btn-lime")
        self.bv_next.connect("clicked", lambda *_: self._go_disks())
        nav_v.pack_start(bbv, False, False, 0); nav_v.pack_end(self.bv_next, False, False, 0)
        p_ver.pack_end(nav_v, False, False, 0); self.stack.add_named(p_ver, "versions")

        # 1.7 Net Check Spinner Page
        p_chk = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        p_chk.set_valign(Gtk.Align.CENTER); p_chk.set_halign(Gtk.Align.CENTER)
        ico_chk = make_icon_widget("spore"); ico_chk.set_halign(Gtk.Align.CENTER)
        self.chk_spin = Gtk.Spinner(); self.chk_spin.set_size_request(28, 28)
        self.lbl_chk = Gtk.Label(label=self.t("chk_hdr")); self.lbl_chk.get_style_context().add_class("h-title")
        self.sub_chk = Gtk.Label(label=self.t("chk_sub"))
        self.sub_chk.set_line_wrap(True); self.sub_chk.set_max_width_chars(38); self.sub_chk.set_justify(Gtk.Justification.CENTER)
        self.sub_chk.get_style_context().add_class("row-sub")

        self.chk_btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.chk_btns.set_halign(Gtk.Align.CENTER); self.chk_btns.set_no_show_all(True)
        b_cb = Gtk.Button(label=self.t("back")); b_cb.get_style_context().add_class("btn-mac")
        b_cb.connect("clicked", lambda *_: self._switch_page("menu"))
        b_cw = Gtk.Button(label=self.t("to_wifi")); b_cw.get_style_context().add_class("btn-lime")
        b_cw.connect("clicked", lambda *_: self._go_wifi())
        self.chk_btns.pack_start(b_cb, False, False, 0); self.chk_btns.pack_start(b_cw, False, False, 0)

        p_chk.pack_start(ico_chk, False, False, 0)
        p_chk.pack_start(self.chk_spin, False, False, 4)
        p_chk.pack_start(self.lbl_chk, False, False, 0)
        p_chk.pack_start(self.sub_chk, False, False, 0)
        p_chk.pack_start(self.chk_btns, False, False, 8)
        self.stack.add_named(p_chk, "netcheck")

        # 2. Disks
        p2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        dh = Gtk.Label(label=self.t("disk_hdr"), xalign=0); dh.get_style_context().add_class("h-title")
        dw = Gtk.Label(label=self.t("disk_warn"), xalign=0); dw.get_style_context().add_class("warn-txt")
        p2.pack_start(dh, False, False, 0); p2.pack_start(dw, False, False, 0)
        dframe = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); dframe.get_style_context().add_class("list-frame")
        dsc = Gtk.ScrolledWindow(); self.disk_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        dsc.add(self.disk_box); dframe.pack_start(dsc, True, True, 0); p2.pack_start(dframe, True, True, 0)
        nav2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        bb2 = Gtk.Button(label=self.t("back")); bb2.get_style_context().add_class("btn-mac"); bb2.connect("clicked", lambda *_: self._switch_page("versions"))
        self.b2_next = Gtk.Button(label=self.t("cont")); self.b2_next.get_style_context().add_class("btn-lime"); self.b2_next.set_sensitive(False)
        self.b2_next.connect("clicked", lambda *_: self._go_disk_opts())
        nav2.pack_start(bb2, False, False, 0); nav2.pack_end(self.b2_next, False, False, 0); p2.pack_end(nav2, False, False, 0); self.stack.add_named(p2, "disks")

        # 2.5 Disk Partition Options
        p_dopt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        dhb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        dhb.pack_start(_svg_img("recovery-disk.svg", 40), False, False, 0)
        dtb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3); dtb.set_valign(Gtk.Align.CENTER)
        self.lbl_dtitle = Gtk.Label(xalign=0); self.lbl_dtitle.get_style_context().add_class("h-title")
        self.lbl_dinfo = Gtk.Label(xalign=0); self.lbl_dinfo.get_style_context().add_class("row-sub")
        dtb.pack_start(self.lbl_dtitle, False, False, 0); dtb.pack_start(self.lbl_dinfo, False, False, 0)
        dhb.pack_start(dtb, True, True, 0); p_dopt.pack_start(dhb, False, False, 0)

        self.bar_da = Gtk.DrawingArea(); self.bar_da.set_size_request(-1, 22); self.bar_da.connect("draw", self._draw_disk_bar)
        self.lbl_legend = Gtk.Label(xalign=0); self.lbl_legend.get_style_context().add_class("row-sub")
        p_dopt.pack_start(self.bar_da, False, False, 2); p_dopt.pack_start(self.lbl_legend, False, False, 0)

        self.rb_wipe = Gtk.RadioButton.new_with_label_from_widget(None, {"ru": "Стереть весь диск и установить SPORE OS", "en": "Erase entire disk and install SPORE OS", "de": "Gesamte Festplatte löschen und SPORE OS installieren"}[self.lang])
        self.rb_split = Gtk.RadioButton.new_with_label_from_widget(self.rb_wipe, {"ru": "Разделить диск (сохранить данные)", "en": "Split disk (keep existing data)", "de": "Festplatte teilen (Daten behalten)"}[self.lang])
        self.rb_wipe.connect("toggled", self._on_dmode_changed)
        p_dopt.pack_start(self.rb_wipe, False, False, 2); p_dopt.pack_start(self.rb_split, False, False, 0)

        self.split_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.lbl_split_val = Gtk.Label(xalign=0); self.lbl_split_val.get_style_context().add_class("field-lbl")
        self.scale_split = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 15, 100, 1); self.scale_split.set_draw_value(False)
        self.scale_split.connect("value-changed", self._on_split_slider)
        self.split_box.pack_start(self.lbl_split_val, False, False, 0); self.split_box.pack_start(self.scale_split, False, False, 0)
        p_dopt.pack_start(self.split_box, False, False, 2)

        self.lbl_space_ok = Gtk.Label(xalign=0); self.lbl_space_ok.set_line_wrap(True); self.lbl_space_ok.set_max_width_chars(40); self.lbl_space_ok.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        p_dopt.pack_start(self.lbl_space_ok, False, False, 2)

        nav_do = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        bb_do = Gtk.Button(label=self.t("back")); bb_do.get_style_context().add_class("btn-mac"); bb_do.connect("clicked", lambda *_: self._go_disks())
        self.b_do_next = Gtk.Button(label=self.t("cont")); self.b_do_next.get_style_context().add_class("btn-lime")
        self.b_do_next.connect("clicked", lambda *_: self._switch_page("profile"))
        nav_do.pack_start(bb_do, False, False, 0); nav_do.pack_end(self.b_do_next, False, False, 0)
        p_dopt.pack_end(nav_do, False, False, 0); self.stack.add_named(p_dopt, "disk_opts")

        # 3. Profile (Complete: Avatar + User/Host/Pass + Target OS Language + Validation)
        p3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        ph = Gtk.Label(label=self.t("prof_hdr"), xalign=0); ph.get_style_context().add_class("h-title")
        p3.pack_start(ph, False, False, 0)

        avas = list_spore_avatars()
        self.all_avatars = avas
        self.sel_avatar = avas[0] if avas else None
        self.ava_open = False

        ov = Gtk.Overlay()
        form_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)

        ava_eb = Gtk.EventBox(); ava_eb.set_valign(Gtk.Align.START)
        self.ava_da = make_round_avatar_da(lambda: self.sel_avatar, size=76, ring=True)
        ava_eb.add(self.ava_da)
        ava_eb.connect("button-press-event", lambda *_: self._toggle_ava_overlay())

        fields_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        self.e_user = Gtk.Entry(placeholder_text=self.t("user"))
        self.e_host = Gtk.Entry(text="spore-pc", placeholder_text=self.t("host"))
        self.e_pass = Gtk.Entry(placeholder_text=self.t("pwd"), visibility=False)
        for ent in (self.e_user, self.e_host, self.e_pass):
            ent.connect("changed", self._validate_profile)
        fields_col.pack_start(self.e_user, False, False, 0)
        fields_col.pack_start(self.e_host, False, False, 0)
        fields_col.pack_start(self.e_pass, False, False, 0)

        top_row.pack_start(ava_eb, False, False, 0)
        top_row.pack_start(fields_col, True, True, 0)
        form_box.pack_start(top_row, False, False, 2)

        # Строка выбора языка устанавливаемой ОС и часового пояса
        loc_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.cb_os_lang = Gtk.ComboBoxText()
        self.cb_os_lang.append("ru", "Язык системы: Русский (RU)")
        self.cb_os_lang.append("en", "System Language: English (EN)")
        self.cb_os_lang.set_active_id(self.lang)

        k_pfx = {"ru": "2-я раскладка", "en": "2nd layout", "de": "2. Layout"}.get(self.lang, "2-я раскладка")
        k_none = {"ru": "Нет", "en": "None", "de": "Keine"}.get(self.lang, "Нет")
        self.cb_kbd2 = Gtk.ComboBoxText()
        self.cb_kbd2.append("us", f"{k_pfx}: English (US)")
        self.cb_kbd2.append("ru", f"{k_pfx}: Русский (RU)")
        self.cb_kbd2.append("de", f"{k_pfx}: Deutsch (DE)")
        self.cb_kbd2.append("none", f"{k_pfx}: {k_none}")
        self.cb_kbd2.set_active_id("ru" if self.lang == "en" else "us")

        self.cb_tz = Gtk.ComboBoxText()
        for tz in ("Europe/Moscow", "Europe/Amsterdam", "Europe/Berlin", "Asia/Almaty", "Asia/Yekaterinburg", "UTC"):
            self.cb_tz.append(tz, tz)
        self.cb_tz.set_active_id("Europe/Amsterdam" if self.lang == "de" else "Europe/Moscow")

        loc_row.pack_start(self.cb_kbd2, True, True, 0)
        loc_row.pack_start(self.cb_tz, True, True, 0)
        form_box.pack_start(loc_row, False, False, 2)

        gpu = rback.detect_gpus()
        g_msgs = {
            "ru": (f"Графика ({len(gpu['list'])} GPU): автонастройка драйверов", "Графика: стандартный видеодрайвер",
                   "Гибридная графика (iGPU + NVIDIA) — драйверы поставятся автоматически", "Видеокарта NVIDIA — драйверы поставятся автоматически"),
            "en": (f"Graphics ({len(gpu['list'])} GPU): auto driver setup", "Graphics: standard video driver",
                   "Hybrid graphics (iGPU + NVIDIA) — drivers will be installed automatically", "NVIDIA GPU detected — drivers will be installed automatically"),
            "de": (f"Grafik ({len(gpu['list'])} GPU): automatische Treiber", "Grafik: Standard-Videotreiber",
                   "Hybrid-Grafik (iGPU + NVIDIA) — Treiber werden automatisch installiert", "NVIDIA-Grafikkarte erkannt — Treiber werden automatisch installiert")
        }[self.lang]
        gpu_txt = g_msgs[0] if gpu["list"] else g_msgs[1]
        if gpu["nvidia"] and gpu["hybrid"]: gpu_txt = g_msgs[2]
        elif gpu["nvidia"]: gpu_txt = g_msgs[3]
        lbl_gpu = Gtk.Label(xalign=0); lbl_gpu.set_line_wrap(True); lbl_gpu.set_max_width_chars(46)
        lbl_gpu.set_markup(f"<span foreground='#8c96a6' size='small'>● {gpu_txt}</span>")
        form_box.pack_start(lbl_gpu, False, False, 0)

        self.lbl_prof_err = Gtk.Label(xalign=0)
        h_init = {"ru": "Заполните логин (только латиница) и пароль для продолжения",
                  "en": "Enter a lowercase username and password to continue",
                  "de": "Benutzernamen (Kleinbuchstaben) und Passwort eingeben"}[self.lang]
        self.lbl_prof_err.set_markup(f"<span foreground='#8c96a6' size='small'>{h_init}</span>")
        form_box.pack_start(self.lbl_prof_err, False, False, 0)
        ov.add(form_box)

        self.ava_overlay_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.ava_overlay_box.set_no_show_all(True)
        self.ava_overlay_box.get_style_context().add_class("ava-sheet")
        asc = Gtk.ScrolledWindow(); asc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.ava_grid = Gtk.FlowBox(); self.ava_grid.set_min_children_per_line(4); self.ava_grid.set_max_children_per_line(4)
        self.ava_grid.set_selection_mode(Gtk.SelectionMode.NONE); self.ava_grid.set_row_spacing(12); self.ava_grid.set_column_spacing(12)
        self.ava_grid.set_valign(Gtk.Align.CENTER); self.ava_grid.set_halign(Gtk.Align.CENTER)
        asc.add(self.ava_grid); self.ava_overlay_box.pack_start(asc, True, True, 0)
        ov.add_overlay(self.ava_overlay_box)
        p3.pack_start(ov, True, True, 0)

        nav3 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.bb3 = Gtk.Button(label=self.t("back")); self.bb3.get_style_context().add_class("btn-mac")
        self.bb3.connect("clicked", lambda *_: self._go_disk_opts())
        self.bi = Gtk.Button(label=self.t("inst")); self.bi.get_style_context().add_class("btn-lime")
        self.bi.set_sensitive(False)
        self.bi.connect("clicked", self._on_prof_right_btn)
        nav3.pack_start(self.bb3, False, False, 0); nav3.pack_end(self.bi, False, False, 0)
        p3.pack_end(nav3, False, False, 0); self.stack.add_named(p3, "profile")

        # 3.5 Docs & QR
        p_doc = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        doch = Gtk.Label(label=self.t("doc_hdr")); doch.get_style_context().add_class("h-title")
        p_doc.pack_start(doch, False, False, 0)

        dcol = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        dcol.set_valign(Gtk.Align.CENTER); dcol.set_halign(Gtk.Align.CENTER)
        dcol.pack_start(make_qr_widget(), False, False, 0)

        dlbl = Gtk.Label(label=self.t("doc_sub"))
        dlbl.set_line_wrap(True); dlbl.set_max_width_chars(44); dlbl.set_justify(Gtk.Justification.CENTER)
        dlbl.get_style_context().add_class("row-sub")
        durl = Gtk.Label()
        durl.set_markup("<span foreground='#a3ff12'><b>https://github.com/RUSL0n773/spore-os</b></span>")
        dcol.pack_start(dlbl, False, False, 0)
        dcol.pack_start(durl, False, False, 0)
        p_doc.pack_start(dcol, True, True, 0)

        navd = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        bbd = Gtk.Button(label=self.t("back")); bbd.get_style_context().add_class("btn-mac")
        bbd.connect("clicked", lambda *_: self._switch_page("menu"))
        navd.pack_start(bbd, False, False, 0); p_doc.pack_end(navd, False, False, 0)
        self.stack.add_named(p_doc, "docs")

        # 3.8 Final Confirmation Page
        p_conf = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        ch = Gtk.Label(label={"ru": "Подтверждение установки", "en": "Confirm Installation", "de": "Installation bestätigen"}[self.lang], xalign=0); ch.get_style_context().add_class("h-title")
        cs = Gtk.Label(label={"ru": "Проверьте выбранные параметры перед началом записи на диск.", "en": "Review your settings before writing to disk.", "de": "Überprüfen Sie Ihre Einstellungen vor dem Schreiben auf das Laufwerk."}[self.lang], xalign=0); cs.get_style_context().add_class("row-sub")
        p_conf.pack_start(ch, False, False, 0); p_conf.pack_start(cs, False, False, 0)

        cframe = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        cframe.get_style_context().add_class("list-frame")
        self.lbl_conf_summary = Gtk.Label(xalign=0)
        self.lbl_conf_summary.set_line_wrap(True); self.lbl_conf_summary.set_max_width_chars(46)
        self.lbl_conf_summary.set_margin_start(12); self.lbl_conf_summary.set_margin_end(12)
        self.lbl_conf_summary.set_margin_top(10); self.lbl_conf_summary.set_margin_bottom(10)
        cframe.pack_start(self.lbl_conf_summary, False, False, 0)
        p_conf.pack_start(cframe, False, False, 2)

        self.warn_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.warn_card.get_style_context().add_class("warn-box-red")
        self.warn_icon_holder = Gtk.Box()
        self.warn_icon_holder.set_valign(Gtk.Align.CENTER)
        self.lbl_conf_warn = Gtk.Label(xalign=0)
        self.lbl_conf_warn.set_line_wrap(True); self.lbl_conf_warn.set_max_width_chars(40)
        self.warn_card.pack_start(self.warn_icon_holder, False, False, 0)
        self.warn_card.pack_start(self.lbl_conf_warn, True, True, 0)
        p_conf.pack_start(self.warn_card, False, False, 2)

        nav_c = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        bbc = Gtk.Button(label=self.t("back")); bbc.get_style_context().add_class("btn-mac")
        bbc.connect("clicked", lambda *_: self._switch_page("profile"))
        bgo_inst = Gtk.Button(label={"ru": "Начать установку", "en": "Start Installation", "de": "Installation starten"}[self.lang]); bgo_inst.get_style_context().add_class("btn-lime")
        bgo_inst.connect("clicked", self._execute_install)
        nav_c.pack_start(bbc, False, False, 0); nav_c.pack_end(bgo_inst, False, False, 0)
        p_conf.pack_end(nav_c, False, False, 0)
        self.stack.add_named(p_conf, "confirm")

        # 4. Install with Live Logs & 5. Done
        p4 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        top_i = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        top_i.pack_start(make_icon_widget("spore"), False, False, 0)
        vib = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3); vib.set_valign(Gtk.Align.CENTER)
        self.lbl_step = Gtk.Label(label="Подготовка к установке...", xalign=0); self.lbl_step.get_style_context().add_class("h-title")
        self.lbl_pct = Gtk.Label(label="0%", xalign=0); self.lbl_pct.get_style_context().add_class("row-sub")
        vib.pack_start(self.lbl_step, False, False, 0); vib.pack_start(self.lbl_pct, False, False, 0)
        top_i.pack_start(vib, True, True, 0)
        p4.pack_start(top_i, False, False, 0)

        self.pbar = Gtk.ProgressBar()
        p4.pack_start(self.pbar, False, False, 2)

        lframe = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); lframe.get_style_context().add_class("list-frame")
        self.log_scroll = Gtk.ScrolledWindow(); self.log_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.log_view = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        self.log_view.get_style_context().add_class("log-view")
        self.log_buf = self.log_view.get_buffer()
        self.log_scroll.add(self.log_view); lframe.pack_start(self.log_scroll, True, True, 0)
        p4.pack_start(lframe, True, True, 0)
        self.stack.add_named(p4, "install")

        p5 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); p5.set_valign(Gtk.Align.CENTER)
        ico5 = make_icon_widget("spore"); ico5.set_halign(Gtk.Align.CENTER)
        l5 = Gtk.Label(label=self.t("done_hdr")); l5.get_style_context().add_class("h-title")
        s5 = Gtk.Label(label=self.t("done_sub")); s5.get_style_context().add_class("row-sub")
        br = Gtk.Button(label=self.t("reboot")); br.get_style_context().add_class("btn-lime"); br.set_halign(Gtk.Align.CENTER)
        br.connect("clicked", lambda *_: Gtk.main_quit() if DRY_RUN else subprocess.run(["loginctl", "reboot"]))
        p5.pack_start(ico5, False, False, 0); p5.pack_start(l5, False, False, 0); p5.pack_start(s5, False, False, 0); p5.pack_start(br, False, False, 8); self.stack.add_named(p5, "done")

    def _switch_page(self, page_name, prep_fn=None, card_size=(505, 450)):
        if getattr(self, "_animating", False):
            return
        self._animating = True
        def fade_out():
            op = self.stack.get_opacity() - 0.14
            if op > 0.0:
                self.stack.set_opacity(op); return True
            self.stack.set_opacity(0.0)
            if prep_fn: prep_fn()
            self.card.set_size_request(*card_size)
            self.stack.set_visible_child_name(page_name)
            GLib.timeout_add(400, start_fade_in); return False
        def start_fade_in():
            GLib.timeout_add(16, fade_in); return False
        def fade_in():
            op = self.stack.get_opacity() + 0.14
            if op < 1.0:
                self.stack.set_opacity(op); return True
            self.stack.set_opacity(1.0); self._animating = False; return False
        GLib.timeout_add(16, fade_out)

    def _on_menu_continue(self, *_):
        if self.menu_idx == 1:
            self._go_wifi()
        elif self.menu_idx == 2:
            self._switch_page("docs")
        elif self.menu_idx == 3:
            subprocess.Popen(["xfce4-terminal"], start_new_session=True, close_fds=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            if not self._eff_online(): self._select_menu_row(0); return
            self._go_versions()

    def _refresh_net_async(self):
        threading.Thread(target=lambda: GLib.idle_add(self._set_online, rnet.check_internet()), daemon=True).start()

    def _set_online(self, ok):
        self.online = ok; self._update_net_badge(); self._select_menu_row(getattr(self, "menu_idx", 0))

    def _update_net_badge(self):
        eff = self._eff_online(); dot = "<span foreground='#a3ff12'>●</span> " if eff else "<span foreground='#ff6961'>●</span> "
        self.btn_net.get_child().set_markup(dot + self.t("net_ok" if eff else "net_no"))

    def _go_wifi(self):
        self._switch_page("wifi", self._populate_wifi)

    def _populate_wifi(self):
        for c in self.wifi_box.get_children():
            self.wifi_box.remove(c)
        lbl_wait = Gtk.Label(label="Поиск сетей Wi-Fi..." if self.lang == "ru" else "Scanning Wi-Fi networks...")
        lbl_wait.get_style_context().add_class("row-sub")
        lbl_wait.set_margin_top(24)
        self.wifi_box.pack_start(lbl_wait, False, False, 0)
        self.wifi_box.show_all()

        def worker():
            nets = rnet.scan_wifi()
            GLib.idle_add(self._render_wifi_list, nets)
        threading.Thread(target=worker, daemon=True).start()

    def _render_wifi_list(self, nets):
        for c in self.wifi_box.get_children():
            self.wifi_box.remove(c)
        self.wifi_rows = []
        for n in nets:
            eb = Gtk.EventBox()
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            row.get_style_context().add_class("net-row-sel" if n["ssid"] == self.sel_ssid else "net-row")
            if n["active"]:
                row.pack_start(_svg_img("check.svg", 14), False, False, 0)
            l_name = Gtk.Label(xalign=0)
            l_name.set_markup(f"<b>{GLib.markup_escape_text(n['ssid'])}</b>")
            row.pack_start(l_name, True, True, 0)
            l_sig = Gtk.Label(label=f"{n['signal']}%")
            l_sig.get_style_context().add_class("row-sub")
            row.pack_end(l_sig, False, False, 0)
            if n["secure"]:
                row.pack_end(_svg_img("lock.svg", 13), False, False, 0)
            eb.add(row)
            def on_pick(_, __, ssid=n["ssid"], bx=row):
                self.sel_ssid = ssid
                for r in self.wifi_rows:
                    ctx = r.get_style_context(); ctx.remove_class("net-row"); ctx.remove_class("net-row-sel")
                    ctx.add_class("net-row-sel" if r is bx else "net-row")
                self.wifi_pass.grab_focus()
            eb.connect("button-press-event", on_pick)
            self.wifi_rows.append(row); self.wifi_box.pack_start(eb, False, False, 0)
        self.wifi_box.show_all()

    def _on_wifi_connect(self, *_):
        if not self.sel_ssid:
            return
        pw = self.wifi_pass.get_text()
        def work():
            ok, _ = rnet.connect_wifi(self.sel_ssid, pw)
            GLib.idle_add(self._set_online, ok and rnet.check_internet()); GLib.idle_add(self._populate_wifi)
        threading.Thread(target=work, daemon=True).start()

    def _go_versions(self):
        self.sel_branch = "main"
        for c in self.ver_box.get_children():
            self.ver_box.remove(c)
        self.ver_rows = []
        for idx, rel in enumerate(fetch_github_releases(self.lang)):
            eb = Gtk.EventBox()
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
            row.get_style_context().add_class("mac-row-sel" if idx == 0 else "mac-row")
            row.pack_start(make_round_ver_icon(rel["color"]), False, False, 0)
            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); vb.set_valign(Gtk.Align.CENTER)
            l1 = Gtk.Label(label=rel["name"], xalign=0); l1.get_style_context().add_class("row-title")
            l2 = Gtk.Label(label=rel["desc"], xalign=0); l2.get_style_context().add_class("row-sub")
            vb.pack_start(l1, False, False, 0); vb.pack_start(l2, False, False, 0)
            row.pack_start(vb, True, True, 0); eb.add(row)
            def on_pick(_, __, br=rel["branch"], bx=row):
                self.sel_branch = br
                for r in self.ver_rows:
                    ctx = r.get_style_context(); ctx.remove_class("mac-row"); ctx.remove_class("mac-row-sel")
                    ctx.add_class("mac-row-sel" if r is bx else "mac-row")
            eb.connect("button-press-event", on_pick)
            self.ver_rows.append(row); self.ver_box.pack_start(eb, False, False, 0)
        self.ver_box.show_all()
        self._switch_page("versions")

    def _check_net_before_disks(self):
        def prep():
            self.lbl_chk.set_text(self.t("chk_hdr"))
            self.sub_chk.set_text(self.t("chk_sub"))
            self.chk_btns.hide()
            self.chk_spin.show()
            self.chk_spin.start()
        self._switch_page("netcheck", prep)

        def worker():
            import time
            time.sleep(0.8)
            ok = rnet.check_internet()
            if ok:
                self.os_size_gb, self.min_disk_gb = fetch_os_size_gb()
            GLib.idle_add(self._on_netcheck_done, ok)
        threading.Thread(target=worker, daemon=True).start()

    def _on_netcheck_done(self, ok):
        ok = bool(ok or DRY_RUN)
        self.chk_spin.stop()
        self._set_online(ok)
        if ok:
            self._go_disks()
        else:
            self.chk_spin.hide()
            self.lbl_chk.set_text(self.t("net_no"))
            self.sub_chk.set_text(self.t("chk_fail"))
            self.chk_btns.show()
            for child in self.chk_btns.get_children():
                child.show()

    def _go_os_lang(self):
        if not getattr(self, "target_os_lang", None):
            self.target_os_lang = "ru"
        for c in self.lang_box.get_children():
            self.lang_box.remove(c)
        self.lang_rows = []
        for item in OS_LANGUAGES:
            eb = Gtk.EventBox()
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            row.get_style_context().add_class("mac-row-sel" if item["id"] == self.target_os_lang else "mac-row")
            row.pack_start(make_lang_badge(item["code"], item["level"]), False, False, 0)
            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); vb.set_valign(Gtk.Align.CENTER)
            l1 = Gtk.Label(label=item["name"], xalign=0); l1.get_style_context().add_class("row-title")
            l2 = Gtk.Label(label=item["status"], xalign=0); l2.get_style_context().add_class("row-sub")
            vb.pack_start(l1, False, False, 0); vb.pack_start(l2, False, False, 0)
            row.pack_start(vb, True, True, 0); eb.add(row)
            def on_pick(_, __, lid=item["id"], bx=row):
                self.target_os_lang = lid
                for r in self.lang_rows:
                    ctx = r.get_style_context(); ctx.remove_class("mac-row"); ctx.remove_class("mac-row-sel")
                    ctx.add_class("mac-row-sel" if r is bx else "mac-row")
            eb.connect("button-press-event", on_pick)
            self.lang_rows.append(row); self.lang_box.pack_start(eb, False, False, 0)
        self.lang_box.show_all()
        self._switch_page("os_lang")

    def _go_disks(self):
        for c in self.disk_box.get_children():
            self.disk_box.remove(c)
        disks = rback.list_disks() or ([{"dev": "/dev/vda", "model": "Virtual NVMe (Test)", "size_gb": 32.0}] if DRY_RUN else [])
        self.disk_rows = []
        self.disk_devs = []
        for d in disks:
            eb = Gtk.EventBox(); box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14); box.get_style_context().add_class("mac-row")
            box.pack_start(_svg_img("recovery-disk.svg", 40), False, False, 0)
            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); vb.set_valign(Gtk.Align.CENTER)
            l1 = Gtk.Label(label=f"{d['model']} ({d['size_gb']} GB)", xalign=0); l1.get_style_context().add_class("row-title")
            l2 = Gtk.Label(label=d["dev"], xalign=0); l2.get_style_context().add_class("row-sub")
            vb.pack_start(l1, False, False, 0); vb.pack_start(l2, False, False, 0); box.pack_start(vb, True, True, 0); eb.add(box)
            eb.connect("button-press-event", lambda _, __, dev=d["dev"], bx=box: self._pick_disk(dev, bx))
            self.disk_rows.append(box); self.disk_devs.append(d["dev"])
            self.disk_box.pack_start(eb, False, False, 0)
        if self.disk_rows:
            self._pick_disk(self.disk_devs[0], self.disk_rows[0])
        self.disk_box.show_all(); self._switch_page("disks")

    def _pick_disk(self, dev, active_box):
        self.sel_disk = dev; self.b2_next.set_sensitive(True)
        for bx in self.disk_rows:
            ctx = bx.get_style_context(); ctx.remove_class("mac-row"); ctx.remove_class("mac-row-sel")
            ctx.add_class("mac-row-sel" if bx is active_box else "mac-row")

    def _go_disk_opts(self):
        info = rback.inspect_disk(self.sel_disk)
        if info["total_gb"] == 0 and DRY_RUN:
            info = {"dev": self.sel_disk, "model": "Virtual NVMe SSD", "total_gb": 512.0, "used_gb": 140.0, "free_gb": 372.0, "can_split": True, "max_split_gb": 240, "split_reason": "NTFS"}
        self.disk_info = info
        tot, used, free = info["total_gb"], info["used_gb"], info["free_gb"]
        self.lbl_dtitle.set_text(f"{info['model']} — {tot} GB")
        self.lbl_dinfo.set_text({"ru": f"Занято: {used} ГБ • Свободно: {free} ГБ • ОС: ~{self.os_size_gb} ГБ", "en": f"Used: {used} GB • Free: {free} GB • OS: ~{self.os_size_gb} GB", "de": f"Belegt: {used} GB • Frei: {free} GB • OS: ~{self.os_size_gb} GB"}[self.lang])
        self.b_do_next.set_sensitive(tot >= self.min_disk_gb)
        self.rb_wipe.set_active(True); self.split_gb = None; self.rb_split.set_sensitive(info["can_split"])
        sp_p = {"ru": "Разделить диск", "en": "Split disk", "de": "Festplatte teilen"}[self.lang]
        sp_n = {"ru": "недоступно", "en": "unavailable", "de": "nicht verfügbar"}[self.lang]
        if info["can_split"]:
            self.rb_split.set_label(f"{sp_p} ({info['split_reason']})")
            self.scale_split.set_range(15, max(16, info["max_split_gb"])); self.scale_split.set_value(min(60, info["max_split_gb"]))
        else:
            self.rb_split.set_label(f"{sp_p} ({sp_n}: {info['split_reason']})")
        self.split_box.set_sensitive(False); self._upd_disk_ui(); self._switch_page("disk_opts")

    def _upd_disk_ui(self):
        tot, used = max(1.0, self.disk_info.get("total_gb", 100.0)), self.disk_info.get("used_gb", 0.0)
        L = {
            "ru": ("Недостаточно места на диске (нужно от 12 ГБ).", "Занято", "Свободно", "Будет стёрто", "Существующие данные сохранятся, рекомендуем сделать бэкап.", "Внимание: все разделы и данные на выбранном диске будут удалены!"),
            "en": ("Not enough disk space (at least 12 GB required).", "Used", "Free", "Will be erased", "Existing files will remain intact, backup is recommended.", "Warning: all partitions and data on the selected disk will be erased!"),
            "de": ("Nicht genügend Speicherplatz (mindestens 12 GB erforderlich).", "Belegt", "Frei", "Wird gelöscht", "Vorhandene Daten bleiben erhalten, Backup wird empfohlen.", "Achtung: Alle Partitionen und Daten auf diesem Laufwerk werden gelöscht!")
        }[self.lang]
        if tot < self.min_disk_gb: self.lbl_space_ok.set_markup(f"<span foreground='#ff6961'>{L[0]}</span>")
        elif self.split_gb:
            rem = round(max(0.0, tot - used - self.split_gb), 1)
            self.lbl_legend.set_markup(f"<span foreground='#8c96a6'>●</span> {L[1]}: <b>{used} GB</b>   <span foreground='#a3ff12'>●</span> SPORE OS: <b>{self.split_gb} GB</b>   <span foreground='#4c566a'>●</span> {L[2]}: <b>{rem} GB</b>")
            self.lbl_space_ok.set_markup(f"<span foreground='#ffd166'>{L[4]}</span>")
        else:
            rem = round(max(0.0, tot - self.os_size_gb), 1)
            self.lbl_legend.set_markup(f"<span foreground='#8c96a6'>●</span> {L[3]}: <b>{used} GB</b>   <span foreground='#a3ff12'>●</span> SPORE OS: <b>~{self.os_size_gb} GB</b>   <span foreground='#4c566a'>●</span> {L[2]}: <b>{rem} GB</b>")
            self.lbl_space_ok.set_markup(f"<span foreground='#ff6961'>{L[5]}</span>")

    def _on_dmode_changed(self, *_):
        sp = self.rb_split.get_active(); self.split_box.set_sensitive(sp)
        self.split_gb = int(self.scale_split.get_value()) if sp else None
        if sp: self._on_split_slider()
        self._upd_disk_ui(); self.bar_da.queue_draw()

    def _on_split_slider(self, *_):
        v = int(self.scale_split.get_value())
        if self.rb_split.get_active(): self.split_gb = v
        tot = max(1.0, self.disk_info.get("total_gb", 100.0))
        self.lbl_split_val.set_text({"ru": f"Под SPORE OS: {v} ГБ  •  Останется: {round(tot - v, 1)} ГБ", "en": f"For SPORE OS: {v} GB  •  Remaining: {round(tot - v, 1)} GB", "de": f"Für SPORE OS: {v} GB  •  Verbleibend: {round(tot - v, 1)} GB"}[self.lang])
        self._upd_disk_ui(); self.bar_da.queue_draw()

    def _draw_disk_bar(self, w, cr):
        a = w.get_allocation(); W, H, r = a.width, a.height, 7
        cr.new_sub_path(); cr.arc(W-r, r, r, -1.5708, 0); cr.arc(W-r, H-r, r, 0, 1.5708); cr.arc(r, H-r, r, 1.5708, 3.1416); cr.arc(r, r, r, 3.1416, 4.7124); cr.close_path(); cr.clip()
        cr.set_source_rgb(0.14, 0.16, 0.20); cr.rectangle(0, 0, W, H); cr.fill()
        tot, used = max(1.0, getattr(self, "disk_info", {}).get("total_gb", 100.0)), getattr(self, "disk_info", {}).get("used_gb", 0.0)
        if self.split_gb:
            wu, ws = W * min(0.85, used / tot), W * max(0.05, self.split_gb / tot)
            if wu > 1: cr.set_source_rgb(0.45, 0.50, 0.58); cr.rectangle(0, 0, wu, H); cr.fill()
            cr.set_source_rgb(0.64, 1.0, 0.07); cr.rectangle(wu, 0, ws, H); cr.fill()
        else:
            ws = W * max(0.06, min(0.95, self.os_size_gb / tot))
            cr.set_source_rgb(0.64, 1.0, 0.07); cr.rectangle(0, 0, ws, H); cr.fill()
        cr.reset_clip(); cr.new_sub_path(); cr.arc(W-r, r, r, -1.5708, 0); cr.arc(W-r, H-r, r, 0, 1.5708); cr.arc(r, H-r, r, 1.5708, 3.1416); cr.arc(r, r, r, 3.1416, 4.7124); cr.close_path()
        cr.set_source_rgba(1, 1, 1, 0.14); cr.set_line_width(1.2); cr.stroke(); return False

    def _toggle_ava_overlay(self, force_close=False):
        if getattr(self, "_ava_timer", None):
            GLib.source_remove(self._ava_timer)
            self._ava_timer = None

        if force_close or self.ava_open:
            self.ava_open = False
            self.bb3.show()
            self.bi.set_label(self.t("inst"))
            ctx = self.bi.get_style_context(); ctx.remove_class("btn-mac"); ctx.add_class("btn-lime")
            self._validate_profile()
            def fade_out():
                op = self.ava_overlay_box.get_opacity() - 0.22
                if op > 0.0:
                    self.ava_overlay_box.set_opacity(op); return True
                self.ava_overlay_box.set_opacity(0.0); self.ava_overlay_box.hide()
                self._ava_timer = None; return False
            self._ava_timer = GLib.timeout_add(16, fade_out)
            return

        self.ava_open = True
        for c in self.ava_grid.get_children():
            self.ava_grid.remove(c)
        ordered = ([self.sel_avatar] if self.sel_avatar else []) + [ap for ap in self.all_avatars if ap != self.sel_avatar]
        for ap in ordered:
            btn = Gtk.Button(); btn.get_style_context().add_class("ava-item")
            btn.set_image(make_round_avatar_da(ap, size=74, ring=(ap == self.sel_avatar)))
            def on_sel(_, path=ap):
                self.sel_avatar = path; self.ava_da.queue_draw(); self._toggle_ava_overlay(force_close=True)
            btn.connect("clicked", on_sel); self.ava_grid.add(btn)

        self.ava_overlay_box.set_opacity(0.0)
        self.ava_overlay_box.set_no_show_all(False)
        self.ava_overlay_box.show_all()
        self.bb3.hide()
        self.bi.set_label("Отмена" if self.lang == "ru" else ("Abbrechen" if self.lang == "de" else "Cancel"))
        ctx = self.bi.get_style_context(); ctx.remove_class("btn-lime"); ctx.add_class("btn-mac")
        self.bi.set_sensitive(True)
        def fade_in():
            op = self.ava_overlay_box.get_opacity() + 0.22
            if op < 1.0:
                self.ava_overlay_box.set_opacity(op); return True
            self.ava_overlay_box.set_opacity(1.0); self._ava_timer = None; return False
        self._ava_timer = GLib.timeout_add(16, fade_in)

    def _on_prof_right_btn(self, *_):
        if self.ava_open:
            self._toggle_ava_overlay(force_close=True)
        else:
            self._start_install()

    def _validate_profile(self, *_):
        if getattr(self, "ava_open", False):
            self.bi.set_sensitive(True); return
        u, p = self.e_user.get_text().strip(), self.e_pass.get_text()
        valid_u = bool(re.match(r"^[a-z_][a-z0-9_-]{0,30}$", u))
        msgs = {
            "ru": ("Введите логин (строчные латинские буквы) и пароль", "Логин должен начинаться с латинской буквы (a-z, 0-9, _)",
                   "Придумайте пароль для учётной записи", "✓ Учётная запись готова к созданию"),
            "en": ("Enter lowercase username and password", "Username must start with a lowercase letter (a-z, 0-9, _)",
                   "Create a password for your account", "✓ Account is ready to be created"),
            "de": ("Benutzernamen (Kleinbuchstaben) und Passwort eingeben", "Benutzername muss mit Kleinbuchstaben beginnen (a-z, 0-9, _)",
                   "Passwort für das Benutzerkonto festlegen", "✓ Benutzerkonto ist bereit")
        }[self.lang]
        if not u:
            self.lbl_prof_err.set_markup(f"<span foreground='#8c96a6' size='small'>{msgs[0]}</span>"); self.bi.set_sensitive(False)
        elif not valid_u:
            self.lbl_prof_err.set_markup(f"<span foreground='#ff6961' size='small'>{msgs[1]}</span>"); self.bi.set_sensitive(False)
        elif len(p) < 1:
            self.lbl_prof_err.set_markup(f"<span foreground='#8c96a6' size='small'>{msgs[2]}</span>"); self.bi.set_sensitive(False)
        else:
            self.lbl_prof_err.set_markup(f"<span foreground='#a3ff12' size='small'>{msgs[3]}</span>"); self.bi.set_sensitive(True)

    def _start_install(self, *_):
        u, p = self.e_user.get_text().strip().lower(), self.e_pass.get_text()
        if not u or not p or not self.sel_disk: return
        host = self.e_host.get_text().strip() or "spore-pc"
        os_lang = getattr(self, "target_os_lang", self.lang)
        kbd2 = self.cb_kbd2.get_active_id() or "us"
        lays = os_lang if (kbd2 == "none" or kbd2 == os_lang) else f"{os_lang},{kbd2}"
        tz = self.cb_tz.get_active_id() or "Europe/Moscow"
        self.pending_cfg = {"disk": self.sel_disk, "username": u, "password": p, "hostname": host, "lang": os_lang, "xkb_layouts": lays, "tz": tz, "autologin": True, "split_gb": self.split_gb, "avatar_path": self.sel_avatar}
        C = {
            "ru": ("Система", "Накопитель", "Пользователь", "Графика и вход", "Автодрайверы GPU + Spore Lock", f"Разделение диска (+{self.split_gb} ГБ)", "Полная очистка (GPT + EFI/BIOS)", "Будет создан новый раздел под SPORE OS. Рекомендуем сохранить важные файлы.", f"<b>Внимание:</b> все разделы и данные на диске <b>{self.sel_disk}</b> будут удалены!"),
            "en": ("System", "Drive", "User", "Graphics &amp; Login", "Auto GPU Drivers + Spore Lock", f"Split disk (+{self.split_gb} GB)", "Full erase (GPT + EFI/BIOS)", "A new partition will be created for SPORE OS. Backup is recommended.", f"<b>Warning:</b> all partitions and data on <b>{self.sel_disk}</b> will be erased!"),
            "de": ("System", "Laufwerk", "Benutzer", "Grafik &amp; Anmeldung", "Auto-GPU-Treiber + Spore Lock", f"Festplatte teilen (+{self.split_gb} GB)", "Vollständig löschen (GPT + EFI/BIOS)", "Eine neue Partition für SPORE OS wird erstellt. Ein Backup wird empfohlen.", f"<b>Achtung:</b> Alle Partitionen und Daten auf <b>{self.sel_disk}</b> werden gelöscht!")
        }[self.lang]
        mode_txt = C[5] if self.split_gb else C[6]
        lang_label = {"ru": "Русский (RU)", "en": "English (EN)", "de": "Deutsch (DE)"}.get(os_lang, os_lang.upper())
        self.lbl_conf_summary.set_markup(f"<b>{C[0]}:</b>  SPORE OS 0.0.3 «Lichen» ({lang_label} • {lays.upper()})\n<b>{C[1]}:</b>  {self.sel_disk} — {mode_txt}\n<b>{C[2]}:</b>  {u}@{host}  ({tz})\n<b>{C[3]}:</b>  {C[4]}")
        for ch in self.warn_icon_holder.get_children(): self.warn_icon_holder.remove(ch)
        wctx = self.warn_card.get_style_context(); wctx.remove_class("warn-box-red"); wctx.remove_class("warn-box-amber")
        if self.split_gb:
            wctx.add_class("warn-box-amber"); self.warn_icon_holder.pack_start(_svg_img("warn-amber.svg", 26), False, False, 0); self.lbl_conf_warn.set_markup(f"<span foreground='#ffd166'>{C[7]}</span>")
        else:
            wctx.add_class("warn-box-red"); self.warn_icon_holder.pack_start(_svg_img("warn-red.svg", 26), False, False, 0); self.lbl_conf_warn.set_markup(f"<span foreground='#ff6961'>{C[8]}</span>")
        self.warn_icon_holder.show_all(); self._switch_page("confirm")

    def _append_log(self, line):
        end_it = self.log_buf.get_end_iter()
        self.log_buf.insert(end_it, line + "\n")
        adj = self.log_scroll.get_vadjustment()
        adj.set_value(adj.get_upper() - adj.get_page_size())

    def _execute_install(self, *_):
        self.log_buf.set_text("")
        self.pbar.set_fraction(0.0)
        self._switch_page("install")
        def cb(pct, msg):
            GLib.idle_add(self.pbar.set_fraction, pct / 100.0)
            GLib.idle_add(self.lbl_step.set_text, msg)
            GLib.idle_add(self.lbl_pct.set_text, {"ru": f"{pct}% выполнено", "en": f"{pct}% completed", "de": f"{pct}% abgeschlossen"}[self.lang])
        def log_cb(line):
            GLib.idle_add(self._append_log, line)
        def work():
            try:
                rback.run_install(self.pending_cfg, cb, log_cb=log_cb, dry_run=DRY_RUN)
                GLib.idle_add(self._switch_page, "done")
            except Exception as e:
                GLib.idle_add(self.lbl_step.set_text, "Ошибка установки")
                GLib.idle_add(self._append_log, f"[ERROR] {e}")
        threading.Thread(target=work, daemon=True).start()

if __name__ == "__main__":
    subprocess.run(["xsetroot", "-cursor_name", "left_ptr"], stderr=subprocess.DEVNULL)
    SporeRecoveryApp()
    Gtk.main()
