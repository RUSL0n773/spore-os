#!/bin/sh
OUT="/tmp/spore-ram.svg"
NS=$(printf 'http://%s.%s/%s/%s' "www" "w3.org" "2000" "svg")
PCT=$(awk '/MemTotal/ {t=$2} /MemAvailable/ {a=$2} END {if(t>0) printf "%d", (t-a)*100/t; else print 40}' /proc/meminfo 2>/dev/null)

if [ "$PCT" -le 20 ]; then
  LVL=1; COL="#38bdf8"
elif [ "$PCT" -le 40 ]; then
  LVL=2; COL="#30d158"
elif [ "$PCT" -le 60 ]; then
  LVL=3; COL="#facc15"
elif [ "$PCT" -le 80 ]; then
  LVL=4; COL="#f59e0b"
else
  LVL=5; COL="#ff453a"
fi

c1="#eef2f0"; o1="0.16"
c2="#eef2f0"; o2="0.16"
c3="#eef2f0"; o3="0.16"
c4="#eef2f0"; o4="0.16"
c5="#eef2f0"; o5="0.16"

[ "$LVL" -ge 1 ] && c1="$COL" && o1="1"
[ "$LVL" -ge 2 ] && c2="$COL" && o2="1"
[ "$LVL" -ge 3 ] && c3="$COL" && o3="1"
[ "$LVL" -ge 4 ] && c4="$COL" && o4="1"
[ "$LVL" -ge 5 ] && c5="$COL" && o5="1"

cat << SVG > "$OUT"
<svg xmlns="$NS" width="24" height="24" viewBox="0 0.5 24 24" fill="none">
  <rect x="6.4" y="1.2" width="11.2" height="19.6" rx="2.6" fill="#eef2f0" fill-opacity="0.14" stroke="#eef2f0" stroke-width="2.1"/>
  <rect x="8.8" y="16.1" width="6.4" height="2.3" rx="0.8" fill="$c1" fill-opacity="$o1"/>
  <rect x="8.8" y="13.0" width="6.4" height="2.3" rx="0.8" fill="$c2" fill-opacity="$o2"/>
  <rect x="8.8" y="9.8" width="6.4" height="2.3" rx="0.8" fill="$c3" fill-opacity="$o3"/>
  <rect x="8.8" y="6.6" width="6.4" height="2.3" rx="0.8" fill="$c4" fill-opacity="$o4"/>
  <rect x="8.8" y="3.5" width="6.4" height="2.3" rx="0.8" fill="$c5" fill-opacity="$o5"/>
</svg>
SVG
echo "$OUT"
