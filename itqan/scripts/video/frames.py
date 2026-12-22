#!/usr/bin/env python3
"""قياس الفريمات الناتجة نفسها — مش أرقام من التايم لاين.

The gates used to read numbers out of the timeline while the renderer never drew
them (words, end card). This module measures the delivered pixels instead:
freeze share, caption text height, end-card length, gold-as-text and banned
colours. Everything here reads the actual file.
"""
import json
import subprocess

SAMPLE_FPS = 10
SMALL_W, SMALL_H = 270, 480


def _raw(path, w=SMALL_W, h=SMALL_H, fps=SAMPLE_FPS):
    """Yield frames as bytes (rgb24) at a small size, plus fps used."""
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf",
                        "fps=%d,scale=%d:%d" % (fps, w, h), "-f", "rawvideo",
                        "-pix_fmt", "rgb24", "-"], capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode("utf-8", "replace")[:300])
    step = w * h * 3
    data = p.stdout
    for i in range(0, len(data) - step + 1, step):
        yield data[i:i + step]


def _lum(px):
    return (px[0] * 299 + px[1] * 587 + px[2] * 114) // 1000


def analyse(path, caption_band_ratio=0.25, gold=(190, 140, 40), gold_tol=45):
    """One pass over the sampled frames; returns every pixel fact the gates need."""
    w, h = SMALL_W, SMALL_H
    band_top = int(h * (1.0 - caption_band_ratio))
    prev = None
    frozen = 0
    frames = 0
    text_rows_max = 0
    gold_in_band = 0
    red = black = 0
    tail_still = 0
    tail_active = False
    corner_ink = 0.0
    h_bars = 0
    hero_blocks_max = 0
    for buf in _raw(path):
        frames += 1
        gray = [_lum(buf[i:i + 3]) for i in range(0, len(buf), 3)]
        if prev is not None:
            diff = sum(abs(a - b) for a, b in zip(gray, prev)) / float(len(gray))
            still = diff < 1.0
            if still:
                frozen += 1
            # trailing still run (end card) counted backwards later
            if still and not tail_active:
                tail_still += 1
            elif not still:
                tail_still = 0
                tail_active = False
        prev = gray
        # caption band ink rows
        rows = 0
        run = best = 0
        for y in range(band_top, h):
            row = gray[y * w:(y + 1) * w]
            ink = sum(1 for v in row if v < 110)
            if ink > 0.01 * w:
                run += 1
                best = max(best, run)
            else:
                run = 0
        text_rows_max = max(text_rows_max, best)
        # gold pixels inside the caption band (gold as a text colour)
        for y in range(band_top, h):
            base = y * w * 3
            for x in range(w):
                i = base + x * 3
                r, g, b = buf[i], buf[i + 1], buf[i + 2]
                if abs(r - gold[0]) <= gold_tol and abs(g - gold[1]) <= gold_tol and abs(b - gold[2]) <= gold_tol:
                    gold_in_band += 1
        # G5: حبر في الأركان (برة المارك) وبارات أفقية بعرض الفريم
        for (y0, y1, x0, x1) in ((0, int(h * 0.12), int(w * 0.55), w),          # يمين فوق
                                 (int(h * 0.55), band_top, 0, w)):              # وسط/تحت قبل الكابشن
            total = max(1, (y1 - y0) * (x1 - x0))
            ink = 0
            for y in range(y0, y1):
                for x in range(x0, x1):
                    if gray[y * w + x] < 110:
                        ink += 1
            corner_ink = max(corner_ink, ink / float(total))
        for y in range(0, band_top):
            row = gray[y * w:(y + 1) * w]
            if sum(1 for v in row if v < 110) > 0.6 * w:
                h_bars += 1
        # G4: عدد كتل الحبر الكبيرة برة منطقة الكابشن (بطل واحد لكل إطار)
        runs, run = [], 0
        for y in range(0, band_top):
            row = gray[y * w:(y + 1) * w]
            if sum(1 for v in row if v < 110) > 0.01 * w:
                run += 1
            elif run:
                runs.append(run)
                run = 0
        if run:
            runs.append(run)
        hero_blocks_max = max(hero_blocks_max, sum(1 for r in runs if r >= 0.02 * h))

        # banned colours anywhere
        for i in range(0, len(buf), 3):
            r, g, b = buf[i], buf[i + 1], buf[i + 2]
            if r > 140 and g < 80 and b < 80:
                red += 1
            if r < 40 and g < 40 and b < 40:
                black += 1
    dur = frames / float(SAMPLE_FPS) if frames else 0.0
    total_px = frames * w * h or 1
    return {
        "frames_sampled": frames,
        "duration_s": round(dur, 2),
        "frozen_ratio": round(frozen / frames, 3) if frames else 1.0,
        "frozen_s": round(frozen / float(SAMPLE_FPS), 2),
        "caption_text_px": int(round(text_rows_max * (1920.0 / h))),
        "caption_text_ratio_h": round(text_rows_max / float(h), 4),
        "gold_in_caption_band_px": gold_in_band,
        "red_px_ratio": round(red / float(total_px), 5),
        "black_px_ratio": round(black / float(total_px), 5),
        "end_card_s": round(tail_still / float(SAMPLE_FPS), 2),
        "corner_ink_ratio": round(corner_ink, 4),
        "h_bars": h_bars,
        "hero_blocks_max": hero_blocks_max,
        "sample": {"w": w, "h": h, "fps": SAMPLE_FPS},
    }


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--caption-band-ratio", type=float, default=0.25)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    print(json.dumps(analyse(a.file, a.caption_band_ratio), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

