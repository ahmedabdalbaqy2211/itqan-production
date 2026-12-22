#!/usr/bin/env python3
"""بناء التايم لاين من خريطة الصوت المقيسة.

Turn a measured voice-over map into the timeline the composition renders.

    python3 build_props.py --project project.json --tmap vo-tmap.json --out timeline.json \
        [--height 1920] [--text-ratio 0.04]

Every shot carries the **full sentence** as its caption (the caption is not a
word-by-word karaoke line). A sentence marked as a technical claim without a
source stops the build, on-screen punctuation is stripped, a word that falls on
a shot boundary is carried into the next shot, and the build fails if any word
would be lost.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from text_layout import layout, LayoutError  # noqa: E402

ON_SCREEN_BANNED = re.compile(r"[:\u061b\u061f]")


def sanitize(text):
    return ON_SCREEN_BANNED.sub(" ", text).replace("  ", " ").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--tmap", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fps", type=int, default=None)
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--text-ratio", type=float, default=0.04)
    ap.add_argument("--end-card-seconds", type=float, default=None)
    a = ap.parse_args()

    project = json.load(open(a.project, encoding="utf-8"))
    tmap = json.load(open(a.tmap, encoding="utf-8"))
    FPS = a.fps or int(project.get("fps", 25))
    HOOK = float(project.get("hook_seconds", 0.0))
    TAIL = float(project.get("tail_seconds", 0.0))
    floor = int(round(a.height * a.text_ratio))

    unsourced = []
    for s in project.get("sentences", []):
        s["text"] = sanitize(s["text"])
        s["words"] = [sanitize(w) for w in s.get("words", [])]
        if s.get("claim") and not (s.get("source") or "").strip():
            unsourced.append(s["text"])
    if unsourced:
        print("UNSOURCED CLAIM(S) — add a source or drop the claim:", file=sys.stderr)
        for t in unsourced:
            print("  - " + t, file=sys.stderr)
        return 4

    sent = []
    for s in project.get("sentences", []):
        first, last = s["segments"]
        t0 = HOOK + tmap[first]["t"]
        t1 = HOOK + tmap[last]["t"] + tmap[last]["dur"]
        sent.append({"t0": t0, "t1": t1, "text": s["text"], "words": s["words"]})

    shots = []
    for spec in project.get("shots", []):
        si = spec.get("sentence")
        caption = ""
        if si is None:
            t0, t1 = 0.0, HOOK
            words = []
        else:
            s = sent[si]
            caption = s["text"]
            span = s["t1"] - s["t0"]
            t0 = s["t0"] + float(spec.get("from", 0.0)) * span
            t1 = s["t0"] + float(spec.get("to", 1.0)) * span
            ws = s["words"]
            total = sum(len(w) + 2 for w in ws) or 1
            acc, words = 0.0, []
            for w in ws:
                at = s["t0"] + (acc / total) * span
                acc += len(w) + 2
                if t0 - 0.001 <= at < t1 - 0.001:
                    words.append({"text": w, "at": round(at * FPS), "line": 0})
        shots.append({"img": spec["img"], "from": round(t0 * FPS), "to": round(t1 * FPS),
                      "z": spec.get("z", [1.0, 1.1]), "x": spec.get("xy", [0, 0])[0],
                      "y": spec.get("xy", [0, 0])[1], "eyebrow": spec.get("eyebrow", ""),
                      "subject": spec.get("subject", ""), "caption": caption,
                      "words": words, "_sentence": si})

    # carry a word that fell on a boundary into the shot that follows it
    for i in range(len(shots) - 1):
        nxt = shots[i + 1]
        if nxt["_sentence"] is None:
            continue
        s = sent[nxt["_sentence"]]
        span = s["t1"] - s["t0"]
        total = sum(len(w) + 2 for w in s["words"]) or 1
        acc = 0.0
        for w in s["words"]:
            at = round((s["t0"] + (acc / total) * span) * FPS)
            acc += len(w) + 2
            if abs(at - nxt["from"]) <= 1 and not any(x["text"] == w for x in nxt["words"]):
                nxt["words"].insert(0, {"text": w, "at": nxt["from"], "line": 0})

    for si, s in enumerate(sent):
        placed = [w["text"] for sh in shots if sh["_sentence"] == si for w in sh["words"]]
        missing = [w for w in s["words"] if placed.count(w) < s["words"].count(w)]
        if missing:
            print("WORD(S) LOST in sentence %d: %r" % (si, missing), file=sys.stderr)
            return 5

    prev_to = 0
    for sh in shots:
        sh["from"] = prev_to
        prev_to = sh["to"]
    for sh in shots:
        if sh["words"]:
            try:
                layout(sh["words"], floor=floor)
            except LayoutError as e:
                print("LAYOUT FAIL on %s: %s" % (sh["img"], e), file=sys.stderr)
                return 6
    total = shots[-1]["to"] if shots else 0
    total = round((sent[-1]["t1"] + TAIL) * FPS) if sent else total
    shots[-1]["to"] = total
    for sh in shots:
        sh.pop("_sentence", None)

    out = {"fps": FPS, "totalFrames": total, "shots": shots}
    if a.end_card_seconds is not None:
        out["end_card_seconds"] = a.end_card_seconds
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({"out": a.out, "fps": FPS, "totalFrames": total,
                      "seconds": round(total / FPS, 2), "shots": len(shots),
                      "min_text_px": floor}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

