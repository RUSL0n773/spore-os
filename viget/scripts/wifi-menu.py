#!/usr/bin/env python3
import subprocess, json, sys

def get_saved():
    try:
        out = subprocess.check_output(["nmcli", "-t", "-f", "NAME,TYPE", "connection", "show"], stderr=subprocess.DEVNULL).decode()
        return {ln.split(":", 1)[0].strip() for ln in out.splitlines() if ":802-11-wireless" in ln}
    except Exception:
        return set()

def scan(rescan=False):
    if rescan:
        subprocess.run(["nmcli", "dev", "wifi", "rescan"], stderr=subprocess.DEVNULL)
    saved = get_saved()
    out = subprocess.check_output(["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list"], stderr=subprocess.DEVNULL).decode(errors="ignore")
    nets, seen = [], set()
    for line in out.splitlines():
        p = line.split(":")
        if len(p) < 4: continue
        ssid = p[1].strip()
        if not ssid or ssid in seen: continue
        seen.add(ssid)
        sig = int(p[2]) if p[2].isdigit() else 0
        locked = bool(p[3].strip() and p[3].strip() != "--")
        nets.append({"active": p[0] == "*", "ssid": ssid, "signal": sig, "locked": locked, "saved": ssid in saved})
    nets.sort(key=lambda x: (not x["active"], not x["saved"], -x["signal"]))
    return nets[:10]

cmd = sys.argv[1] if len(sys.argv) > 1 else ""
if cmd == "rescan":
    print(json.dumps(scan(True), ensure_ascii=False))
elif cmd == "toggle":
    st = subprocess.check_output(["nmcli", "radio", "wifi"], stderr=subprocess.DEVNULL).decode().strip()
    subprocess.run(["nmcli", "radio", "wifi", "off" if st == "enabled" else "on"], stderr=subprocess.DEVNULL)
elif cmd == "disconnect":
    subprocess.Popen(["nmcli", "connection", "down", sys.argv[2]], stderr=subprocess.DEVNULL)
elif cmd == "connect":
    ssid = sys.argv[2]
    pwd = sys.argv[3] if len(sys.argv) > 3 else ""
    if not pwd and ssid in get_saved():
        subprocess.Popen(["nmcli", "connection", "up", ssid], stderr=subprocess.DEVNULL)
    else:
        args = ["nmcli", "dev", "wifi", "connect", ssid]
        if pwd: args += ["password", pwd]
        subprocess.Popen(args, stderr=subprocess.DEVNULL)
else:
    print(json.dumps(scan(False), ensure_ascii=False))
