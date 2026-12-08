#!/usr/bin/env python3
import subprocess, json, sys

def pw_objects():
    try:
        raw = subprocess.check_output(["pw-dump"], stderr=subprocess.DEVNULL).decode(errors="ignore")
        return json.loads(raw)
    except Exception:
        return []

def linear_to_pct(val):
    if val is None or val <= 0:
        return 0
    return int(round((float(val) ** (1.0 / 3.0)) * 100))

def extract_vol_mute(params):
    vol, muted = 100, False
    for p in (params or {}).get("Props", []):
        if "mute" in p:
            muted = bool(p["mute"])
        if "channelVolumes" in p and p["channelVolumes"]:
            avg = sum(p["channelVolumes"]) / len(p["channelVolumes"])
            vol = linear_to_pct(avg)
        elif "volume" in p and isinstance(p["volume"], (int, float)):
            vol = linear_to_pct(p["volume"])
    return vol, muted

if len(sys.argv) > 1:
    cmd = sys.argv[1]
    if cmd == "set" and len(sys.argv) > 2:
        subprocess.run(["wpctl", "set-default", str(sys.argv[2])], stderr=subprocess.DEVNULL)
        sys.exit(0)
    elif cmd == "apps":
        objs = pw_objects()
        apps = []
        for obj in objs:
            if obj.get("type") != "PipeWire:Interface:Node":
                continue
            info = obj.get("info") or {}
            props = info.get("props") or {}
            if props.get("media.class") != "Stream/Output/Audio":
                continue
            app_name = props.get("application.name") or props.get("node.name") or ""
            if not app_name or app_name.lower() in ("cava", "pw-dump"):
                continue
            media = (props.get("media.name") or "").strip()
            ignore_media = {app_name.lower(), "audiostream", "playback", "audio", "output"}
            title = f"{app_name} · {media}" if (media and media.lower() not in ignore_media) else app_name
            icon = (
                props.get("application.icon-name")
                or props.get("application.process.binary")
                or app_name.lower()
            )
            serial = str(props.get("object.serial") or obj.get("id"))
            vol, muted = extract_vol_mute(info.get("params"))
            apps.append({
                "id": serial,
                "name": title,
                "icon": icon,
                "vol": vol,
                "muted": muted,
            })
        print(json.dumps(apps, ensure_ascii=False))
        sys.exit(0)

objs = pw_objects()
def_sink_name = ""
for obj in objs:
    if obj.get("type") == "PipeWire:Interface:Metadata":
        for meta in obj.get("metadata") or []:
            if meta.get("key") == "default.audio.sink":
                val = meta.get("value")
                if isinstance(val, dict):
                    def_sink_name = val.get("name", "")
                elif isinstance(val, str):
                    try:
                        def_sink_name = json.loads(val).get("name", "")
                    except Exception:
                        pass

sinks = []
for obj in objs:
    if obj.get("type") != "PipeWire:Interface:Node":
        continue
    info = obj.get("info") or {}
    props = info.get("props") or {}
    if props.get("media.class") != "Audio/Sink":
        continue
    n_name = props.get("node.name", "")
    desc = props.get("node.description") or props.get("node.nick") or n_name
    sinks.append({
        "name": str(obj.get("id")),
        "desc": str(desc)[:28],
        "active": (n_name == def_sink_name) if def_sink_name else False,
    })

if sinks and not any(s["active"] for s in sinks):
    sinks[0]["active"] = True

print(json.dumps(sinks, ensure_ascii=False))
