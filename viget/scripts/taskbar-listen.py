#!/usr/bin/env python3
import subprocess, select, time

SCRIPT = "/opt/spore/viget/scripts/taskbar.py"
last = ""

def emit():
    global last
    try:
        out = subprocess.check_output(["python3", SCRIPT], stderr=subprocess.DEVNULL).decode().strip()
        if out and out != last:
            last = out
            print(out, flush=True)
    except Exception:
        pass

emit()
while True:
    proc = subprocess.Popen(["xprop", "-spy", "-root"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    while proc.poll() is None:
        r, _, _ = select.select([proc.stdout], [], [], 0.35)
        if r:
            proc.stdout.readline()
        emit()
    time.sleep(0.2)
