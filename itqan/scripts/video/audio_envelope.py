#!/usr/bin/env python3
"""مغلف الصوت لكل فريم — عشان النبض يتحرك مع الكلام فعلًا.

Measure the voice-over once, and write one amplitude value per video frame.
The composition reads this file and drives the octagon pulse from it, so the
pulse follows the voice instead of a fixed sine curve.

    python3 audio_envelope.py --voice vo/voiceover.wav --fps 25 \
        --out remotion/src/audio-envelope.json
"""
import argparse
import json
import os
import subprocess
import sys


def read_samples(path, sr=16000):
    """Decode to mono float samples with ffmpeg (no extra libraries needed)."""
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr),
                        "-f", "f32le", "-"], capture_output=True)
    if p.returncode != 0:
        raise SystemExit("cannot decode %s: %s" % (path, p.stderr.decode("utf-8", "replace")[:200]))
    import array
    a = array.array("f")
    a.frombytes(p.stdout)
    return a, sr


def envelope(samples, sr, fps, smooth=2):
    per = max(1, int(round(sr / float(fps))))
    out = []
    for i in range(0, len(samples), per):
        chunk = samples[i:i + per]
        if not chunk:
            break
        # RMS is the loudness the eye reads as "speaking"
        s = 0.0
        for v in chunk:
            s += v * v
        out.append((s / len(chunk)) ** 0.5)
    peak = max(out) if out else 0.0
    if peak <= 0:
        return [0.0 for _ in out]
    out = [min(1.0, v / peak) for v in out]
    # light smoothing so the mark breathes instead of jittering
    for _ in range(smooth):
        out = [(out[max(0, i - 1)] + out[i] + out[min(len(out) - 1, i + 1)]) / 3.0
               for i in range(len(out))]
    return [round(v, 4) for v in out]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", required=True)
    ap.add_argument("--fps", type=int, default=25)
    ap.add_argument("--out", required=True)
    ap.add_argument("--floor", type=float, default=0.06,
                    help="أقل قيمة للنبض في السكات (عشان المارك ميبقاش ميت)")
    a = ap.parse_args()
    if not os.path.isfile(a.voice):
        print("missing voice file: %s" % a.voice, file=sys.stderr)
        return 2
    samples, sr = read_samples(a.voice)
    env = envelope(samples, sr, a.fps)
    if not env:
        print("voice file has no audio", file=sys.stderr)
        return 2
    data = {"fps": a.fps, "frames": len(env), "floor": a.floor, "values": env}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    print(json.dumps({"frames": len(env), "peak_frames": sum(1 for v in env if v > 0.5),
                      "silent_frames": sum(1 for v in env if v < 0.05), "out": a.out},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

