import os
import math
import wave
import struct

SOUNDS_DIR = "/opt/spore/clock/sounds"
SAMPLE_RATE = 44100


def _write_wav(path, samples):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for s in samples:
            val = max(-32767, min(32767, int(s * 32767)))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(frames)


def _tone(freq, dur, vol=0.35, overtones=(1.0, 0.35, 0.12)):
    n = int(SAMPLE_RATE * dur)
    attack = int(SAMPLE_RATE * 0.015)
    decay = int(SAMPLE_RATE * 0.12)
    out = []
    for i in range(n):
        env = 1.0
        if i < attack:
            env = i / max(1, attack)
        elif i > n - decay:
            env = max(0.0, (n - i) / max(1, decay))
        s = 0.0
        for idx, amp in enumerate(overtones, start=1):
            s += amp * math.sin(2.0 * math.pi * freq * idx * (i / SAMPLE_RATE))
        out.append(s * env * vol)
    return out


def _silence(dur):
    return [0.0] * int(SAMPLE_RATE * dur)


def ensure_default_sounds():
    os.makedirs(SOUNDS_DIR, exist_ok=True)

    radar_path = os.path.join(SOUNDS_DIR, "Radar.wav")
    if not os.path.exists(radar_path):
        notes = [880.0, 1174.66, 1318.51, 1760.0]
        seq = []
        for _ in range(3):
            for f in notes:
                seq.extend(_tone(f, 0.11, 0.32))
                seq.extend(_silence(0.03))
            seq.extend(_silence(0.35))
        _write_wav(radar_path, seq)

    chime_path = os.path.join(SOUNDS_DIR, "Chime.wav")
    if not os.path.exists(chime_path):
        seq = []
        for _ in range(2):
            seq.extend(_tone(523.25, 0.28, 0.35, (1.0, 0.4, 0.1)))
            seq.extend(_tone(659.25, 0.28, 0.35, (1.0, 0.4, 0.1)))
            seq.extend(_tone(783.99, 0.45, 0.38, (1.0, 0.4, 0.1)))
            seq.extend(_silence(0.45))
        _write_wav(chime_path, seq)

    pulse_path = os.path.join(SOUNDS_DIR, "Pulse.wav")
    if not os.path.exists(pulse_path):
        seq = []
        for _ in range(4):
            seq.extend(_tone(740.0, 0.09, 0.34, (1.0, 0.2)))
            seq.extend(_silence(0.07))
            seq.extend(_tone(740.0, 0.09, 0.34, (1.0, 0.2)))
            seq.extend(_silence(0.55))
        _write_wav(pulse_path, seq)


def list_sounds():
    ensure_default_sounds()
    res = []
    for fn in sorted(os.listdir(SOUNDS_DIR)):
        if fn.lower().endswith((".wav", ".ogg", ".mp3", ".flac")):
            res.append((os.path.splitext(fn)[0], os.path.join(SOUNDS_DIR, fn)))
    return res
