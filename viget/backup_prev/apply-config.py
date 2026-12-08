#!/usr/bin/env python3
import os, sys, json, subprocess

BASE = os.path.expanduser("~/spore/viget")
CFG_PATH = os.path.join(BASE, "bar-config.json")
WALLPAPER = os.path.expanduser("~/.cache/spore/wallpaper.png")
SCSS_OUT = os.path.join(BASE, "auto-theme.scss")
YUCK_OUT = os.path.join(BASE, "eww.yuck")

with open(CFG_PATH, "r") as f:
    cfg = json.load(f)

args = sys.argv[1:]
if args:
    cmd = args[0]
    if cmd == "mode":
        cfg["color_mode"] = args[1]
    elif cmd == "color":
        cfg["color_mode"] = "custom"
        cfg["custom_color"] = args[1]
    elif cmd == "toggle_text":
        mod = args[1]
        cfg["show_text"][mod] = not cfg["show_text"].get(mod, True)
    elif cmd == "move":
        mod, direction = args[1], int(args[2])
        order = cfg["right_order"]
        if mod in order:
            idx = order.index(mod)
            new_idx = idx + direction
            if 0 <= new_idx < len(order):
                order[idx], order[new_idx] = order[new_idx], order[idx]
    with open(CFG_PATH, "w") as f:
        json.dump(cfg, f, indent=2)

accent = cfg.get("custom_color", "#52e098")
if cfg.get("color_mode") == "auto" and os.path.exists(WALLPAPER):
    try:
        from PIL import Image
        img = Image.open(WALLPAPER).convert("RGB").resize((50, 50))
        vibrant = [p for p in img.getdata() if 45 < max(p) < 245 and (max(p) - min(p)) > 35]
        if vibrant:
            r = sum(p[0] for p in vibrant) // len(vibrant)
            g = sum(p[1] for p in vibrant) // len(vibrant)
            b = sum(p[2] for p in vibrant) // len(vibrant)
            accent = f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        pass

h = accent.lstrip("#")
rgb = tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
with open(SCSS_OUT, "w") as f:
    f.write(f"$accent: {accent};\n$accent-border: rgba({rgb[0]}, {rgb[1]}, {rgb[2]}, 0.45);\n$accent-soft: rgba({rgb[0]}, {rgb[1]}, {rgb[2]}, 0.16);\n")

st = cfg["show_text"]
mods = {
    "vol": f"""      (eventbox :onscroll "if [ '{{}}' = 'up' ]; then wpctl set-volume -l 1.5 @DEFAULT_AUDIO_SINK@ 5%+; else wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-; fi"
        (button :class "tray-pill" :onclick "pavucontrol &" (box :space-evenly false :spacing 5 (image :path vol_icon :image-width 19 :image-height 19) {'(label :text volume)' if st.get('vol') else ''})))""",
    "bt": f"""      (button :class "tray-pill" :onclick "/opt/spore/viget/scripts/toggle-bt.sh" (box :space-evenly false :spacing 5 (image :path bt_icon :image-width 18 :image-height 18) {'(label :text bluetooth)' if st.get('bt') else ''}))""",
    "wifi": f"""      (button :class "tray-pill" :onclick "nm-connection-editor &" (box :space-evenly false :spacing 5 (image :path wifi_icon :image-width 18 :image-height 18) {'(label :text wifi)' if st.get('wifi') else ''}))""",
    "ram": f"""      (button :class "tray-pill" :onclick "xfce4-taskmanager &" (box :space-evenly false :spacing 5 (image :path ram_icon :image-width 12 :image-height 18) {'(label :text ram)' if st.get('ram') else ''}))""",
    "bat": f"""      (button :class "tray-pill" :onclick "xfce4-power-manager-settings &" (box :space-evenly false :spacing 5 (image :path bat_icon :image-width 20 :image-height 17) {'(label :text "${battery}%")' if st.get('bat') else ''}))"""
}

ordered = "\n".join(mods[m] for m in cfg["right_order"] if m in mods)
names = {"vol": "Звук", "bt": "Bluetooth", "wifi": "Wi-Fi", "ram": "Память RAM", "bat": "Батарея"}
rows = "\n".join(f"""      (box :class "set-row" :space-evenly false :spacing 8 (label :hexpand true :halign "start" :text "{names[m]}") (button :class "set-btn" :onclick "/opt/spore/viget/scripts/apply-config.py toggle_text {m}" "{'Цифры: ВКЛ' if st.get(m) else 'Только иконка'}") (button :class "set-arrow" :onclick "/opt/spore/viget/scripts/apply-config.py move {m} -1" "↑") (button :class "set-arrow" :onclick "/opt/spore/viget/scripts/apply-config.py move {m} 1" "↓"))""" for m in cfg["right_order"])
mode_cls = "set-btn active" if cfg["color_mode"] == "auto" else "set-btn"

