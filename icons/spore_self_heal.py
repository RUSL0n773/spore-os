#!/usr/bin/env python3
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()

def heal_notifyd():
    dbus_srv = HOME / ".local/share/dbus-1/services/org.freedesktop.Notifications.service"
    dbus_txt = "[D-BUS Service]\nName=org.freedesktop.Notifications\nExec=/usr/bin/python3 /opt/spore/viget/spore-notifyd.py\n"
    dbus_srv.parent.mkdir(parents=True, exist_ok=True)
    if not dbus_srv.exists() or dbus_srv.read_text(encoding="utf-8", errors="ignore") != dbus_txt:
        dbus_srv.write_text(dbus_txt, encoding="utf-8")

    auto_dir = HOME / ".config/autostart"
    auto_dir.mkdir(parents=True, exist_ok=True)

    xfce_hide = auto_dir / "xfce4-notifyd.desktop"
    if not xfce_hide.exists() or "Hidden=true" not in xfce_hide.read_text(encoding="utf-8", errors="ignore"):
        xfce_hide.write_text("[Desktop Entry]\nHidden=true\n", encoding="utf-8")

    spore_auto = auto_dir / "spore-notifyd.desktop"
    auto_txt = (
        "[Desktop Entry]\nType=Application\nName=SPORE Notification Daemon\n"
        'Exec=sh -c "sleep 1 && pkill -9 -x xfce4-notifyd 2>/dev/null; exec python3 /opt/spore/viget/spore-notifyd.py"\n'
        "OnlyShowIn=XFCE;\n"
    )
    if not spore_auto.exists() or spore_auto.read_text(encoding="utf-8", errors="ignore") != auto_txt:
        spore_auto.write_text(auto_txt, encoding="utf-8")

    subprocess.run(["pkill", "-9", "-x", "xfce4-notifyd"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if subprocess.run(["pgrep", "-f", "[s]pore-notifyd.py"], stdout=subprocess.DEVNULL).returncode != 0:
        subprocess.Popen(
            ["python3", "/opt/spore/viget/spore-notifyd.py"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, close_fds=True
        )

def heal_cursor_env():
    xprof = HOME / ".xprofile"
    if xprof.exists():
        lines = xprof.read_text(encoding="utf-8", errors="ignore").splitlines()
        cleaned = [l for l in lines if "XCURSOR_THEME=" not in l]
        if len(cleaned) != len(lines):
            xprof.write_text("\n".join(cleaned) + "\n", encoding="utf-8")

    unset_desk = HOME / ".config/autostart/spore-unset-cursor.desktop"
    unset_txt = (
        "[Desktop Entry]\nType=Application\nName=Spore Unset XCursor Env\n"
        'Exec=sh -c "dbus-update-activation-environment --systemd XCURSOR_THEME= 2>/dev/null || true"\n'
        "OnlyShowIn=XFCE;\n"
    )
    unset_desk.parent.mkdir(parents=True, exist_ok=True)
    if not unset_desk.exists():
        unset_desk.write_text(unset_txt, encoding="utf-8")

def heal_desktop_layout(save_mode=False):
    yaml_p = HOME / ".config/xfce4/desktop/icons.screen0.yaml"
    bak_p = HOME / ".cache/spore/icons.screen0.yaml.pinned"
    bak_p.parent.mkdir(parents=True, exist_ok=True)
    if save_mode:
        if yaml_p.exists():
            shutil.copy2(yaml_p, bak_p)
            print("SAVED DESKTOP LAYOUT OK")
        return
    if bak_p.exists():
        # Ждём, пока верхняя панель выставит отступ экрана, затем возвращаем раскладку
        time.sleep(1.8)
        subprocess.run(["xfdesktop", "--quit"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(30):
            if subprocess.run(["pgrep", "-x", "xfdesktop"], stdout=subprocess.DEVNULL).returncode != 0:
                break
            time.sleep(0.03)
        shutil.copy2(bak_p, yaml_p)
        subprocess.Popen(
            ["xfdesktop"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, close_fds=True
        )

def run_all():
    try:
        from ensure_icons import fix_icons
        fix_icons(force=False)
    except Exception:
        pass
    heal_cursor_env()
    heal_desktop_layout(save_mode=False)
    heal_notifyd()

if __name__ == "__main__":
    if "--save-layout" in sys.argv:
        heal_desktop_layout(save_mode=True)
    else:
        run_all()
