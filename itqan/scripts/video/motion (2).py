#!/usr/bin/env python3
"""حركة الكاميرا والنص والانتقالات — Camera motion, text overlays and transitions.

A cut is built from shots: each shot is one still photograph with a camera move,
so the film moves without faces or hands. Text is composited as an overlay so it
can be animated independently of the photo.
"""
import json
import os
import subprocess

FPS = 25


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("ffmpeg failed: " + " ".join(cmd) + "\n" + r.stderr[-2000:])


def shot(photo, out, dur, move="push", W=1920, H=1080, focus=(0.5, 0.5)):
    """Render one still as a moving shot.

    move: push (slow zoom in), pull (zoom out), pan_l / pan_r (lateral drift),
          tilt (vertical drift). All are slow enough to read as a camera, not an effect.
    """
    frames = max(2, int(round(dur * FPS)))
    z0, z1 = 1.0, 1.10
    if move == "pull":
        z0, z1 = 1.10, 1.0
    fx, fy = focus
    # zoompan works on the upscaled frame; x/y are the top-left of the crop window
    if move in ("pan_l", "pan_r"):
        zexpr = f"{z0 + 0.06:.3f}"
        span = f"(iw-iw/zoom)"
        xexpr = (f"{span}*(1-on/{frames})" if move == "pan_l" else f"{span}*(on/{frames})")
        yexpr = f"(ih-ih/zoom)*{fy:.3f}"
    elif move == "tilt":
        zexpr = f"{z0 + 0.06:.3f}"
        xexpr = f"(iw-iw/zoom)*{fx:.3f}"
        yexpr = f"(ih-ih/zoom)*(on/{frames})"
    else:
        zexpr = f"min({z0 + (z1 - z0) * 0.02:.4f}+(on/{frames})*{abs(z1 - z0):.4f},{max(z0, z1):.3f})" \
            if move == "push" else f"max({z0:.3f}-(on/{frames})*{abs(z1 - z0):.4f},{z1:.3f})"
        xexpr = f"(iw-iw/zoom)*{fx:.3f}"
        yexpr = f"(ih-ih/zoom)*{fy:.3f}"
    vf = (f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,"
          f"crop={W*2}:{H*2},setsar=1,"
          f"zoompan=z='{zexpr}':x='{xexpr}':y='{yexpr}':d={frames}:s={W}x{H}:fps={FPS},"
          f"format=yuv420p")
    run(["ffmpeg", "-y", "-loop", "1", "-i", photo, "-vf", vf, "-frames:v", str(frames),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-t", f"{dur:.3f}", out])
    return out


def xfade_chain(clips, durs, out, transitions):
    """Join shots. transitions[i] is the xfade name at boundary i (or 'cut')."""
    inputs = []
    for c in clips:
        inputs += ["-i", c]
    fc, cur, off = [], "0:v", 0.0
    for i in range(1, len(clips)):
        off += durs[i - 1]
        t = transitions[i - 1]
        if t == "cut":
            fc.append(f"[{cur}][{i}:v]concat=n=2:v=1:a=0[c{i}]")
        else:
            dur = 0.42
            fc.append(f"[{cur}][{i}:v]xfade=transition={t}:duration={dur}:offset={off - dur:.3f}[c{i}]")
        cur = f"c{i}"
    fc.append(f"[{cur}]format=yuv420p[vout]")
    run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", "[vout]",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", out])
    return out


def text_layer(sc, W, H, style, out_png, panel):
    """Headline, kicker and gold rule as a transparent PNG, positioned in the safe box."""
    from PIL import Image, ImageDraw, ImageFont
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import build as B
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    g = B.panel_geom(W, H, style)
    tpath = B.font_path()
    if not tpath:
        raise SystemExit("no approved font found in assets/fonts")
    maxw = int((g["box_r"] - g["box_l"]) * 0.97)
    lines = B.wrap_lines(sc["title"], tpath, g["tsize"], maxw, W)
    tf = ImageFont.truetype(tpath, g["tsize"])
    kf = ImageFont.truetype(tpath, g["ksize"])
    pitch = int(g["tsize"] * 1.45)
    for i, ln in enumerate(lines):
        bb = d.textbbox((0, 0), ln, font=tf, direction="rtl", language="ar")
        d.text((g["box_r"] - bb[2], g["head_top"] + i * pitch - bb[1]), ln, font=tf,
               fill=(*B.INK, 255), direction="rtl", language="ar")
    kb = d.textbbox((0, 0), sc["kicker"], font=kf, direction="rtl", language="ar")
    ktop = g["head_top"] - int(g["tsize"] * 0.30) - (kb[3] - kb[1])
    d.text((g["box_r"] - kb[2], ktop - kb[1]), sc["kicker"], font=kf,
           fill=(*B.INK, 255), direction="rtl", language="ar")
    # the gold rule above the kicker: drawn, not stamped
    rule_y = ktop - int(g["ksize"] * 0.75)
    rule_w = int((g["box_r"] - g["box_l"]) * 0.16)
    d.rectangle([g["box_r"] - rule_w, rule_y, g["box_r"], rule_y + max(4, H // 300)],
                fill=(*B.GOLD, 255))
    img.save(out_png)
    return out_png, (g["box_r"] - rule_w, rule_y, g["box_r"], rule_y + max(4, H // 300))


def overlay_text(clip, png, out, t_in=0.25, dur=0.35, rise=14, total=3.0):
    """Fade and lift the text layer in, on top of the moving shot."""
    fc = (f"[1:v]format=rgba,fade=t=in:st={t_in:.2f}:alpha=1:d={dur:.2f}[tx];"
          f"[0:v][tx]overlay=x=0:y='if(lt(t,{t_in:.2f}),{rise},max(0,{rise}*(1-min((t-{t_in:.2f})/{dur:.2f},1))))'"
          f":eval=frame:format=auto[vout]")
    run(["ffmpeg", "-y", "-i", clip, "-loop", "1", "-i", png, "-filter_complex", fc,
         "-map", "[vout]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
         "-t", f"{total:.3f}", out])
    return out


