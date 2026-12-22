#!/usr/bin/env python3
"""بوابة البالتة: كل لون في الشغل لازم يكون من البالتة المعتمدة.

Palette gate. Reads every colour-bearing source — `#RRGGBB`, `#RGB` and
`0xRRGGBB` alike — and can sample the rendered frames too.

    python3 palette_check.py [--tokens PATH] [--frames VIDEO] path [path ...]

Exit 0 when clean, 1 when a colour is off-palette or a sampled frame is
near-black / red-dominant.
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(os.path.dirname(HERE))
DEFAULT_TOKENS = os.path.join(SKILL, "assets", "brand-tokens.json")

TEXT_EXT = {".tsx", ".ts", ".jsx", ".js", ".mjs", ".cjs", ".css", ".scss",
            ".html", ".htm", ".svg", ".json", ".md", ".py", ".sh", ".txt"}
HEX = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b|0x[0-9a-fA-F]{6}\b")
SKIP_DIRS = {".git", "node_modules", "build", "out", "delivery", ".venv", "__pycache__"}


def norm(raw):
    h = raw.lower()
    if h.startswith("0x"):
        h = "#" + h[2:]
    if len(h) == 4:
        h = "#" + "".join(c * 2 for c in h[1:])
    return h.upper()


def allowed(tokens_path):
    with open(tokens_path, encoding="utf-8") as f:
        tok = json.load(f)
    hexes = {norm(v["hex"]) for v in tok["palette"].values() if isinstance(v, dict) and v.get("hex")}
    hexes |= {norm(h) for h in tok.get("allowed_neutrals", [])}
    return hexes, tok


def walk(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                for f in sorted(files):
                    if os.path.splitext(f)[1].lower() in TEXT_EXT:
                        yield os.path.join(root, f)
        elif os.path.isfile(p) and os.path.splitext(p)[1].lower() in TEXT_EXT:
            yield p


def scan(paths, ok):
    bad, seen = [], set()
    for f in walk(paths):
        try:
            text = open(f, encoding="utf-8", errors="replace").read()
        except OSError as e:
            bad.append({"file": f, "issue": "unreadable: %s" % e})
            continue
        for m in HEX.finditer(text):
            hx = norm(m.group(0))
            seen.add(hx)
            if hx not in ok:
                bad.append({"file": f, "issue": "off-palette %s" % hx})
    return bad, seen


def sample_frames(video, count=12, w=64, h=64):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", video], capture_output=True, text=True)
    try:
        dur = float(p.stdout.strip())
    except ValueError:
        return [{"error": "cannot read duration of %s" % video}]
    step = max(dur / (count + 1), 0.05)
    findings = []
    for i in range(count):
        t = round(step * (i + 1), 3)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", video,
                              "-frames:v", "1", "-vf", "scale=%d:%d" % (w, h),
                              "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
                             capture_output=True).stdout
        if len(raw) < w * h * 3:
            findings.append({"t": t, "error": "no frame decoded"})
            continue
        peak, red = 0, 0
        for j in range(0, w * h * 3, 3):
            r, g, b = raw[j], raw[j + 1], raw[j + 2]
            peak = max(peak, r, g, b)
            if r >= 120 and r >= g + 55 and r >= b + 55:
                red += 1
        if peak < 50:
            findings.append({"t": t, "near_black": True, "peak": peak})
        if red / float(w * h) > 0.02:
            findings.append({"t": t, "red_ratio": round(red / float(w * h), 3)})
    return findings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--tokens", default=DEFAULT_TOKENS)
    ap.add_argument("--frames", default=None)
    a = ap.parse_args()
    ok, tok = allowed(a.tokens)
    bad, seen = scan(a.paths, ok)
    frames = sample_frames(a.frames) if a.frames else []
    out = {"palette": sorted(ok), "found": sorted(seen), "off_palette": bad,
           "frame_findings": frames, "pass": not bad and not frames}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

