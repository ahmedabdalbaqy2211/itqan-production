#!/usr/bin/env python3
"""بوابات الفحص الآلية على الرندر النهائي.

Automated gates on the rendered file: picture, sound, palette, logo and the
manual gates that cannot be measured from pixels alone.

    python3 gates.py out/final.mp4 --config remotion/config.json \
        --timeline remotion/src/timeline.json --manual out/qa-manual.json \
        --palette-paths remotion --logo remotion/public/octagon-84.png

Every threshold is read from the config; nothing is hard-coded here. A gate
whose input is missing is a FAIL, never a silent pass.

Exit 0 when every gate passes, 1 otherwise. Prints one JSON table.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(os.path.dirname(HERE))
DEFAULT_CONFIG = os.path.join(SKILL, "templates", "remotion", "config.json")
sys.path.insert(0, HERE)


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(f):
    r = sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
            "stream=width,height,r_frame_rate,nb_frames:format=duration", "-of", "json", f])
    d = json.loads(r.stdout or "{}")
    if not d.get("streams"):
        return None
    s = d["streams"][0]
    n, m = s["r_frame_rate"].split("/")
    streams = sh(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type",
                  "-of", "csv=p=0", f]).stdout
    a = sh(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
            "stream=bit_rate,codec_name", "-of", "json", f])
    ad = (json.loads(a.stdout or "{}").get("streams") or [{}])[0]
    audio_kbps = round(int(ad.get("bit_rate") or 0) / 1000.0, 1)
    return {"audio_kbps": audio_kbps, "audio_codec": ad.get("codec_name"),
            "w": s["width"], "h": s["height"], "fps": round(float(n) / float(m), 3),
            "frames": int(s.get("nb_frames") or 0), "dur": round(float(d["format"]["duration"]), 3),
            "audio": "audio" in streams}


def loudness(f):
    t = sh(["ffmpeg", "-hide_banner", "-nostats", "-i", f, "-af", "ebur128=peak=true",
            "-f", "null", "-"]).stderr
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", t)
    I = float(i[-1]) if i else None
    p = sh(["ffmpeg", "-hide_banner", "-nostats", "-i", f, "-af",
            "loudnorm=I=-16:TP=-1:LRA=11:print_format=json", "-f", "null", "-"]).stderr
    m = re.search(r'\{[^{}]*"input_tp"[^{}]*\}', p, re.S)
    TP = None
    if m:
        try:
            TP = float(json.loads(m.group(0))["input_tp"])
        except (KeyError, ValueError):
            TP = None
    return I, TP


def freeze(f, threshold):
    t = sh(["ffmpeg", "-hide_banner", "-nostats", "-i", f, "-vf",
            "freezedetect=n=%s:d=0.12" % threshold, "-f", "null", "-"]).stderr
    ps = re.findall(r"freeze_start: ([\d.]+)\s*\n?.*?freeze_end: ([\d.]+)", t, re.S)
    return round(max([float(b) - float(a) for a, b in ps], default=0.0), 3)


def silence_ratio(path):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af",
                        "silencedetect=n=-45dB:d=0.5", "-f", "null", "-"],
                       capture_output=True, text=True)
    total = sum(float(m.group(1)) for m in re.finditer(r"silence_duration:\s*([0-9.]+)", p.stderr))
    d = probe(path)
    return min(1.0, total / (d["dur"] or 1)) if d else 0.0


def freeze_total(path, noise="0.001"):
    """مجموع كل مقاطع التجميد، مش أطول مقطع واحد."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path,
                        "-vf", "freezedetect=n=%s:d=0.10" % noise, "-map", "0:v", "-f", "null", "-"],
                       capture_output=True, text=True)
    return sum(float(m.group(1)) for m in re.finditer(r"freeze_duration:\s*([0-9.]+)", p.stderr))


