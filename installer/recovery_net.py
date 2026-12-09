import subprocess

def check_internet(timeout=3):
    urls = [
        "https://github.com/RUSL0n773/spore-os",
        "https://voidlinux.org"
    ]
    for url in urls:
        try:
            r = subprocess.run(
                ["curl", "-IsL", "--connect-timeout", "5", url],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            if r.returncode == 0:
                return True
        except Exception:
            pass
    return False

def scan_wifi():
    try:
        subprocess.run(
            ["nmcli", "device", "wifi", "rescan"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5
        )
        out = subprocess.check_output(
            ["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list"],
            text=True, timeout=6
        )
    except Exception:
        return []
    nets, seen = [], set()
    for line in out.strip().splitlines():
        parts = line.split(":")
        if len(parts) < 4:
            continue
        active = (parts[0].strip() == "*")
        ssid = parts[1].strip()
        if not ssid or ssid in seen:
            continue
        seen.add(ssid)
        sig = int(parts[2]) if parts[2].isdigit() else 0
        sec = parts[3].strip()
        nets.append({"active": active, "ssid": ssid, "signal": sig, "secure": bool(sec and sec != "--")})
    return sorted(nets, key=lambda x: (not x["active"], -x["signal"]))

def connect_wifi(ssid, password=""):
    cmd = ["nmcli", "device", "wifi", "connect", ssid]
    if password:
        cmd += ["password", password]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        return (r.returncode == 0), (r.stderr.strip() or r.stdout.strip())
    except Exception as e:
        return False, str(e)
