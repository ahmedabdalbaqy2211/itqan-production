#!/usr/bin/env python3
"""بوابة النسبة الذهبية ١.٦١٨.

Every layout number in the config must come from the ratio and the frame size.
A config that drifts from the derivation fails here, before anything renders.

    python3 golden_check.py <config.json>
"""
import argparse
import json
import os
import sys

R = 1.618
TOL = 1  # بكسل


def derive(w, h):
    panel = round(h / (R ** 3))
    font = round(panel / (R ** 3))
    return {
        "caption_panel_px": panel,
        "caption_font_px": font,
        "label_font_px": round(font / R),
        "safe_margin_px": round(w / (R ** 4)),
        "mark_px": min(240, round(w / (R ** 3))),
        "gradient_px": panel,
    }


def check(cfg):
    errors, notes = [], []
    render = cfg.get("render", {})
    w, h = int(render.get("width", 0)), int(render.get("height", 0))
    if not w or not h:
        return ["config has no render.width/height"], notes
    ratio = cfg.get("golden_ratio")
    if not isinstance(ratio, (int, float)) or abs(float(ratio) - R) > 0.001:
        errors.append("golden_ratio لازم يكون %.3f، الموجود %r" % (R, ratio))
    layout = cfg.get("layout") or {}
    want = derive(w, h)
    for key, value in want.items():
        got = layout.get(key)
        if got is None:
            errors.append("layout.%s ناقص (المطلوب %d)" % (key, value))
        elif abs(int(got) - value) > TOL:
            errors.append("layout.%s = %s، والقاعدة بتقول %d (H=%d, W=%d)" % (key, got, value, h, w))
    floor = (cfg.get("gates") or {}).get("text_min_ratio_h")
    if floor and layout.get("caption_font_px"):
        if layout["caption_font_px"] < float(floor) * h:
            errors.append("caption_font_px أصغر من حد النص %.0f%% من الارتفاع" % (float(floor) * 100))
    notes.append("R=%.3f · W×H=%d×%d · panel=%d · font=%d (%.2f%% من الارتفاع) · margin=%d · mark=%d"
                 % (R, w, h, want["caption_panel_px"], want["caption_font_px"],
                    100.0 * want["caption_font_px"] / h, want["safe_margin_px"], want["mark_px"]))
    return errors, notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding="utf-8"))
    errors, notes = check(cfg)
    out = {"pass": not errors, "errors": errors, "measured": notes}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())

