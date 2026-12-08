#!/usr/bin/env python3
import subprocess, json, sys, re

def run_bt(*args, timeout=2):
    try:
        return subprocess.check_output(["bluetoothctl", *args], stderr=subprocess.DEVNULL, timeout=timeout).decode(errors="ignore")
    except Exception:
        return ""

cmd = sys.argv[1] if len(sys.argv) > 1 else ""
if cmd == "toggle":
    on = "Powered: yes" in run_bt("show")
    run_bt("power", "off" if on else "on")
    sys.exit(0)
elif cmd == "connect" and len(sys.argv) > 2:
    mac = sys.argv[2]
    run_bt("trust", mac)
    out = run_bt("connect", mac, timeout=7)
    sys.exit(0 if "Connection successful" in out or "Connected: yes" in run_bt("info", mac) else 1)
elif cmd == "disconnect" and len(sys.argv) > 2:
    run_bt("disconnect", sys.argv[2])
    sys.exit(0)
elif cmd == "scan":
    try:
        subprocess.run(["bluetoothctl", "--timeout", "3", "scan", "on"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
    except Exception:
        pass

if "Powered: yes" not in run_bt("show"):
    print("[]")
    sys.exit(0)

# Быстрое чтение всех устройств через D-Bus (0.02 сек вместо многократных вызовов bluetoothctl)
try:
    import dbus
    bus = dbus.SystemBus()
    om = dbus.Interface(bus.get_object("org.bluez", "/"), "org.freedesktop.DBus.ObjectManager")
    objs = om.GetManagedObjects()
    devs = []
    for path, ifaces in objs.items():
        dev = ifaces.get("org.bluez.Device1")
        if not dev: continue
        mac = str(dev.get("Address", ""))
        name = str(dev.get("Alias") or dev.get("Name") or mac)
        conn = bool(dev.get("Connected", False))
        paired = bool(dev.get("Paired", False))
        kind = str(dev.get("Icon", "bluetooth"))
        is_mac = (name.replace("-", ":") == mac)
        devs.append({"mac": mac, "name": name, "connected": conn, "paired": paired, "kind": kind, "_u": is_mac})
    devs.sort(key=lambda x: (not x["connected"], not x["paired"], x["_u"], x["name"].lower()))
    for d in devs: d.pop("_u", None)
    print(json.dumps(devs[:10], ensure_ascii=False))
    sys.exit(0)
except Exception:
    pass

paired_macs = set(re.findall(r"Device ([0-9A-F:]{17})", run_bt("devices", "Paired")))
devs = []
for line in run_bt("devices").splitlines()[:10]:
    m = re.match(r"Device ([0-9A-F:]{17})\s+(.*)", line.strip())
    if not m: continue
    mac, name = m.group(1), m.group(2).strip() or m.group(1)
    info = run_bt("info", mac)
    conn = "Connected: yes" in info
    ic_m = re.search(r"Icon:\s*(\S+)", info)
    devs.append({"mac": mac, "name": name, "connected": conn, "paired": mac in paired_macs, "kind": ic_m.group(1) if ic_m else "bluetooth"})
devs.sort(key=lambda x: (not x["connected"], not x["paired"], x["name"].lower()))
print(json.dumps(devs, ensure_ascii=False))
