#!/usr/bin/env python3
import os, sys, time, subprocess

sys.path.insert(0, "/opt/spore")
sys.path.insert(0, "/opt/spore/calendar")
from calendar_backend import CalendarStore
try:
    from spore_i18n import get_lang
except Exception:
    def get_lang(): return "ru"

def ensure_api():
    res = subprocess.run(["pgrep", "-f", "[c]alendar_api.py"], stdout=subprocess.DEVNULL)
    if res.returncode != 0:
        subprocess.Popen([sys.executable, "/opt/spore/calendar/calendar_api.py"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True, close_fds=True)

def main():
    ensure_api()
    while True:
        try:
            store = CalendarStore()
            due = store.pop_due_reminders()
            for ev in due:
                tm = ("Весь день" if get_lang() == "ru" else "All day") if ev.get("all_day") else ev.get("start_time", "")
                title = f"Календарь · {tm}" if get_lang() == "ru" else f"Calendar · {tm}"
                body = ev.get("title", "")
                if ev.get("notes"):
                    body += f"\n{ev['notes']}"
                subprocess.run(["notify-send", "-a", "SPORE Calendar", "-i", "office-calendar", title, body], check=False)
        except Exception:
            pass
        time.sleep(20)

if __name__ == "__main__":
    main()
