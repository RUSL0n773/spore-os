#!/usr/bin/env python3
"""SPORE OS: первый вход в сессию.
Запускается из ~/.xprofile в фоне. Ждёт, пока поднимутся xfconf/xfwm4/xfdesktop, и один раз:
  1) ставит обои на все мониторы (xfconf-свойства для текущих выходов);
  2) генерирует и применяет тему (spore-a для GTK3, spore-wm для xfwm4, иконки, курсор);
  3) перезапускает picom с конфигом (spore-picom) - убирает чёрный квадрат у виджетов.
Повторный запуск ничего не делает, пока есть ~/.config/spore/.first-run-done
(удалите файл или запустите с --force, чтобы применить заново)."""
import fcntl, os, subprocess, sys, time, traceback

ROOT = os.path.dirname(os.path.abspath(__file__))
for sub in ("", "settings", "viget"):
    sys.path.insert(0, os.path.join(ROOT, sub) if sub else ROOT)
os.environ["PYTHONPATH"] = ROOT + ":" + os.environ.get("PYTHONPATH", "")

CFG = os.path.expanduser("~/.config/spore")
CACHE = os.path.expanduser("~/.cache/spore")
STAMP = os.path.join(CFG, ".first-run-done")
LOG = os.path.join(CACHE, "first-run.log")
os.makedirs(CFG, exist_ok=True); os.makedirs(CACHE, exist_ok=True)


def log(msg):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")


def sh(cmd):
    return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def wait_session(timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        if sh(["xfconf-query", "-c", "xfwm4", "-l"]) and sh(["pgrep", "-x", "xfwm4"]) and sh(["pgrep", "-x", "xfdesktop"]):
            time.sleep(1.0)
            return True
        time.sleep(0.5)
    return False


def main():
    lock = open("/tmp/spore-first-run.%d.lock" % os.getuid(), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return
    force = "--force" in sys.argv
    if os.path.exists(STAMP) and not force:
        return
    log("start")
    if not wait_session():
        log("session not ready (xfwm4/xfdesktop) - abort, will retry next login")
        return

    try:
        from spore_wall import current_wallpaper, set_wallpaper_all
        w = current_wallpaper()
        log(f"wallpaper={w!r} ok={set_wallpaper_all(w)}")
        subprocess.run(["xfdesktop", "--reload"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
    except Exception:
        log("wallpaper: " + traceback.format_exc())

    try:
        time.sleep(0.5)  # дать bar/xfdesktop увидеть обои
        from settings_core import apply_profile, get_app_cfg
        cfg = get_app_cfg()
        cfg["_no_desktop_restart"] = False
        apply_profile(cfg, notify_bar=True)
        log("apply_profile done")
    except Exception:
        log("apply_profile: " + traceback.format_exc())

    try:
        import wm_theme_engine as wme
        if not os.path.exists(os.path.join(wme.THEME_DIR, "themerc")):
            log("WARNING: spore-wm/themerc missing - base xfwm4 theme not found (see wm_theme_engine.BASE_SRC)")
        sh(["xfconf-query", "-c", "xfwm4", "-p", "/general/theme", "-s", "Default"])
        time.sleep(0.2)
        sh(["xfconf-query", "-c", "xfwm4", "-p", "/general/theme", "-s", "spore-wm"])
        sh(["xfconf-query", "-c", "xsettings", "-p", "/Net/IconThemeName", "-s", "spore"])
        sh(["xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName", "-s", "spore-a"])
    except Exception:
        log("xfwm4: " + traceback.format_exc())

    sh(["spore-picom", "restart"])
    open(STAMP, "w").write(time.strftime("%Y-%m-%d %H:%M:%S\n"))
    log("done")


if __name__ == "__main__":
    main()
