#!/usr/bin/env python3
"""Горячий перезапуск панели (и Настроек) после смены языка.
Запускается отдельным процессом (setsid), поэтому переживает закрытие окна Настроек.
Почему не sh -c 'kill $(pgrep -f ...)': pgrep -f находил сам sh (его командная
строка содержит путь spore-bar.py) -> оболочка убивала себя, и панель не запускалась."""
import errno, fcntl, os, signal, subprocess, sys, time

ROOT = os.path.dirname(os.path.abspath(__file__))   # restart_ui.py лежит в корне /opt/spore
BAR = os.path.join(ROOT, "viget", "spore-bar.py")
SETTINGS = os.path.join(ROOT, "settings", "spore-settings.py")


def pids_of(script):
    me, res = os.getpid(), []
    for d in os.listdir("/proc"):
        if not d.isdigit() or int(d) == me:
            continue
        try:
            argv = open(f"/proc/{d}/cmdline", "rb").read().split(b"\0")
            if any(a.decode("utf-8", "ignore").endswith("/" + os.path.basename(script)) for a in argv[1:3]):
                res.append(int(d))
        except OSError:
            pass
    return res


def stop(script, lock=None):
    pids = pids_of(script)
    for p in pids:
        try: os.kill(p, signal.SIGTERM)
        except OSError: pass
    end = time.time() + 3
    while time.time() < end and any(os.path.exists(f"/proc/{p}") for p in pids):
        time.sleep(0.05)
    for p in pids:
        if os.path.exists(f"/proc/{p}"):
            try: os.kill(p, signal.SIGKILL)
            except OSError: pass
    if lock:  # панель держит flock в /tmp/spore-bar.lock - ждём, пока освободится
        end = time.time() + 3
        while time.time() < end:
            try:
                fd = open(lock, "w"); fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB); fcntl.flock(fd, fcntl.LOCK_UN); fd.close(); break
            except OSError as e:
                if e.errno not in (errno.EAGAIN, errno.EACCES): break
                time.sleep(0.05)


def start(script):
    env = dict(os.environ); env["PYTHONPATH"] = ROOT + ":" + env.get("PYTHONPATH", "")
    subprocess.Popen([sys.executable, script], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)


if __name__ == "__main__":
    time.sleep(0.2)
    want_settings = "--settings" in sys.argv
    stop(BAR, "/tmp/spore-bar.lock")
    if want_settings:
        stop(SETTINGS)
    start(BAR)
    if want_settings:
        start(SETTINGS)
