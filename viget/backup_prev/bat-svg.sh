#!/bin/sh

BAT_DIR=$(ls -d /sys/class/power_supply/BAT* 2>/dev/null | head -n 1)
OUT="/tmp/spore-bat.svg"

if [ -z "$BAT_DIR" ]; then
  # Если это ПК без батареи — рисуем полный белый значок
  CAP=100
  STATUS="Full"
else
  CAP=$(cat "$BAT_DIR/capacity" 2>/dev/null || echo 100)
  STATUS=$(cat "$BAT_DIR/status" 2>/dev/null || echo "Discharging")
fi

# Рассчитываем точную ширину прогресс-бара (максимум 18.0 внутри твоей рамки)
WIDTH=$(awk -v c="$CAP" 'BEGIN {printf "%.2f", (c / 100.0) * 18.0}')

# Определяем цвета по твоим условиям
if [ "$STATUS" = "Charging" ]; then
  STROKE_COLOR="#eef2f0"
  FILL_COLOR="#52e098"
  IS_CHARGING=1
elif [ "$CAP" -le 20 ]; then
  STROKE_COLOR="#ef4444"
  FILL_COLOR="#ef4444"
  IS_CHARGING=0
else
  STROKE_COLOR="#eef2f0"
  FILL_COLOR="#eef2f0"
  IS_CHARGING=0
fi

if [ "$IS_CHARGING" -eq 1 ]; then
  cat << SVG > "$OUT"
<svg xmlns="http://www.w3.org/2000/svg" width="18" height="16" viewBox="0 0 24 24" fill="none">
  <defs>
    <mask id="bolt-gap">
      <rect x="0" y="0" width="24" height="24" fill="white"/>
      <path d="M13.6 4.2L8.4 11.8h3.8l-1.4 8 5.2-7.6h-3.8l1.4-8z"
            fill="black" stroke="black" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>
    </mask>
  </defs>
  <g mask="url(#bolt-gap)">
    <rect x="3.2" y="6" width="18.5" height="11" rx="0.5" stroke="$STROKE_COLOR" stroke-width="1.8"/>
    <rect x="3.5" y="6.2" width="$WIDTH" height="10.6" fill="$FILL_COLOR"/>
  </g>
  <path d="M22 9h1a1 1 0 0 1 1 1v3a1 1 0 0 1-1 1h-1v-5z" fill="$STROKE_COLOR"/>
  <path d="M13.6 4.2L8.4 11.8h3.8l-1.4 8 5.2-7.6h-3.8l1.4-8z"
        fill="$STROKE_COLOR" stroke="$STROKE_COLOR" stroke-width="0.6" stroke-linejoin="round" stroke-linecap="round"/>
</svg>
SVG
else
  cat << SVG > "$OUT"
<svg xmlns="http://www.w3.org/2000/svg" width="18" height="16" viewBox="0 0 24 24" fill="none">
  <rect x="3.2" y="6" width="18.5" height="11" rx="0.5" stroke="$STROKE_COLOR" stroke-width="1.8"/>
  <path d="M22 9h1a1 1 0 0 1 1 1v3a1 1 0 0 1-1 1h-1v-5z" fill="$STROKE_COLOR"/>
  <rect x="3.5" y="6.2" width="$WIDTH" height="10.6" fill="$FILL_COLOR"/>
</svg>
SVG
fi

echo "$OUT"
