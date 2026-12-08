#!/usr/bin/env python3
import os, sys, json, uuid, tempfile
from datetime import datetime, date, timedelta

sys.path.insert(0, "/opt/spore")
try:
    from spore_i18n import get_lang
except Exception:
    def get_lang(): return "ru"

CFG_DIR = os.path.expanduser("~/.config/spore")
CAL_FILE = os.path.join(CFG_DIR, "calendar.json")
THEME_FILE = os.path.join(CFG_DIR, "theme.json")

MONTHS_RU = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
             "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
MONTHS_GEN_RU = ["января", "февраля", "марта", "апреля", "мая", "июня",
                 "июля", "августа", "сентября", "октября", "ноября", "декабря"]
MONTHS_EN = ["January", "February", "March", "April", "May", "June",
             "July", "August", "September", "October", "November", "December"]
WDAYS_SHORT_RU = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
WDAYS_SHORT_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
WDAYS_FULL_RU = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
WDAYS_FULL_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

def get_theme_tokens():
    try:
        with open(THEME_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except Exception:
        raw = {}
    try:
        with open(os.path.join(CFG_DIR, "appearance.json"), "r", encoding="utf-8") as f:
            app_cfg = json.load(f)
    except Exception:
        app_cfg = {}

    mode = app_cfg.get("ui_theme") or raw.get("mode", "dark")
    if mode == "auto":
        now_hm = datetime.now().strftime("%H:%M")
        d_t = app_cfg.get("ui_day_time", "08:00")
        n_t = app_cfg.get("ui_night_time", "20:00")
        mode = "light" if (d_t <= now_hm < n_t) else "dark"

    acc = None
    if app_cfg.get("ui_sync_wall", True):
        try:
            sys.path.insert(0, "/opt/spore/viget")
            from bar_core import get_accent
            hx, _ = get_accent()
            if hx and hx.startswith("#"):
                acc = hx
        except Exception:
            pass
    if not acc:
        acc = raw.get("accent") or "#9a7ecc"

    if mode == "light":
        colors = {
            "bg": "#f4f4f6",
            "surface": "#ffffff",
            "panel": "#eaeaee",
            "border": "#d5d5dc",
            "text": "#1b1b1f",
            "text_dim": "#6c6c75",
        }
    else:
        colors = {
            "bg": "#14161a",
            "surface": "#181b20",
            "panel": "#1e2228",
            "border": "#2b303a",
            "text": "#eef2f0",
            "text_dim": "#8e96a4",
        }
    ui_font = (raw.get("fonts") or {}).get("ui") or "IBM Plex Sans"
    return {"mode": mode, "accent": acc, "colors": colors, "font": ui_font}

def get_theme_accent():
    return get_theme_tokens()["accent"]

def default_categories():
    acc = get_theme_accent()
    return [
        {"id": "personal", "name_ru": "Личное", "name_en": "Personal", "color": "#30d158", "visible": True},
        {"id": "work", "name_ru": "Работа", "name_en": "Work", "color": "#38bdf8", "visible": True},
        {"id": "projects", "name_ru": "Проекты", "name_en": "Projects", "color": "#a855f7", "visible": True},
        {"id": "important", "name_ru": "Важное", "name_en": "Important", "color": "#f59e0b", "visible": True},
    ]

def cat_label(cat, lang=None):
    lang = lang or get_lang()
    return cat.get("name_ru" if lang == "ru" else "name_en", cat.get("id", ""))

def format_date_human(d, lang=None):
    lang = lang or get_lang()
    if isinstance(d, str):
        d = date.fromisoformat(d)
    if lang == "ru":
        return f"{WDAYS_FULL_RU[d.weekday()]}, {d.day} {MONTHS_GEN_RU[d.month - 1]}"
    return f"{WDAYS_FULL_EN[d.weekday()]}, {MONTHS_EN[d.month - 1]} {d.day}"

def update_dynamic_app_icon():
    try:
        tk = get_theme_tokens()
        acc = tk["accent"]
        is_lt = (tk["mode"] == "light")
        bg = "#ffffff" if is_lt else "#181a20"
        fg = "#16171b" if is_lt else "#f4f5f7"
        bd = "#d0d2da" if is_lt else "#2e323c"
        d = date.today()
        wd_ru = ["ПН", "ВТ", "СР", "ЧТ", "ПТ", "СБ", "ВС"]
        wd_en = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
        wd_txt = (wd_ru if get_lang() == "ru" else wd_en)[d.weekday()]
        day_txt = str(d.day)
        ns = "http://" + "www." + "w3.org/2000/svg"
        svg = f"""<svg xmlns="{ns}" width="48" height="48" viewBox="0 0 48 48" fill="none">
  <rect x="6" y="6" width="36" height="36" rx="2" fill="{bg}" stroke="{bd}" stroke-width="1.8"/>
  <rect x="6" y="6" width="36" height="12" rx="1.5" fill="{acc}"/>
  <text x="24" y="14.6" text-anchor="middle" fill="#ffffff" font-family="IBM Plex Sans, Inter, sans-serif" font-size="8.2" font-weight="800" letter-spacing="0.6">{wd_txt}</text>
  <text x="24" y="34.5" text-anchor="middle" fill="{fg}" font-family="IBM Plex Sans, Inter, sans-serif" font-size="18.5" font-weight="800">{day_txt}</text>
</svg>
"""
        os.makedirs("/opt/spore/calendar/icons", exist_ok=True)
        out_p = "/opt/spore/calendar/icons/spore-calendar.svg"
        open(out_p, "w", encoding="utf-8").write(svg)
        return out_p
    except Exception:
        return "/opt/spore/calendar/icons/spore-calendar.svg"

class CalendarStore:
    def __init__(self, path=CAL_FILE):
        self.path = path
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.data = self._load()

    def _load(self):
        if not os.path.exists(self.path):
            data = {"categories": default_categories(), "events": []}
            self._save_raw(data)
            return data
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if "categories" not in data:
                data["categories"] = default_categories()
            for c in data["categories"]:
                if c.get("id") == "personal" and not c.get("color"):
                    c["color"] = "#30d158"
            data.setdefault("events", [])
            return data
        except Exception:
            return {"categories": default_categories(), "events": []}

    def reload(self):
        self.data = self._load()
        return self.data

    def _save_raw(self, data):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.path), prefix=".cal_")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        except Exception:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise

    def save(self):
        self._save_raw(self.data)
        sync_dir = "/opt/spore/calendar/sync"
        try:
            os.makedirs(os.path.join(sync_dir, "inbox"), exist_ok=True)
            self._save_raw_to(os.path.join(sync_dir, "events.json"), {
                "updated_at": datetime.now().isoformat(),
                "categories": self.data["categories"],
                "events": self.data["events"]
            })
        except Exception:
            pass

    def _save_raw_to(self, target_path, payload):
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(target_path), prefix=".sync_")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            os.replace(tmp, target_path)
        except Exception:
            if os.path.exists(tmp): os.unlink(tmp)

    def get_categories(self):
        return self.data["categories"]

    def set_category_visible(self, cat_id, visible):
        for c in self.data["categories"]:
            if c["id"] == cat_id:
                c["visible"] = bool(visible)
        self.save()

    def add_category(self, name, color="#38bdf8"):
        cid = "cal_" + uuid.uuid4().hex[:6]
        cat = {
            "id": cid,
            "name_ru": name.strip(),
            "name_en": name.strip(),
            "color": color,
            "visible": True,
            "custom": True
        }
        self.data["categories"].append(cat)
        self.save()
        return cat

    def delete_category(self, cat_id):
        if len(self.data["categories"]) <= 1:
            return False
        before = len(self.data["categories"])
        self.data["categories"] = [c for c in self.data["categories"] if c["id"] != cat_id]
        if len(self.data["categories"]) != before:
            fallback_id = self.data["categories"][0]["id"]
            for ev in self.data["events"]:
                if ev.get("category") == cat_id:
                    ev["category"] = fallback_id
            self.save()
            return True
        return False

    def _matches_date(self, ev, target_d):
        start_d = date.fromisoformat(ev["date"])
        if target_d < start_d:
            return False
        rep = ev.get("repeat", "none")
        if rep == "none":
            return target_d == start_d
        if rep == "daily":
            return True
        if rep == "weekly":
            return target_d.weekday() == start_d.weekday()
        if rep == "monthly":
            return target_d.day == start_d.day
        if rep == "yearly":
            return target_d.month == start_d.month and target_d.day == start_d.day
        return False

    def events_for_date(self, d, respect_visibility=True):
        if isinstance(d, str):
            d = date.fromisoformat(d)
        vis = {c["id"] for c in self.data["categories"] if c.get("visible", True)}
        res = []
        for ev in self.data["events"]:
            if respect_visibility and ev.get("category", "personal") not in vis:
                continue
            if self._matches_date(ev, d):
                res.append(ev)
        res.sort(key=lambda e: (0 if e.get("all_day") else 1, e.get("start_time", "00:00")))
        return res

    def add_event(self, title, event_date, start_time="10:00", end_time="11:00",
                  all_day=False, category="personal", reminder_min=15, repeat="none", notes=""):
        if isinstance(event_date, date):
            event_date = event_date.isoformat()
        ev = {
            "id": uuid.uuid4().hex[:10],
            "title": title.strip(),
            "date": event_date,
            "start_time": start_time,
            "end_time": end_time,
            "all_day": bool(all_day),
            "category": category,
            "reminder_min": int(reminder_min),
            "repeat": repeat,
            "notes": notes.strip(),
            "notified_on": ""
        }
        self.data["events"].append(ev)
        self.save()
        return ev

    def update_event(self, ev_id, **fields):
        for ev in self.data["events"]:
            if ev["id"] == ev_id:
                ev.update(fields)
                self.save()
                return ev
        return None

    def delete_event(self, ev_id):
        before = len(self.data["events"])
        self.data["events"] = [e for e in self.data["events"] if e["id"] != ev_id]
        if len(self.data["events"]) != before:
            self.save()
            return True
        return False

    def upcoming_events(self, from_date=None, days=21):
        start = from_date or date.today()
        vis = {c["id"] for c in self.data["categories"] if c.get("visible", True)}
        out = []
        for offset in range(days):
            d = start + timedelta(days=offset)
            for ev in self.data["events"]:
                if ev.get("category", "personal") not in vis:
                    continue
                if self._matches_date(ev, d):
                    out.append((d, ev))
        out.sort(key=lambda item: (item[0], 0 if item[1].get("all_day") else 1, item[1].get("start_time", "00:00")))
        return out

    def smart_search(self, query):
        from difflib import SequenceMatcher
        q = query.strip().lower()
        if not q:
            return [], []
        cat_map = {c["id"]: c for c in self.data["categories"]}
        matched_cats = []
        for c in self.data["categories"]:
            lbl = (c.get("name_ru", "") + " " + c.get("name_en", "")).lower()
            if q.lstrip("#") in lbl or SequenceMatcher(None, q.lstrip("#"), c.get("name_ru", "").lower()).ratio() > 0.65:
                matched_cats.append(c)

        scored = []
        q_clean = q.lstrip("#")
        for ev in self.data["events"]:
            cat = cat_map.get(ev.get("category", "personal"), {})
            cat_names = (cat.get("name_ru", "") + " " + cat.get("name_en", "")).lower()
            title = ev.get("title", "").lower()
            notes = ev.get("notes", "").lower()
            dt_str = ev.get("date", "")
            score = 0
            if q_clean in title: score += 100
            if q_clean in cat_names: score += 85
            if q_clean in notes: score += 60
            if q_clean in dt_str or q_clean in ".".join(reversed(dt_str.split("-"))): score += 70
            if score == 0:
                for word in title.split():
                    if SequenceMatcher(None, q_clean, word).ratio() >= 0.72:
                        score += 45
                        break
            if score > 0:
                scored.append((score, ev))
        scored.sort(key=lambda x: (-x[0], x[1].get("date", "")))
        return [e for _, e in scored], matched_cats

    def search_events(self, query):
        q = query.strip().lower()
        if not q:
            return []
        return [e for e in self.data["events"]
                if q in e.get("title", "").lower() or q in e.get("notes", "").lower()]

    def pop_due_reminders(self, now=None):
        now = now or datetime.now()
        today_str = now.date().isoformat()
        due = []
        dirty = False
        for ev in self.data["events"]:
            rem = int(ev.get("reminder_min", -1))
            if rem < 0 or ev.get("notified_on") == today_str:
                continue
            if not self._matches_date(ev, now.date()):
                continue
            hh, mm = (9, 0) if ev.get("all_day") else map(int, ev.get("start_time", "09:00").split(":"))
            ev_dt = datetime(now.year, now.month, now.day, hh, mm)
            trig_dt = ev_dt - timedelta(minutes=rem)
            if trig_dt <= now <= ev_dt + timedelta(minutes=2):
                ev["notified_on"] = today_str
                due.append(ev)
                dirty = True
        if dirty:
            self.save()
        return due

if __name__ == "__main__":
    store = CalendarStore()
    if len(sys.argv) >= 4 and sys.argv[1] == "add":
        ev = store.add_event(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "12:00")
        print(json.dumps(ev, ensure_ascii=False))
    elif len(sys.argv) >= 2 and sys.argv[1] == "today":
        print(json.dumps(store.events_for_date(date.today()), ensure_ascii=False, indent=2))
