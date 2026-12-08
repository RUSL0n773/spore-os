#!/usr/bin/env python3
import os, platform, getpass, subprocess, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib
from page_bar import make_row, make_group
import sys as _sys; _sys.path.insert(0, "/opt/spore") if "/opt/spore" not in _sys.path else None; from spore_i18n import tr, apply_system_locale; apply_system_locale()

def _sh(cmd):
    try: return subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL).decode().strip()
    except Exception: return ""

def build_net_page():
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    box.set_margin_top(24); box.set_margin_bottom(28); box.set_margin_start(32); box.set_margin_end(32)
    hdr = Gtk.Label(label="Звук и сеть"); hdr.set_xalign(0.0); hdr.get_style_context().add_class("page-title")
    box.pack_start(hdr, False, False, 0)

    vol_sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 2)
    vol_sc.set_size_request(180, -1); vol_sc.set_draw_value(True); vol_sc.set_value_pos(Gtk.PositionType.RIGHT)
    cur_v = _sh("/opt/spore/viget/scripts/sysinfo.sh vol").replace("%", "")
    vol_sc.set_value(float(cur_v) if cur_v.isdigit() else 50.0)
    vol_sc.connect("value-changed", lambda s: subprocess.Popen(f"wpctl set-volume @DEFAULT_AUDIO_SINK@ {int(s.get_value())}%", shell=True))

    pavu_b = Gtk.Button(label="Открыть микшер  ↗"); pavu_b.get_style_context().add_class("seg-btn")
    pavu_b.connect("clicked", lambda *a: subprocess.Popen("pavucontrol &", shell=True))

    wifi_sw = Gtk.Switch()
    wifi_sw.set_active(_sh("/opt/spore/viget/scripts/sysinfo.sh wifi_enabled") == "true")
    wifi_sw.connect("state-set", lambda s, st: (subprocess.Popen("/opt/spore/viget/scripts/wifi-menu.py toggle", shell=True), False)[1])

    nm_b = Gtk.Button(label="Сетевые соединения  ↗"); nm_b.get_style_context().add_class("seg-btn")
    nm_b.connect("clicked", lambda *a: subprocess.Popen("nm-connection-editor &", shell=True))

    box.pack_start(make_group([
        make_row("Громкость звука", "Общий уровень выходного сигнала", vol_sc),
        make_row("Устройства вывода и ввода", "Выбор карты, профилей и уровней приложений", pavu_b),
    ]), False, False, 0)
    box.pack_start(make_group([
        make_row("Беспроводная сеть (Wi-Fi)", "Включение и отключение модуля Wi-Fi", wifi_sw),
        make_row("Расширенные настройки сети", "VPN, статический IP и сохранённые профили", nm_b),
    ]), False, False, 0)
    return box

def build_pwr_page():
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    box.set_margin_top(24); box.set_margin_bottom(28); box.set_margin_start(32); box.set_margin_end(32)
    hdr = Gtk.Label(label="Питание"); hdr.set_xalign(0.0); hdr.get_style_context().add_class("page-title")
    box.pack_start(hdr, False, False, 0)

    ext_b = Gtk.Button(label="Открыть отдельным окном  ↗"); ext_b.get_style_context().add_class("seg-btn")
    ext_b.connect("clicked", lambda *a: subprocess.Popen("xfce4-power-manager-settings &", shell=True))
    box.pack_start(make_group([make_row("Управление питанием XFCE", "Настройка отключения экрана, сна и кнопок", ext_b)]), False, False, 0)

    sock_wrap = Gtk.Box(); sock_wrap.set_size_request(-1, 380)
    sock = Gtk.Socket()
    sock_wrap.pack_start(sock, True, True, 0)
    def embed_xfce():
        xid = sock.get_id()
        if xid: subprocess.Popen(["xfce4-power-manager-settings", f"--socket-id={xid}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return False
    sock.connect("realize", lambda *a: GLib.idle_add(embed_xfce))
    box.pack_start(sock_wrap, True, True, 0)
    return box

def build_sys_page():
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    box.set_margin_top(24); box.set_margin_bottom(28); box.set_margin_start(32); box.set_margin_end(32)
    hdr = Gtk.Label(label=tr("Система")); hdr.set_xalign(0.0); hdr.get_style_context().add_class("page-title")
    box.pack_start(hdr, False, False, 0)

    cpu = _sh("awk -F: '/model name/{print $2; exit}' /proc/cpuinfo").strip() or platform.processor()
    ram = _sh("free -h | awk '/Mem:/{print $2}'") or "—"
    os_name = _sh("awk -F= '/PRETTY_NAME/{gsub(/\"/,\"\",$2); print $2}' /etc/os-release") or "Void Linux (SPORE OS)"

    from spore_i18n import get_lang, set_lang
    lang_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    b_ru = Gtk.Button(label="Русский"); b_en = Gtk.Button(label="English")
    for code, btn in (("ru", b_ru), ("en", b_en)):
        btn.get_style_context().add_class("seg-btn")
        if get_lang() == code:
            btn.get_style_context().add_class("seg-active")
        def _sw(_, c=code):
            set_lang(c)
            # sh -c 'kill $(pgrep -f ...)' убивал сам себя (его cmdline содержит путь spore-bar.py),
            # поэтому панель не поднималась. Отдельный Python-хелпер ищет процессы по /proc и ждёт flock.
            subprocess.Popen([_sys.executable, "/opt/spore/restart_ui.py", "--settings"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True, close_fds=True)
        btn.connect("clicked", _sw)
        lang_box.pack_start(btn, False, False, 0)

    disp_b = Gtk.Button(label=tr("Открыть  ↗")); disp_b.get_style_context().add_class("seg-btn")
    disp_b.connect("clicked", lambda *_: subprocess.Popen("python3 /opt/spore/settings/spore-display.py &", shell=True))

    box.pack_start(make_group([
        make_row(tr("Язык системы"), tr("Переключает язык панели, настроек и экрана блокировки"), lang_box),
        make_row(tr("Дисплей и разрешение"), tr("Настройка разрешения экрана с таймером отката"), disp_b),
    ]), False, False, 0)

    box.pack_start(make_group([
        make_row(tr("Операционная система"), None, Gtk.Label(label=os_name)),
        make_row(tr("Ядро Linux"), None, Gtk.Label(label=platform.release())),
        make_row(tr("Процессор"), None, Gtk.Label(label=cpu[:42])),
        make_row(tr("Оперативная память"), None, Gtk.Label(label=ram)),
        make_row(tr("Пользователь и хост"), None, Gtk.Label(label=f"{getpass.getuser()}@{platform.node()}")),
    ]), False, False, 0)

    util_rows = []
    for t, d, cmd in [
                      (tr("Мышь и тачпад"), tr("Скорость указателя и прокрутка"), "xfce4-mouse-settings &"),
                      (tr("Сеансы и запуск"), tr("Автозапуск программ при входе в систему"), "xfce4-session-settings &")]:
        b = Gtk.Button(label=tr("Открыть  ↗")); b.get_style_context().add_class("seg-btn")
        b.connect("clicked", lambda w, c=cmd: subprocess.Popen(c, shell=True))
        util_rows.append(make_row(t, d, b))
    box.pack_start(make_group(util_rows), False, False, 0)
    return box
