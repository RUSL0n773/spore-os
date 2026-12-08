#!/bin/sh

OUT="/tmp/spore-ram.svg"
FULL_NS="http://www."
FULL_NS="${FULL_NS}w3.org/2000/svg"

PCT=$(free -m | awk '/Mem:/ {printf "%d", ($3 / $2) * 100}')
[ -z "$PCT" ] && PCT=10

if [ "$PCT" -le 15 ]; then
  COLOR="#38bdf8"   # 0-15%: Синий
elif [ "$PCT" -le 35 ]; then
  COLOR="#52e098"   # 16-35%: Зелёный
elif [ "$PCT" -le 55 ]; then
  COLOR="#facc15"   # 36-55%: Жёлтый
elif [ "$PCT" -le 79 ]; then
  COLOR="#fb923c"   # 56-79%: Оранжевый
else
  COLOR="#ef4444"   # 80-100%: Красный
fi

H=$(awk -v p="$PCT" 'BEGIN {h = (p / 100.0) * 16.6; if (h < 1.8) h = 1.8; printf "%.2f", h}')
Y=$(awk -v h="$H" 'BEGIN {printf "%.2f", 20.3 - h}')

cat << SVG > "$OUT"
<svg xmlns="$FULL_NS" width="12" height="18" viewBox="0 0 16 24" fill="none">
  <rect x="4.5" y="3" width="7" height="18" rx="1.2" stroke="#eef2f0" stroke-width="1.5"/>
  <rect x="5.2" y="$Y" width="5.6" height="$H" fill="$COLOR"/>
</svg>
SVG

echo "$OUT"
