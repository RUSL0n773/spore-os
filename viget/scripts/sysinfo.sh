#!/bin/sh
case "$1" in
  ram) free -m | awk '/Mem:/ {printf "%d МБ", $3}' ;;
  vol) wpctl get-volume @DEFAULT_AUDIO_SINK@ 2>/dev/null | awk '{if (/MUTED/) print "Выкл"; else printf "%.0f%%",$2*100}' || echo "70%" ;;
  vol_num) wpctl get-volume @DEFAULT_AUDIO_SINK@ 2>/dev/null | awk '{printf "%.0f",$2*100}' || echo "70" ;;
  vol_muted) wpctl get-volume @DEFAULT_AUDIO_SINK@ 2>/dev/null | grep -q "MUTED" && echo "true" || echo "false" ;;
  wifi) SSID=$(nmcli -t -f IN-USE,SSID dev wifi 2>/dev/null | grep '^\*:' | cut -d: -f2- | head -n 1 | cut -c1-14); [ -n "$SSID" ] && echo "$SSID" || (nmcli -t -f TYPE,STATE dev 2>/dev/null | grep -q "^ethernet:connected" && echo "Ethernet" || echo "Нет сети") ;;
  wifi_enabled) nmcli radio wifi 2>/dev/null | grep -q "enabled" && echo "true" || echo "false" ;;
  bt) bluetoothctl show 2>/dev/null | awk -F': ' '/Powered:/ {print ($2=="yes" ? "Вкл" : "Выкл")}' || echo "Выкл" ;;
  bat) for b in /sys/class/power_supply/BAT*; do [ -f "$b/capacity" ] && cat "$b/capacity" && exit 0; done; echo "100" ;;
esac
