#!/bin/sh
ICONS="$HOME/spore/viget/icons"
if bluetoothctl show 2>/dev/null | grep -q "Powered: yes"; then
  echo "$ICONS/bt-on.svg"
else
  echo "$ICONS/bt-off.svg"
fi
