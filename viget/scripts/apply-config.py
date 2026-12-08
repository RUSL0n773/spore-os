#!/usr/bin/env python3
import os, sys, json, subprocess

BASE = os.path.expanduser("~/spore/viget")
CFG_PATH = os.path.join(BASE, "bar-config.json")
WALLPAPER = os.path.expanduser("~/.cache/spore/wallpaper.png")
SCSS_OUT, YUCK_OUT = os.path.join(BASE, "auto-theme.scss"), os.path.join(BASE, "eww.yuck")

cfg = json.load(open(CFG_PATH))
args = sys.argv[1:]
if args:
    cmd = args[0]
    if cmd == "mode": cfg["color_mode"] = args[1]
    elif cmd == "color": cfg["color_mode"], cfg["custom_color"] = "custom", args[1]
    elif cmd == "toggle_text": cfg["show_text"][args[1]] = not cfg["show_text"].get(args[1], True)
    elif cmd == "move":
        mod, d, order = args[1], int(args[2]), cfg["right_order"]
        if mod in order and 0 <= order.index(mod) + d < len(order):
            i = order.index(mod)
            order[i], order[i + d] = order[i + d], order[i]
    json.dump(cfg, open(CFG_PATH, "w"), indent=2)

accent = cfg.get("custom_color", "#52e098")
if cfg.get("color_mode") == "auto" and os.path.exists(WALLPAPER):
    try:
        from PIL import Image
        img = Image.open(WALLPAPER).convert("RGB").resize((50, 50))
        vib = [p for p in img.getdata() if 45 < max(p) < 245 and (max(p) - min(p)) > 35]
        if vib:
            accent = f"#{sum(p[0] for p in vib)//len(vib):02x}{sum(p[1] for p in vib)//len(vib):02x}{sum(p[2] for p in vib)//len(vib):02x}"
    except Exception: pass

h = accent.lstrip("#")
r, g, b = (int(h[i:i+2], 16) for i in (0, 2, 4))
open(SCSS_OUT, "w").write(f"$accent: {accent};\n$accent-border: rgba({r}, {g}, {b}, 0.45);\n$accent-soft: rgba({r}, {g}, {b}, 0.16);\n")

st = cfg["show_text"]
mods = {
    "vol": f'''(eventbox :onscroll "if [ '{{}}' = 'up' ]; then wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+; else wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-; fi" (button :class "tray-pill" :onclick "eww close popup-wifi popup-spore spore-settings 2>/dev/null; eww update audio_sinks=$(/opt/spore/viget/scripts/audio-menu.py); eww open --toggle popup-vol" (box :space-evenly false :spacing 5 (image :path vol_icon :image-width 19 :image-height 19) {'(label :text volume)' if st.get('vol') else ''})))''',
    "bt": f'''(button :class "tray-pill" :onclick "/opt/spore/viget/scripts/toggle-bt.sh" (box :space-evenly false :spacing 5 (image :path bt_icon :image-width 18 :image-height 18) {'(label :text bluetooth)' if st.get('bt') else ''}))''',
    "wifi": f'''(button :class "tray-pill" :onclick "eww close popup-vol popup-spore spore-settings 2>/dev/null; eww update wifi_list=$(/opt/spore/viget/scripts/wifi-menu.py); eww open --toggle popup-wifi" (box :space-evenly false :spacing 5 (image :path wifi_icon :image-width 18 :image-height 18) {'(label :text wifi)' if st.get('wifi') else ''}))''',
    "ram": f'''(button :class "tray-pill" :onclick "xfce4-taskmanager &" (box :space-evenly false :spacing 5 (image :path ram_icon :image-width 12 :image-height 18) {'(label :text ram)' if st.get('ram') else ''}))''',
    "bat": f'''(button :class "tray-pill" :onclick "xfce4-power-manager-settings &" (box :space-evenly false :spacing 5 (image :path bat_icon :image-width 20 :image-height 17) {'(label :text "${battery}%")' if st.get('bat') else ''}))'''
}
rw = "\n      ".join(mods[m] for m in cfg["right_order"] if m in mods)

