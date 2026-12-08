#!/bin/sh
case "$1" in
  app)
    WIN=$(xdotool getactivewindow getwindowclassname 2>/dev/null)
    if [ -z "$WIN" ] || [ "$WIN" = "xfdesktop" ] || [ "$WIN" = "Eww" ]; then
      echo "Рабочий стол"
    else
      echo "$WIN" | cut -c1-18
    fi
    ;;
  ram)
    free -m | awk '/Mem:/ {printf "%d МБ", $3}'
    ;;
  vol)
    wpctl get-volume @DEFAULT_AUDIO_SINK@ 2>/dev/null |
      awk '{if (/MUTED/) print "Выкл"; else printf "%.0f%%",$2*100}' || echo "70%"
    ;;
  vol_num)
    wpctl get-volume @DEFAULT_AUDIO_SINK@ 2>/dev/null | awk '{printf "%.0f",$2*100}' || echo "70"
    ;;
  wifi)
    SSID=$(nmcli -t -f ACTIVE,SSID dev wifi 2>/dev/null | sed -n 's/^yes://p' | head -n 1 | cut -c1-12)
    [ -n "$SSID" ] && echo "$SSID" || echo "Нет сети"
    ;;
  wifi_state)
    nmcli radio wifi 2>/dev/null | grep -q "enabled" && echo "Включён" || echo "Выключен"
    ;;
  bt)
    bluetoothctl show 2>/dev/null | awk -F': ' '/Powered:/ {print ($2=="yes" ? "Вкл" : "Выкл")}' || echo "Выкл"
    ;;
  bat)
    found=0
    for b in /sys/class/power_supply/BAT*; do
      [ -f "$b/capacity" ] || continue
      found=1
      cat "$b/capacity"
      break
    done
    [ "$found" -eq 1 ] || echo "100"
    ;;
esac
