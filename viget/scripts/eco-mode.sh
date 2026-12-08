#!/bin/sh
CFG_DIR="$HOME/.config/spore"
FLAG="$CFG_DIR/eco_mode"
STATE="$CFG_DIR/eco_prev_state"
mkdir -p "$CFG_DIR"

fade_brightness() {
  TARGET="$1"
  BDIR=$(ls -d /sys/class/backlight/* 2>/dev/null | head -n 1)
  [ -z "$BDIR" ] || [ ! -f "$BDIR/brightness" ] && return
  python3 - "$BDIR/brightness" "$TARGET" << 'PY'
import sys, time, subprocess
path, target = sys.argv[1], int(sys.argv[2])
try: cur = int(open(path).read().strip())
except Exception: sys.exit(0)
if cur == target: sys.exit(0)
steps = 16
for i in range(1, steps + 1):
    val = int(round(cur + (target - cur) * (i / steps)))
    try: open(path, "w").write(str(val))
    except Exception:
        subprocess.run(["sudo", "-n", "sh", "-c", f"echo {val} > {path}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.015)
PY
}

apply_sys_power() {
  GOV="$1"; EPP="$2"; PROF="$3"; PPCTL="$4"
  command -v powerprofilesctl >/dev/null 2>&1 && powerprofilesctl set "$PPCTL" >/dev/null 2>&1
  for f in /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor; do
    [ -e "$f" ] && { echo "$GOV" > "$f" 2>/dev/null || sudo -n sh -c "echo $GOV > $f" 2>/dev/null; }
  done
  for f in /sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference; do
    [ -e "$f" ] && { echo "$EPP" > "$f" 2>/dev/null || sudo -n sh -c "echo $EPP > $f" 2>/dev/null; }
  done
  if [ -e /sys/firmware/acpi/platform_profile ]; then
    echo "$PROF" > /sys/firmware/acpi/platform_profile 2>/dev/null || sudo -n sh -c "echo $PROF > /sys/firmware/acpi/platform_profile" 2>/dev/null
  fi
}

if [ "$1" = "on" ]; then
  touch "$FLAG"
  BDIR=$(ls -d /sys/class/backlight/* 2>/dev/null | head -n 1)
  if [ -n "$BDIR" ] && [ -f "$BDIR/brightness" ] && [ -f "$BDIR/max_brightness" ]; then
    CUR=$(cat "$BDIR/brightness")
    MAX=$(cat "$BDIR/max_brightness")
    echo "$CUR" > "$STATE"
    NEW=$((MAX * 35 / 100))
    [ "$NEW" -lt 1 ] && NEW=1
    [ "$CUR" -gt "$NEW" ] && fade_brightness "$NEW"
  fi
  apply_sys_power "powersave" "power" "low-power" "power-saver"
else
  rm -f "$FLAG"
  if [ -f "$STATE" ]; then
    PREV=$(cat "$STATE")
    rm -f "$STATE"
    [ -n "$PREV" ] && fade_brightness "$PREV"
  fi
  apply_sys_power "schedutil" "balance_performance" "balanced" "balanced"
fi
