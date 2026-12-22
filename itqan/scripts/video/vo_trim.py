#!/usr/bin/env python3
"""Trim silence out of a voice-over and return the time map of what survived.

    python3 vo_trim.py in.wav out.wav out.json [--gap 0.18] [--pad 0.22,0.16,0.12]

Silence is measured with silencedetect (n=-35dB, d=--gap), removed, then rebuilt
as shorter gaps (pad) chosen by the length of the original gap: >=2s -> pad[0],
>=0.35s -> pad[1], otherwise pad[2].

out.json = [{"orig":[start,end],"t":new_start,"dur":length}, ...]

A silence that runs to the end of the file has no `silence_end` line. It is
handled explicitly so the tail is never written back as if it were speech.
"""
import json
import re
import subprocess
import sys
import wave

import numpy as np

SR = 48000


def silence_spans(stderr, dur, gap):
    starts = [float(v) for v in re.findall(r"silence_start: ([\d.]+)", stderr)]
    ends = [float(v) for v in re.findall(r"silence_end: ([\d.]+)", stderr)]
    spans = list(zip(starts, ends))
    if len(starts) > len(ends):
        # trailing silence with no end marker: it runs to EOF
        spans.append((starts[-1], dur))
    return spans


def main():
    a = sys.argv[1:]
    if len(a) < 3:
        print(__doc__)
        raise SystemExit(2)
    src, dst, mapout = a[0], a[1], a[2]
    gap = float(a[a.index("--gap") + 1]) if "--gap" in a else 0.18
    pads = [0.22, 0.16, 0.12]
    if "--pad" in a:
        pads = [float(x) for x in a[a.index("--pad") + 1].split(",")]

    o = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"],
                       capture_output=True).stdout
    x = np.frombuffer(o, dtype=np.float32).astype(np.float32)
    dur = len(x) / SR
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", src,
                        "-af", "silencedetect=n=-35dB:d=%s" % gap, "-f", "null", "-"],
                       capture_output=True, text=True).stderr

    segs, cur = [], 0.0
    for s, e in silence_spans(p, dur, gap):
        if s - cur > 0.02:
            segs.append((cur, s))
        cur = e
    if dur - cur > 0.02:
        segs.append((cur, dur))

    out, tmap, t, prev = [], [], 0.0, None
    for s, e in segs:
        if prev is not None:
            g = pads[0] if (s - prev) >= 2.0 else (pads[1] if (s - prev) >= 0.35 else pads[2])
            out.append(np.zeros(int(g * SR), dtype=np.float32))
            t += g
        tmap.append({"orig": [round(s, 3), round(e, 3)], "t": round(t, 3), "dur": round(e - s, 3)})
        out.append(x[int(s * SR):int(e * SR)])
        t += e - s
        prev = e

    new = np.concatenate(out) if out else np.zeros(0, dtype=np.float32)
    w = wave.open(dst, "wb")
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(new, -1, 1) * 32767).astype(np.int16).tobytes())
    w.close()
    json.dump(tmap, open(mapout, "w"), indent=1)
    print(json.dumps({"src": src, "out": dst, "dur_in": round(dur, 3),
                      "dur_out": round(len(new) / SR, 3), "segments": len(tmap),
                      "silence_removed": round(dur - len(new) / SR, 3)}, ensure_ascii=False))


if __name__ == "__main__":
    main()

