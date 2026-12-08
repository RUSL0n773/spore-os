#!/usr/bin/env python3
import subprocess, json, os, sys, base64

ICONS = "/opt/spore/viget/icons"
PIN_FILE = "/opt/spore/viget/pinned.json"
STATE = "/tmp/spore-taskbar-cycle.json"
IGNORE = {"xfdesktop", "plank", "eww", "xfce4-panel", "wrapper-2.0", "xfce4-notifyd"}

def load_pins():
    return json.load(open(PIN_FILE)) if os.path.exists(PIN_FILE) else []

def save_pins(pins):
    json.dump(pins, open(PIN_FILE, "w"), indent=2, ensure_ascii=False)

def resolve_icon(cls):
    c = cls.lower()
    for ext in ("svg", "png"):
        p = os.path.join(ICONS, f"{c}.{ext}")
        if os.path.exists(p): return p
    for d in ["/usr/share/icons/hicolor/48x48/apps", "/usr/share/icons/hicolor/scalable/apps", "/usr/share/icons/Papirus/48x48/apps", "/usr/share/pixmaps"]:
        for ext in ("svg", "png", "xpm"):
            p = os.path.join(d, f"{c}.{ext}")
            if os.path.exists(p): return p
    return f"{ICONS}/dock-apps.svg"

def get_wins():
    wins, act = [], ""
    try:
        raw = subprocess.check_output(["xprop", "-root", "_NET_ACTIVE_WINDOW"], stderr=subprocess.DEVNULL).decode()
        if "0x" in raw: act = f"0x{int(raw.split('0x')[-1].strip().split()[0], 16):08x}"
    except Exception: pass
    try:
        out = subprocess.check_output(["wmctrl", "-lx"], stderr=subprocess.DEVNULL).decode()
        for line in out.splitlines():
            p = line.split(None, 4)
            if len(p) < 4 or p[1] == "-1": continue
            cls = p[2].split(".")[-1].lower()
            if cls in IGNORE or cls.startswith("wrapper"): continue
            wid = f"0x{int(p[0], 16):08x}"
            wins.append({"id": wid, "cls": cls, "active": wid == act})
    except Exception: pass
    return wins

cmd_arg = sys.argv[1] if len(sys.argv) > 1 else ""
if cmd_arg == "click":
    aid, cmd = sys.argv[2], base64.b64decode(sys.argv[3]).decode()
    wins, pins = get_wins(), load_pins()
    pin = next((p for p in pins if p["id"] == aid), None)
    m = [w for w in wins if any(c in w["cls"] for c in (pin["classes"] if pin else [aid]))]
    if not m: subprocess.Popen(cmd, shell=True, start_new_session=True)
    elif len(m) == 1:
        if m[0]["active"]: subprocess.run(["xdotool", "windowminimize", str(int(m[0]["id"], 16))], stderr=subprocess.DEVNULL)
        else: subprocess.run(["wmctrl", "-ia", m[0]["id"]], stderr=subprocess.DEVNULL)
    else:
        st = json.load(open(STATE)) if os.path.exists(STATE) else {}
        idx = (st.get(aid, -1) + 1) % len(m)
        st[aid] = idx; json.dump(st, open(STATE, "w"))
        subprocess.run(["wmctrl", "-ia", m[idx]["id"]], stderr=subprocess.DEVNULL)
    sys.exit(0)
elif cmd_arg == "pin":
    aid = sys.argv[2]
    pins = load_pins()
    idx = next((i for i, p in enumerate(pins) if p["id"] == aid), -1)
    if idx >= 0: pins.pop(idx)
    else: pins.append({"id": aid, "name": aid.capitalize(), "classes": [aid], "cmd": f"{aid} &", "icon": resolve_icon(aid)})
    save_pins(pins); sys.exit(0)
elif cmd_arg == "move":
    aid, d, pins = sys.argv[2], int(sys.argv[3]), load_pins()
    idx = next((i for i, p in enumerate(pins) if p["id"] == aid), -1)
    if idx >= 0 and 0 <= idx + d < len(pins):
        pins[idx], pins[idx + d] = pins[idx + d], pins[idx]
        save_pins(pins)
    sys.exit(0)
elif cmd_arg == "close":
    aid, pins = sys.argv[2], load_pins()
    pin = next((p for p in pins if p["id"] == aid), None)
    for w in get_wins():
        if any(c in w["cls"] for c in (pin["classes"] if pin else [aid])):
            subprocess.run(["wmctrl", "-ic", w["id"]], stderr=subprocess.DEVNULL)
    sys.exit(0)

wins, pins, groups, used = get_wins(), load_pins(), [], set()
for p in pins:
    m = [w for w in wins if any(c in w["cls"] for c in p["classes"])]
    for w in m: used.add(w["id"])
    groups.append({"id": p["id"], "name": p["name"], "icon": p["icon"], "pinned": True, "count": len(m), "active": any(w["active"] for w in m), "cmd": base64.b64encode(p["cmd"].encode()).decode()})

extra = {}
for w in wins:
    if w["id"] in used: continue
    c = w["cls"]
    if c not in extra:
        extra[c] = {"id": c, "name": c.capitalize(), "icon": resolve_icon(c), "pinned": False, "count": 0, "active": False, "cmd": base64.b64encode(f"{c} &".encode()).decode()}
    extra[c]["count"] += 1
    if w["active"]: extra[c]["active"] = True
groups.extend(extra.values())
print(json.dumps(groups))
