#!/bin/sh
ICONS="/opt/spore/viget/icons"
OUT=$(wpctl get-volume @DEFAULT_AUDIO_SINK@ 2>/dev/null)

if echo "$OUT" | grep -q "MUTED"; then
  echo "$ICONS/vol-mute.svg"
  exit 0
fi

VOL=$(echo "$OUT" | awk '{printf "%d", $2*100}')
[ -z "$VOL" ] && VOL=0

if [ "$VOL" -eq 0 ]; then
  echo "$ICONS/vol-mute.svg"
elif [ "$VOL" -le 33 ]; then
  echo "$ICONS/vol-low.svg"
elif [ "$VOL" -le 66 ]; then
  echo "$ICONS/vol-mid.svg"
else
  echo "$ICONS/vol-high.svg"
fi
