#!/bin/sh
ICONS="/opt/spore/viget/icons"
SIGNAL=$(nmcli -t -f ACTIVE,SIGNAL dev wifi 2>/dev/null | sed -n 's/^yes://p' | head -n 1)

if [ -z "$SIGNAL" ]; then
  echo "$ICONS/wifi-off.svg"
elif [ "$SIGNAL" -le 35 ]; then
  echo "$ICONS/wifi-low.svg"
elif [ "$SIGNAL" -le 70 ]; then
  echo "$ICONS/wifi-mid.svg"
else
  echo "$ICONS/wifi-full.svg"
fi