with open(YUCK_OUT, "w") as f:
    f.write(f"""(include "windows.yuck")
(defpoll clock :interval "1s" "date '+%H:%M'")
(defpoll date_str :interval "30s" "date '+%a, %d %b'")
(defpoll active_app :interval "1s" "/opt/spore/viget/scripts/sysinfo.sh app")
(defpoll ram :interval "3s" "/opt/spore/viget/scripts/sysinfo.sh ram")
(defpoll ram_icon :interval "3s" "/opt/spore/viget/scripts/ram-svg.sh")
(defpoll volume :interval "1s" "/opt/spore/viget/scripts/sysinfo.sh vol")
(defpoll vol_icon :interval "1s" "/opt/spore/viget/scripts/vol-icon.sh")
(defpoll wifi :interval "5s" "/opt/spore/viget/scripts/sysinfo.sh wifi")
(defpoll wifi_icon :interval "5s" "/opt/spore/viget/scripts/wifi-icon.sh")
(defpoll bluetooth :interval "3s" "/opt/spore/viget/scripts/sysinfo.sh bt")
(defpoll bt_icon :interval "3s" "/opt/spore/viget/scripts/bt-icon.sh")
(defpoll battery :interval "15s" "/opt/spore/viget/scripts/sysinfo.sh bat")
(defpoll bat_icon :interval "5s" "/opt/spore/viget/scripts/bat-svg.sh")

(defwindow spore-bar :monitor 0 :geometry (geometry :x "0px" :y "0px" :width "100%" :height "28px" :anchor "top center") :stacking "fg" :reserve (struts :distance "28px" :side "top") :windowtype "dock"
  (centerbox :class "bar"
    (box :class "bar-left" :halign "start" :space-evenly false :spacing 2
      (button :class "brand" :onclick "eww close spore-settings 2>/dev/null; eww open --toggle popup-spore" (image :path "/opt/spore/viget/icons/spore-logo.svg" :image-width 18 :image-height 18))
      (label :class "sep" :text "|")
      (label :class "active-app" :text active_app)
      (button :class "menu-item" :onclick "thunar &" "Файлы")
      (button :class "menu-item" :onclick "xfce4-terminal &" "Терминал")
      (button :class "menu-item" :onclick "eww close popup-spore 2>/dev/null; eww open --toggle spore-settings" "Настройки панели"))
    (box :class "bar-center" :halign "center" :space-evenly false :spacing 6 (label :class "date" :text date_str) (label :class "clock-divider" :text "•") (label :class "clock" :text clock))
    (box :class "bar-right" :halign "end" :space-evenly false :spacing 4 (systray :class "systray" :spacing 6 :icon-size 14)
{ordered}
      (button :class "show-desktop" :onclick "/opt/spore/viget/scripts/toggle-desktop.sh" ""))))

(defwindow spore-settings :monitor 0 :geometry (geometry :x "12px" :y "36px" :width "320px" :anchor "top left") :stacking "overlay"
  (box :class "settings-card" :orientation "v" :space-evenly false :spacing 12
    (box :space-evenly false (label :class "set-title" :hexpand true :halign "start" :text "НАСТРОЙКИ SPORE BAR") (button :class "set-close" :onclick "eww close spore-settings" "✕"))
    (box :orientation "v" :space-evenly false :spacing 6 (label :class "set-subtitle" :halign "start" :text "Цвет акцента и нижней линии")
      (box :space-evenly false :spacing 6 (button :class "{mode_cls}" :onclick "/opt/spore/viget/scripts/apply-config.py mode auto" "Авто")
        (button :class "color-dot" :style "background-color: #52e098;" :onclick "/opt/spore/viget/scripts/apply-config.py color '#52e098'" "")
        (button :class "color-dot" :style "background-color: #38bdf8;" :onclick "/opt/spore/viget/scripts/apply-config.py color '#38bdf8'" "")
        (button :class "color-dot" :style "background-color: #f59e0b;" :onclick "/opt/spore/viget/scripts/apply-config.py color '#f59e0b'" "")
        (button :class "color-dot" :style "background-color: #ef4444;" :onclick "/opt/spore/viget/scripts/apply-config.py color '#ef4444'" "")
        (button :class "color-dot" :style "background-color: #c084fc;" :onclick "/opt/spore/viget/scripts/apply-config.py color '#c084fc'" "")))
    (box :orientation "v" :space-evenly false :spacing 6 (label :class "set-subtitle" :halign "start" :text "Порядок и цифры правой панели")
{rows})))
""")

subprocess.run(["eww", "reload"], stderr=subprocess.DEVNULL)