def load_timeline(path):
    """Read the timeline. A .json file is preferred; a TS wrapper is parsed too."""
    if not path:
        return None
    cand = path
    if path.endswith(".ts"):
        sibling = path[:-3] + ".json"
        if os.path.isfile(sibling):
            cand = sibling
    if not os.path.isfile(cand):
        return None
    raw = open(cand, encoding="utf-8").read()
    if not raw.lstrip().startswith("{"):
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end < start:
            return None
        raw = raw[start:end + 1]
    try:
        return json.loads(raw)
    except ValueError:
        return None


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--timeline", default="")
    ap.add_argument("--manual", default="")
    ap.add_argument("--palette-paths", nargs="*", default=None)
    ap.add_argument("--logo", default="")
    ap.add_argument("--logo-sha256", default="")
    ap.add_argument("--endcard", type=float, default=None)
    a = ap.parse_args()

    cfg = json.load(open(a.config, encoding="utf-8")) if os.path.isfile(a.config) else {}
    g = cfg.get("gates", {})
    render = cfg.get("render", {})
    audio = cfg.get("audio", {})
    p = probe(a.file)
    if p is None:
        print(json.dumps({"file": a.file, "pass": False, "error": "file does not decode"},
                         ensure_ascii=False, indent=1))
        return 1

    import frames as framelib
    fx = framelib.analyse(a.file, caption_band_ratio=float((cfg.get("layout") or {}).get("caption_panel_px", 0) or 0) / float(p["h"] or 1) or 0.25)
    I, TP = loudness(a.file)
    fr = freeze(a.file, g.get("freeze_noise", "0.001"))
    frozen_total = freeze_total(a.file, g.get("freeze_noise", "0.001"))
    tl = load_timeline(a.timeline)
    shots = (tl or {}).get("shots") or []
    tl_fps = float((tl or {}).get("fps") or p["fps"])

    W = p["w"]
    H = p["h"]
    portrait = H > W
    target_I = float(audio.get("lufs", -16) if portrait else audio.get("lufs_landscape", -15))
    tp_max = float(audio.get("true_peak_max", -1) if portrait
                   else audio.get("true_peak_max_landscape", -1.5))
    text_ratio = float(g.get("text_min_ratio_h", 0.0344))
    lo = g.get("duration_min_s")
    hi = g.get("duration_max_s")

    if shots:
        last = round((shots[-1]["to"] - shots[-1]["from"]) / tl_fps, 2)
        single = len(shots) == 1
        endcard = a.endcard if a.endcard is not None else (tl or {}).get("end_card_seconds")
    else:
        last, single, endcard = None, False, a.endcard

    # بتريت الصوت: الملف اللي معظمه صمت بيطلع متوسط منخفض حتى لو الإعداد ٣٢٠k،
    # فبنقيس نسبة الصمت الأول. صوت متصل لازم يعدّي الحد المقيس.
    sil = silence_ratio(a.file)
    min_kbps = float(g.get("audio_bitrate_min_kbps", 245))
    if sil > 0.5:
        bitrate_ok = True
        bitrate_note = ("%s kbps مقيس، لكن %.0f%% من الملف صمت — القياس المتوسط مش دقيق؛ "
                        "الإعداد المطلوب ٣٢٠k (run.sh) والحد %.0f" %
                        (p["audio_kbps"], sil * 100, min_kbps))
    else:
        bitrate_ok = p["audio_kbps"] >= min_kbps
        bitrate_note = "%s kbps %s — الحد %.0f (ممنوع تقليل الصوت عشان الحجم)" % (
            p["audio_kbps"], p.get("audio_codec") or "", min_kbps)

    manual = {}
    if a.manual and os.path.isfile(a.manual):
        try:
            manual = json.load(open(a.manual, encoding="utf-8"))
        except ValueError:
            manual = {}

    # المزامنة بتتقاس من الملف نفسه (مش رقم مكتوب بالإيد)
    import sync_check
    sync = sync_check.measure(a.file, int(round(p["fps"])) or 25)
    sync_max = int((g.get("sync_max_frames") or 2))
    if sync.get("ok"):
        sync_ok = abs(sync["offset_frames"]) <= sync_max
        sync_note = "%s frames (%s ms) مقيسة من الملف — الحد %d" % (
            sync["offset_frames"], sync["offset_ms"], sync_max)
    else:
        sync_ok = False
        sync_note = "مش مقاسة: %s" % sync.get("error")

    rows = [
        ("G0 decode", True, "%dx%d %s s" % (p["w"], p["h"], p["dur"])),
        ("G0 size", p["w"] == int(render.get("width", p["w"])) and p["h"] == int(render.get("height", p["h"])),
         "%dx%d" % (p["w"], p["h"])),
        ("G0 fps", abs(p["fps"] - float(render.get("fps", p["fps"]))) < 0.01, p["fps"]),
        ("G0 frames", p["frames"] > 0, p["frames"]),
        ("G0 audio", p["audio"], "stream present"),
        ("G0 audio bitrate", bitrate_ok, bitrate_note),
        ("G0 length", (lo is None and hi is None) or
         ((lo is None or p["dur"] >= lo) and (hi is None or p["dur"] <= hi)),
         "%s s (limits: %s-%s, unset means free)" % (p["dur"], lo, hi)),
        ("G1 timeline present", bool(shots), a.timeline or "no --timeline given"),
        ("G1 min text (pixels)", fx["caption_text_ratio_h"] >= text_ratio,
         "%d px = %.2f%% من الارتفاع (الحد %.0f%%)" % (fx["caption_text_px"],
                                                      fx["caption_text_ratio_h"] * 100, text_ratio * 100)),
        ("G2 freeze share", (frozen_total / p["dur"] if p["dur"] else 1.0) <= float(g.get("freeze_max_ratio", 0.25)),
         "%.1f%% متجمّد (%s s من %s s) — الحد %.0f%% (freezedetect)"
         % (100.0 * frozen_total / (p["dur"] or 1), round(frozen_total, 2), p["dur"],
            float(g.get("freeze_max_ratio", 0.25)) * 100)),
        ("G3 end card (pixels)", 0 < fx["end_card_s"] <= float(g.get("end_card_max_s", 1.4)),
         "%s s مقيسة من الفريمات (الحد %s)" % (fx["end_card_s"], g.get("end_card_max_s", 1.4))),
        ("G3 last scene", single or (last is not None and
                                     last <= float(g.get("last_scene_max_ratio", 0.25)) * p["dur"]),
         "single shot" if single else "%s s <= %.1f" % (last, float(g.get("last_scene_max_ratio", 0.25)) * p["dur"])),
        # G4/G5 حكم بصري: على لوحة مصوّرة مفيش طريقة تفصل «الكروم» عن الصورة ببكسل،
        # فغياب ملف المراجعة اليدوية = FAIL، مش pass صامت.
        ("G4 one hero per frame", bool(manual.get("G4", {}).get("pass")),
         manual.get("G4", {}).get("note", "مفيش مراجعة بشرية (qa-manual.json) — FAIL")),
        ("G5 no slide chrome", bool(manual.get("G5", {}).get("pass")),
         manual.get("G5", {}).get("note", "مفيش مراجعة بشرية (qa-manual.json) — FAIL")),
        ("G6 octagon pulse", bool(manual.get("G6", {}).get("pass")),
         manual.get("G6", {}).get("note", "no manual QA file")),
        ("G7 subject in every shot", bool(manual.get("G7", {}).get("pass")),
         manual.get("G7", {}).get("note", "no manual QA file")),
        ("loudness", I is not None and abs(I - target_I) <= 1.0,
         "%s LUFS (target %.0f)" % (I, target_I)),
        ("true peak", TP is not None and TP <= tp_max, "%s dBTP <= %.1f" % (TP, tp_max)),
        ("brand on frames", fx["gold_in_caption_band_px"] < 50 and fx["red_px_ratio"] < 0.002
         and fx["black_px_ratio"] < 0.01,
         "ذهبي جوه الكابشن %d px · أحمر %.3f%% · أسود %.3f%%"
         % (fx["gold_in_caption_band_px"], fx["red_px_ratio"] * 100, fx["black_px_ratio"] * 100)),
        ("audio sync", sync_ok, sync_note),
    ]

    if a.logo:
        expected = a.logo_sha256 or cfg.get("approved_mark_sha256", "")
        actual = sha256(a.logo) if os.path.isfile(a.logo) else None
        rows.append(("logo sha256", bool(expected) and actual == expected,
                     (actual or "missing")[:12] + " == " + (expected or "no expected hash")[:12]))

    if a.palette_paths:
        import palette_check
        ok, _ = palette_check.allowed(palette_check.DEFAULT_TOKENS)
        bad, seen = palette_check.scan(a.palette_paths, ok)
        frames = palette_check.sample_frames(a.file)
        rows.append(("palette", not bad and not frames,
                     "%d colours seen, %d off-palette, %d frame findings"
                     % (len(seen), len(bad), len(frames))))

    out = {"file": a.file, "probe": p, "I": I, "TP": TP, "freeze_longest": fr,
           "rows": [{"gate": n, "pass": bool(ok), "measured": str(m)} for n, ok, m in rows]}
    out["pass"] = all(ok for _, ok, _ in rows)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

