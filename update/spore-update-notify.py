#!/usr/bin/env python3
import os, sys, json, time, subprocess

OPT_DIR = "/opt/spore"
LANG_FILE = os.path.expanduser("~/.config/spore/lang.json")

def get_lang():
    try:
        return json.load(open(LANG_FILE, encoding="utf-8")).get("lang", "ru")
    except Exception:
        return "ru"

def check_and_notify():
    try:
        out = subprocess.check_output(["python3", f"{OPT_DIR}/update/spore-update.py", "--check"], text=True, timeout=15)
        data = json.loads(out)
        if not data.get("update_available"):
            return
        ver = data.get("remote", "")
        ru = (get_lang() == "ru")
        title = f"Доступно обновление SPORE OS v{ver}" if ru else f"SPORE OS v{ver} Update Available"
        body = "Нажмите, чтобы посмотреть список изменений и обновить систему." if ru else "Click to view release notes and update your system."
        act_lbl = "Открыть" if ru else "Open"
        res = subprocess.run(["notify-send", "-a", "SPORE Update", "-i", "system-software-update", f"--action=open={act_lbl}", title, body], text=True, capture_output=True)
        if "open" in res.stdout:
            subprocess.Popen(["python3", f"{OPT_DIR}/update/spore-update-gui.py"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)
    except Exception:
        pass

if __name__ == "__main__":
    if "--once" in sys.argv:
        check_and_notify(); sys.exit(0)
    time.sleep(25)
    while True:
        check_and_notify()
        time.sleep(3600)
