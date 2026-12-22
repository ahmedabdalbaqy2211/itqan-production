#!/usr/bin/env python3
"""Distribute a line of on-screen words over at most N lines at the largest size.

    python3 text_layout.py words.json [--max-lines N] > layout.json

words.json = [{"text": "..."}, ...]; every word gains `line` and `size`.

The fit is computed, never eyeballed. When no size inside the allowed range can
meet the line cap, the script stops with a non-zero exit code instead of
shipping a layout that breaks the cap.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build as B  # noqa: E402

F = 0.50
MARGIN = 24
MAXW = 900
CAP = 104
FLOOR = 60


def est(line, size):
    return sum(len(w["text"]) * F * size for w in line) + MARGIN * (len(line) - 1)


def wrap(words, size):
    lines = [[]]
    for w in words:
        if lines[-1] and est(lines[-1] + [w], size) > MAXW:
            lines.append([w])
        else:
            lines[-1].append(w)
    return lines


def target_lines(words, max_lines=None):
    if max_lines:
        return max_lines
    return 2 if sum(len(w["text"]) + 1 for w in words) <= 22 else 3


def layout(words, max_lines=None, cap=CAP, floor=FLOOR):
    """Return (lines, size). Raises LayoutError when the cap cannot be met."""
    if not words:
        return [], cap
    target = target_lines(words, max_lines)
    for cand in range(cap, floor - 1, -2):
        lines = wrap(words, cand)
        if len(lines) <= target and all(est(l, cand) <= MAXW for l in lines):
            for i, ln in enumerate(lines):
                for w in ln:
                    w["line"] = i
                    w["size"] = cand
            return lines, cand
    lines = wrap(words, floor)
    raise LayoutError(
        "no font size in %d..%d fits %d word(s) in %d line(s); smallest attempt used %d line(s): %r"
        % (floor, cap, len(words), target, len(lines), [w["text"] for w in words]))


class LayoutError(ValueError):
    pass


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    max_lines, floor = None, FLOOR
    if "--max-lines" in args:
        i = args.index("--max-lines")
        max_lines = int(args[i + 1])
        del args[i:i + 2]
    if "--height" in args:
        i = args.index("--height")
        height = float(args[i + 1])
        del args[i:i + 2]
        ratio = 0.04
        if "--ratio" in args:
            j = args.index("--ratio")
            ratio = float(args[j + 1])
            del args[j:j + 2]
        floor = int(round(height * ratio))
    words = json.load(open(args[0], encoding="utf-8"))
    try:
        lines, size = layout(words, max_lines, floor=floor)
    except LayoutError as e:
        print("LAYOUT FAIL: %s" % e, file=sys.stderr)
        return 3
    print(json.dumps({"size": size, "lines": [[w["text"] for w in l] for l in lines],
                      "words": words}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

