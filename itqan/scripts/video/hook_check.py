#!/usr/bin/env python3
"""hook_check.py — قياس أول ثانيتين من أي فيديو.

عتبة التجميد بتتقرا من إعداد المشروع (gates.freeze_noise) عشان تبقى نفس عتبة البوابات.

الاستخدام:
    python3 scripts/video/hook_check.py <video> [<video> ...] [--window 2.0] [--freeze-noise 0.001]

بيقيس على أول نافذة (افتراضي ٢ ثانية) وبعدين على الفيديو كله:
  1) أطول فترة فريمات متجمدة (freezedetect) — «لقطة ثابتة»
  2) متوسط حركة البكسل بين كل ٠٫١ ثانية — «مفيش حركة»
  3) أول قطع (cut) في الفيديو — «أول لقطة طولت قد إيه»
  4) أول صوت بعد صمت — «هوا فاضي في الأول»

الحكم الآلي بيقول «ساكن» أو «متحرك» بس. إن الفتحة دي حيطة أو مقدمة
أو لقطة مش أقوى لقطة: ده حكم بصري، مش آلي — لازم حد يبص على الفريم الأول.

الخروج: 0 لو الفيديو عدّى (متحرك)، 1 لو اتوقف (ساكن).
"""
import subprocess
import sys
import json
import re

W, H = 108, 192
FPS = 10
FROZEN_MAX = 0.40      # أطول تجميد مسموح جوه النافذة (ثانية)
MOTION_MIN = 1.5       # أقل متوسط حركة مسموح جوه النافذة (0-255)
CUT_DIFF = 8.0         # فرق البكسل اللي بيتحسب قطع


def probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-show_entries", "stream=width,height,codec_type",
         "-of", "json", path],
        capture_output=True, text=True).stdout
    d = json.loads(out or "{}")
    dur = float(d.get("format", {}).get("duration", 0) or 0)
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    has_audio = any(s.get("codec_type") == "audio" for s in d.get("streams", []))
    return dur, v.get("width"), v.get("height"), has_audio


def diffs(path, max_s=20.0):
    p = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-t", str(max_s), "-vf",
         "fps=%d,scale=%d:%d,format=gray" % (FPS, W, H), "-f", "rawvideo", "-"],
        capture_output=True)
    d = p.stdout
    n = W * H
    frames = [d[i:i + n] for i in range(0, len(d) - n + 1, n)]
    out = []
    for i in range(1, len(frames)):
        out.append(sum(abs(a - b) for a, b in zip(frames[i], frames[i - 1])) / n)
    return out


def frozen(path, noise="0.001"):
    p = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vf",
         "freezedetect=n=%s:d=0.12" % noise, "-map", "0:v", "-f", "null", "-"],
        capture_output=True, text=True)
    spans = []
    start = None
    for line in p.stderr.splitlines():
        if "freeze_start" in line:
            start = float(line.rsplit(":", 1)[1])
        elif "freeze_end" in line and start is not None:
            spans.append((start, float(line.rsplit(":", 1)[1])))
            start = None
    return spans


def first_sound(path, limit=3.0):
    p = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-t", str(limit),
         "-af", "silencedetect=n=-35dB:d=0.15", "-f", "null", "-"],
        capture_output=True, text=True)
    txt = p.stderr
    starts = [float(m) for m in re.findall(r"silence_start: ([\d.]+)", txt)]
    ends = [float(m) for m in re.findall(r"silence_end: ([\d.]+)", txt)]
    if not starts or starts[0] > 0.001:
        return 0.0
    return ends[0] if ends else None


def check(path, window=2.0, noise="0.001"):
    dur, w, h, has_audio = probe(path)
    d = diffs(path)
    win = d[:int(window * FPS)]
    motion = sum(win) / len(win) if win else 0.0
    cut = next((i / FPS for i, v in enumerate(d) if v > CUT_DIFF), None)
    fr = [s for s in frozen(path, noise) if s[0] < window]
    longest = max([e - s for s, e in fr], default=0.0)
    sound = first_sound(path) if has_audio else None
    static = (longest >= FROZEN_MAX) or (motion < MOTION_MIN)
    return {
        "file": path,
        "duration_s": round(dur, 2),
        "size": "%sx%s" % (w, h),
        "window_s": window,
        "motion_avg": round(motion, 2),
        "frozen_longest_s": round(longest, 2),
        "first_cut_s": None if cut is None else round(cut, 2),
        "first_sound_s": sound,
        "verdict": "ساكن (مرفوض)" if static else "متحرك (مقبول آليًا)",
        "note": "الثبات محسوب؛ «حيطة/مقدمة» حكم بصري على الفريم الأول",
        "pass": not static,
    }


def main():
    args = [a for a in sys.argv[1:]]
    window = 2.0
    noise = "0.001"
    if "--window" in args:
        i = args.index("--window")
        window = float(args[i + 1])
        del args[i:i + 2]
    if "--freeze-noise" in args:
        i = args.index("--freeze-noise")
        noise = str(args[i + 1])
        del args[i:i + 2]
    if not args:
        print(__doc__)
        return 2
    rows = [check(a, window, noise) for a in args]
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))
    return 0 if all(r["pass"] for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())


