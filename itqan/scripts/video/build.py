#!/usr/bin/env python3
"""هندسة اللوحة والخطوط المشتركة — shared geometry and typography helpers.

Deliberately dependency-light: the bundled font is measured through Pillow when
Pillow is installed, otherwise a deterministic width estimate is used, so the
layout maths stay unit-testable on a machine with no rendering stack.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(os.path.dirname(HERE))
FONTS = os.path.join(SKILL, "assets", "fonts")
PRIMARY_FONT = os.path.join(FONTS, "NotoKufiArabic-Bold.ttf")
FALLBACK_FONT = os.path.join(FONTS, "NotoSansArabic-Bold.ttf")

INK = (27, 43, 75)       # navy   #1B2B4B  -> all text
GOLD = (190, 149, 54)    # gold   #BE9536  -> logo, rules, single accent
IVORY = (244, 236, 218)  # ivory  #F4ECDA  -> background

SAFE_RATIO = 0.83


def font_path(preferred=None):
    """Return the first font file that exists, primary family first."""
    for p in [preferred, PRIMARY_FONT, FALLBACK_FONT]:
        if p and os.path.isfile(p):
            return p
    return None


def panel_geom(W, H, style=None):
    """Geometry of the text panel inside the safe area.

    Returns the left/right edge of the text box, the top of the headline, and
    the headline / kicker sizes. `style` may override any of them.
    """
    style = style or {}
    margin = int(round(W * (1.0 - SAFE_RATIO) / 2.0))
    box_l, box_r = margin, W - margin
    tsize = int(style.get("tsize") or round(H * 0.052))
    ksize = int(style.get("ksize") or round(H * 0.024))
    head_top = int(round(H * float(style.get("head_top_ratio", 0.30))))
    return {"box_l": box_l, "box_r": box_r, "head_top": head_top,
            "tsize": tsize, "ksize": ksize}


def text_width(text, fpath=None, size=72):
    """Width of one line in px. Uses real font metrics when available."""
    fpath = font_path(fpath)
    if fpath:
        try:
            from PIL import ImageFont
            return ImageFont.truetype(fpath, int(size)).getlength(text)
        except Exception:
            pass
    return len(text) * 0.50 * size


def wrap_lines(text, fpath=None, size=72, max_width=None, W=None):
    """Greedy word wrap. A single word wider than the box stays on its own line."""
    if max_width is None:
        max_width = (W or 1080) * SAFE_RATIO
    lines, cur = [], ""
    for word in str(text).split():
        cand = (cur + " " + word).strip()
        if cur and text_width(cand, fpath, size) > max_width:
            lines.append(cur)
            cur = word
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines
