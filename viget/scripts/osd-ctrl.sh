#!/bin/sh
ACTION="$1"
STATE="/tmp/spore-osd.json"
PID_FILE="$HOME/.cache/spore/bar.pid"

case "$ACTION" in
  vol-up)
    wpctl set-mute @DEFAULT_AUDIO_SINK@ 0
    wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+
    KIND="vol"
    ;;
  vol-down)
    wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-
    KIND="vol"
    ;;
  vol-mute)
    wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle
    KIND="vol"
    ;;
  bri-up)
    brightnessctl -q set +5%
    KIND="bri"
    ;;
  bri-down)
    brightnessctl -q set 5%-
    KIND="bri"
    ;;
  *)
    exit 1
    ;;
esac

if [ "$KIND" = "vol" ]; then
  RAW=$(wpctl get-volume @DEFAULT_AUDIO_SINK@ 2>/dev/null)
  PCT=$(echo "$RAW" | awk '{printf "%d", $2 * 100}')
  MUTED=false
  echo "$RAW" | grep -q "MUTED" && MUTED=true
  printf '{"kind":"vol","pct":%d,"muted":%s}\n' "${PCT:-0}" "$MUTED" > "$STATE"
else
  CUR=$(brightnessctl -q get 2>/dev/null || echo 0)
  MAX=$(brightnessctl -q max 2>/dev/null || echo 100)
  PCT=$(( CUR * 100 / (MAX > 0 ? MAX : 1) ))
  printf '{"kind":"bri","pct":%d,"muted":false}\n' "$PCT" > "$STATE"
fi

if [ -r "$PID_FILE" ]; then
  PID=$(cat "$PID_FILE" 2>/dev/null)
  [ -n "$PID" ] && kill -USR2 "$PID" 2>/dev/null || true
fi
