#!/usr/bin/env python3
"""فحص النبرة: مدى طبيعي، وممنوع قفزة مفاجئة.

Ahmed's rule: the voice may rise and fall naturally, but a sudden jump (going
from a normal tone into a completely different one) is forbidden. So this
measures the **rate of change** between consecutive segments, not the absolute
range.

    python3 tone_check.py vo/voiceover.wav --config remotion/config.json
"""
import argparse
import array
import json
import subprocess
import sys

SR = 8000
SEG = 0.40          # ثانية لكل مقطع
MIN_RMS = 0.01      # المقاطع الساكتة مش بتتحسب
MIN_HZ, MAX_HZ = 70, 500


def samples(path):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR),
                        "-f", "f32le", "-"], capture_output=True)
    if p.returncode != 0:
        raise SystemExit("cannot decode %s" % path)
    a = array.array("f")
    a.frombytes(p.stdout)
    return a


def pitch(buf, sr=SR):
    """Autocorrelation F0 for one window."""
    n = len(buf)
    if n < 256:
        return None
    mean = sum(buf) / n
    x = [v - mean for v in buf]
    energy = sum(v * v for v in x)
    if energy <= 0:
        return None
    lo, hi = int(sr / MAX_HZ), int(sr / MIN_HZ)
    best, best_lag = 0.0, None
    for lag in range(lo, min(hi, n - 1)):
        s = 0.0
        for i in range(n - lag):
            s += x[i] * x[i + lag]
        if s > best:
            best, best_lag = s, lag
    if not best_lag:
        return None
    return sr / float(best_lag)


def semitones(a, b):
    import math
    return 12.0 * math.log(b / a, 2)


def analyse(path, seg=SEG, max_jump=7.0):
    a = samples(path)
    step = int(seg * SR)
    f0 = []
    for i in range(0, len(a) - step + 1, step):
        buf = a[i:i + step]
        rms = (sum(v * v for v in buf) / len(buf)) ** 0.5
        if rms < MIN_RMS:
            continue
        p = pitch(buf)
        if p and MIN_HZ <= p <= MAX_HZ:
            f0.append(round(p, 1))
    if len(f0) < 2:
        return {"ok": False, "error": "مفيش كلام كافي لقياس النبرة", "segments": len(f0)}
    jumps = [round(abs(semitones(f0[i - 1], f0[i])), 2) for i in range(1, len(f0))]
    worst = max(jumps)
    return {"ok": worst <= max_jump, "segments": len(f0), "f0_hz": f0,
            "max_jump_semitones": worst, "max_allowed": max_jump,
            "median_jump": sorted(jumps)[len(jumps) // 2],
            "verdict": "طبيعي" if worst <= max_jump else "قفزة مفاجئة في النبرة"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("voice")
    ap.add_argument("--config", default=None)
    ap.add_argument("--max-jump", type=float, default=None)
    a = ap.parse_args()
    limit = a.max_jump
    if limit is None and a.config:
        cfg = json.load(open(a.config, encoding="utf-8"))
        limit = float((cfg.get("audio") or {}).get("tone_max_jump_semitones", 7))
    r = analyse(a.voice, max_jump=limit if limit is not None else 7.0)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())

