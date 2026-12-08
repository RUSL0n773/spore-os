#!/bin/sh
BAT_DIR=$(ls -d /sys/class/power_supply/BAT* 2>/dev/null | head -n 1)
OUT="/tmp/spore-bat.svg"
if [ -z "$BAT_DIR" ]; then CAP=100; STATUS="Full"; else CAP=$(cat "$BAT_DIR/capacity" 2>/dev/null || echo 100); STATUS=$(cat "$BAT_DIR/status" 2>/dev/null || echo "Discharging"); fi
WIDTH=$(awk -v c="$CAP" 'BEGIN {printf "%.2f", (c / 100.0) * 15.2}')
ECO=0; [ -f "$HOME/.config/spore/eco_mode" ] && ECO=1

if [ "$STATUS" = "Charging" ]; then
  IS_CHARGING=1
  if [ "$ECO" -eq 1 ]; then STROKE_COLOR="#f59e0b"; FILL_COLOR="#30d158"
  else STROKE_COLOR="#30d158"; FILL_COLOR="#30d158"; fi
elif [ "$ECO" -eq 1 ]; then
  IS_CHARGING=0; STROKE_COLOR="#f59e0b"; FILL_COLOR="#f59e0b"
elif [ "$CAP" -le 20 ]; then
  IS_CHARGING=0; STROKE_COLOR="#ff453a"; FILL_COLOR="#ff453a"
else
  IS_CHARGING=0; STROKE_COLOR="#eef2f0"; FILL_COLOR="#eef2f0"
fi

CAP_PATH="M21.4 8.8h1.1a1.3 1.3 0 0 1 1.3 1.3v3.8a1.3 1.3 0 0 1-1.3 1.3h-1.1V8.8z"
if [ "$IS_CHARGING" -eq 1 ]; then
  cat << SVG > "$OUT"
<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none">
  <defs><mask id="bolt-cut"><rect x="0" y="0" width="24" height="24" fill="white"/><path d="M12.4 5.0L8.2 12.1h3.1l-1 6.9 4.2-7.1h-3.1l1-6.9z" fill="black" stroke="black" stroke-width="2.4" stroke-linejoin="round"/></mask></defs>
  <g mask="url(#bolt-cut)">
    <rect x="1.2" y="5.8" width="19.8" height="12.4" rx="2.5" fill="$STROKE_COLOR" fill-opacity="0.18" stroke="$STROKE_COLOR" stroke-width="2.1"/>
    <path d="$CAP_PATH" fill="$STROKE_COLOR"/>
    <rect x="3.5" y="8.1" width="$WIDTH" height="7.8" rx="1.2" fill="$FILL_COLOR"/>
  </g>
  <path d="M12.4 5.0L8.2 12.1h3.1l-1 6.9 4.2-7.1h-3.1l1-6.9z" fill="#ffffff" stroke="#ffffff" stroke-width="0.9" stroke-linejoin="round"/>
</svg>
SVG
else
  cat << SVG > "$OUT"
<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none">
  <rect x="1.2" y="5.8" width="19.8" height="12.4" rx="2.5" fill="$STROKE_COLOR" fill-opacity="0.16" stroke="$STROKE_COLOR" stroke-width="2.1"/>
  <path d="$CAP_PATH" fill="$STROKE_COLOR"/>
  <rect x="3.5" y="8.1" width="$WIDTH" height="7.8" rx="1.2" fill="$FILL_COLOR"/>
</svg>
SVG
fi
echo "$OUT"
