#!/bin/sh
ICONS="/opt/spore/viget/icons"
SIGNAL=$(nmcli -t -f IN-USE,SIGNAL dev wifi 2>/dev/null | grep '^\*:' | cut -d: -f2 | head -n 1)

if [ -z "$SIGNAL" ]; then
  echo "$ICONS/wifi-off.svg"
elif [ "$SIGNAL" -le 35 ]; then
  echo "$ICONS/wifi-low.svg"
elif [ "$SIGNAL" -le 70 ]; then
  echo "$ICONS/wifi-mid.svg"
else
  echo "$ICONS/wifi-full.svg"
fi