open(YUCK_OUT, "w").write(f'''(include "windows.yuck")
(defpoll clock :interval "1s" "date '+%H:%M'")
(defpoll date_str :interval "30s" "date '+%a, %d %b'")
(defpoll taskbar_apps :interval "150ms" "/opt/spore/viget/scripts/taskbar.py")
(defpoll ram :interval "3s" "/opt/spore/viget/scripts/sysinfo.sh ram")
(defpoll ram_icon :interval "3s" "/opt/spore/viget/scripts/ram-svg.sh")
(defpoll volume :interval "1s" "/opt/spore/viget/scripts/sysinfo.sh vol")
(defpoll vol_num :interval "1s" "/opt/spore/viget/scripts/sysinfo.sh vol_num")
(defpoll vol_muted :interval "1s" "/opt/spore/viget/scripts/sysinfo.sh vol_muted")
(defpoll vol_icon :interval "1s" "/opt/spore/viget/scripts/vol-icon.sh")
(defpoll wifi :interval "4s" "/opt/spore/viget/scripts/sysinfo.sh wifi")
(defpoll wifi_enabled :interval "3s" "/opt/spore/viget/scripts/sysinfo.sh wifi_enabled")
(defpoll wifi_icon :interval "4s" "/opt/spore/viget/scripts/wifi-icon.sh")
(defpoll bluetooth :interval "3s" "/opt/spore/viget/scripts/sysinfo.sh bt")
(defpoll bt_icon :interval "3s" "/opt/spore/viget/scripts/bt-icon.sh")
(defpoll battery :interval "15s" "/opt/spore/viget/scripts/sysinfo.sh bat")
(defpoll bat_icon :interval "5s" "/opt/spore/viget/scripts/bat-svg.sh")
(defvar wifi_list "[]")
(defvar audio_sinks "[]")

(defwindow spore-bar :monitor 0 :geometry (geometry :x "0px" :y "0px" :width "100%" :height "30px" :anchor "top center") :stacking "fg" :reserve (struts :distance "30px" :side "top") :windowtype "dock"
  (centerbox :class "bar"
    (box :class "bar-left" :halign "start" :space-evenly false :spacing 0
      (button :class "brand" :onclick "eww close spore-settings popup-vol popup-wifi 2>/dev/null; eww open --toggle popup-spore" (image :path "/opt/spore/viget/icons/spore-logo.svg" :image-width 18 :image-height 18))
      (label :class "sep" :text "|")
      (box :class "taskbar" :space-evenly false :spacing 0
        (for app in taskbar_apps
          (button :class {{app.active ? "task-item active" : (app.count > 0 ? "task-item running" : "task-item")}}
                  :onclick "/opt/spore/viget/scripts/taskbar.py click '${{app.id}}' '${{app.cmd}}'"
                  :onrightclick "eww update task_ctx_id='${{app.id}}' task_ctx_name='${{app.name}}' task_ctx_pinned='${{app.pinned}}' task_ctx_count='${{app.count}}' && eww open --toggle popup-task"
            (box :space-evenly false :spacing 4
              (image :path {{app.icon}} :image-width 17 :image-height 17)
              (label :visible {{app.count > 1}} :class "task-badge" :text {{app.count}}))))))
    (box :class "bar-center" :halign "center" :space-evenly false :spacing 6 (label :class "date" :text date_str) (label :class "clock-divider" :text "•") (label :class "clock" :text clock))
    (box :class "bar-right" :halign "end" :space-evenly false :spacing 4 (systray :class "systray" :spacing 6 :icon-size 14)
      {rw}
      (button :class "show-desktop" :onclick "/opt/spore/viget/scripts/toggle-desktop.sh" ""))))
''')
subprocess.run(["eww", "reload"], stderr=subprocess.DEVNULL)
