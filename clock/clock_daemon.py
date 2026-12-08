#!/usr/bin/env python3
import os
import sys
import time
import json
import fcntl
import signal
import shutil
import datetime
import subprocess

sys.path.insert(0, "/opt/spore/clock")
from clock_backend import load_cfg, save_cfg, timer_remaining, export_runtime_state, update_live_clock_icon
from sound_gen import ensure_default_sounds, SOUNDS_DIR

LOCK_FILE = "/tmp/spore-clock-daemon.lock"
_AUDIO_PROC = None
_LAST_ALARM_MIN = ""


def stop_sound():
    global _AUDIO_PROC
    if _AUDIO_PROC is not None:
        try:
            _AUDIO_PROC.terminate()
            _AUDIO_PROC.wait(timeout=0.5)
        except Exception:
            try:
                _AUDIO_PROC.kill()
            except Exception:
                pass
        _AUDIO_PROC = None


def play_sound(sound_name="Radar"):
    global _AUDIO_PROC
    stop_sound()
    ensure_default_sounds()
    path = os.path.join(SOUNDS_DIR, f"{sound_name}.wav")
    if not os.path.exists(path):
        for ext in (".ogg", ".mp3", ".flac", ".wav"):
            cand = os.path.join(SOUNDS_DIR, sound_name + ext)
            if os.path.exists(cand):
                path = cand
                break
    if not os.path.exists(path):
        path = os.path.join(SOUNDS_DIR, "Radar.wav")

    player = None
    for cmd in ("pw-play", "paplay", "aplay"):
        if shutil.which(cmd):
            player = [cmd, path]
            break
    if not player:
        return

    try:
        _AUDIO_PROC = subprocess.Popen(
            player,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
    except Exception:
        _AUDIO_PROC = None


def send_notification(title, body):
    if shutil.which("notify-send"):
        try:
            subprocess.Popen(
                [
                    "notify-send",
                    "-a", "Часы SPORE",
                    "-i", "alarm-symbolic",
                    "-u", "critical",
                    title,
                    body,
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                close_fds=True,
            )
        except Exception:
            pass


def dismiss_ringing():
    stop_sound()
    cfg = load_cfg()
    if cfg.get("active_ringing") is not None:
        cfg["active_ringing"] = None
        save_cfg(cfg)


def snooze_ringing(minutes=5):
    stop_sound()
    cfg = load_cfg()
    ring = cfg.get("active_ringing")
    if not ring:
        return
    now = time.time()
    if ring.get("kind") == "alarm":
        aid = ring.get("id")
        for a in cfg.get("alarms", []):
            if a["id"] == aid:
                a["snooze_until"] = now + minutes * 60
                break
    elif ring.get("kind") == "timer":
        tid = ring.get("id")
        for t in cfg.get("timers", []):
            if t["id"] == tid:
                t["remaining"] = float(minutes * 60)
                t["end_ts"] = now + float(minutes * 60)
                t["running"] = True
                break
    cfg["active_ringing"] = None
    save_cfg(cfg)


def check_tick():
    global _LAST_ALARM_MIN
    cfg = load_cfg()
    now = time.time()
    dt = datetime.datetime.now()
    changed = False

    # 1. Проверка активных таймеров
    for t in cfg.get("timers", []):
        if t.get("running"):
            rem = timer_remaining(t, now)
            if rem <= 0.05:
                t["running"] = False
                t["end_ts"] = 0.0
                t["remaining"] = float(t["total"])
                cfg["active_ringing"] = {
                    "kind": "timer",
                    "id": t["id"],
                    "title": t.get("label") or "Таймер",
                    "started": now,
                }
                changed = True
                play_sound(t.get("sound", "Chime"))
                send_notification("Таймер завершён", t.get("label") or "Время вышло")

    # 2. Проверка будильников и отложенных (snooze)
    min_key = dt.strftime("%Y-%m-%d %H:%M")
    wday = dt.weekday()  # 0=Пн .. 6=Вс
    for a in cfg.get("alarms", []):
        if not a.get("enabled"):
            continue
        snooze_ts = float(a.get("snooze_until", 0))
        if snooze_ts > 0 and now >= snooze_ts:
            a["snooze_until"] = 0
            cfg["active_ringing"] = {
                "kind": "alarm",
                "id": a["id"],
                "title": a.get("label") or "Будильник",
                "started": now,
            }
            changed = True
            play_sound(a.get("sound", "Radar"))
            send_notification("Будильник (повтор)", a.get("label") or f"{a['hour']:02d}:{a['minute']:02d}")
            continue

        if dt.second < 2 and _LAST_ALARM_MIN != min_key:
            if dt.hour == int(a["hour"]) and dt.minute == int(a["minute"]):
                days = a.get("days", [])
                if not days or wday in days:
                    if not days:
                        a["enabled"] = False
                    cfg["active_ringing"] = {
                        "kind": "alarm",
                        "id": a["id"],
                        "title": a.get("label") or "Будильник",
                        "started": now,
                    }
                    changed = True
                    play_sound(a.get("sound", "Radar"))
                    send_notification("Будильник", a.get("label") or f"{a['hour']:02d}:{a['minute']:02d}")

    if dt.second < 2:
        _LAST_ALARM_MIN = min_key

    # 3. Автосброс звонка через 45 секунд
    ring = cfg.get("active_ringing")
    if ring and (now - float(ring.get("started", now))) > 45.0:
        stop_sound()
        cfg["active_ringing"] = None
        changed = True

    if changed:
        save_cfg(cfg)
    else:
        export_runtime_state(cfg)

    has_running = any(t.get("running") for t in cfg.get("timers", []))
    return 0.5 if has_running else 2.0


def main():
    ensure_default_sounds()
    fd = open(LOCK_FILE, "w")
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit(0)

    signal.signal(signal.SIGTERM, lambda *_: (stop_sound(), sys.exit(0)))
    signal.signal(signal.SIGINT, lambda *_: (stop_sound(), sys.exit(0)))
    signal.signal(signal.SIGUSR1, lambda *_: dismiss_ringing())
    signal.signal(signal.SIGUSR2, lambda *_: snooze_ringing(5))

    _last_ic_min = ""
    while True:
        sleep_sec = check_tick()
        cur_m = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        if cur_m != _last_ic_min:
            _last_ic_min = cur_m
            update_live_clock_icon(touch_desktop=True)
        time.sleep(sleep_sec)


if __name__ == "__main__":
    main()
