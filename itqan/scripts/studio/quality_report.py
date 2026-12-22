#!/usr/bin/env python3
"""Measure the delivered file. Always reports; gates only when told to.

Reported: resolution, fps, duration, audio presence, integrated loudness,
true peak, and black-frame segments. `--enforce` turns loudness and black
frames into pass/fail; without it they are measured and reported only.
"""
import argparse, json, re, subprocess, sys


def probe(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path],
                       capture_output=True, text=True, check=True)
    d = json.loads(p.stdout)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    n, m = v["r_frame_rate"].split("/")
    return {"width": int(v["width"]), "height": int(v["height"]),
            "fps": round(float(n) / float(m), 3),
            "duration": float(d["format"]["duration"]), "has_audio": a is not None,
            "video_codec": v.get("codec_name"),
            "pix_fmt": v.get("pix_fmt"),
            "video_bitrate": int(v.get("bit_rate") or 0),
            "audio_codec": (a or {}).get("codec_name"),
            "sample_rate": int((a or {}).get("sample_rate") or 0),
            "audio_channels": int((a or {}).get("channels") or 0),
            "audio_bitrate": int((a or {}).get("bit_rate") or 0)}


def loudness(path):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path,
                        "-af", "loudnorm=I=-16:TP=-1:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p.stderr, re.S)
    if not m:
        return None
    d = json.loads(m.group(0))
    try:
        return {"integrated_lufs": float(d["input_i"]), "true_peak_db": float(d["input_tp"]),
                "lra": float(d["input_lra"])}
    except (KeyError, ValueError):
        return None


def black_segments(path):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path,
                        "-vf", "blackdetect=d=0.10:pix_th=0.10", "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    return len(re.findall(r"black_start:", p.stderr))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--config", required=True)
    ap.add_argument("--target-lufs", type=float, default=None)
    ap.add_argument("--enforce", action="store_true")
    ap.add_argument("--emit-qa", default=None,
                    help="اكتب qa-report.json مطابق لـ schemas/qa-report.schema.json")
    a = ap.parse_args()
    with open(a.config, encoding="utf-8") as f:
        c = json.load(f)

    # One config shape everywhere: render.*, gates.*, audio.*. Never read a
    # second, parallel set of top-level keys (that was finding P1-4).
    render = c.get("render", {})
    gates = c.get("gates", {})
    audio_cfg = c.get("audio", {})
    p = probe(a.video)
    checks = {
        "resolution": p["width"] == int(render.get("width", p["width"]))
                      and p["height"] == int(render.get("height", p["height"])),
        "fps": abs(p["fps"] - float(render.get("fps", p["fps"]))) < 0.01,
        "audio_present": p["has_audio"],
        "video_codec": p["video_codec"] == render.get("codec", "h264"),
        "pixel_format": p["pix_fmt"] in ["yuv420p", "yuv422p", "yuv444p"],
        "sample_rate": p["sample_rate"] == int(render.get("sample_rate", 48000)),
        "audio_codec": p["audio_codec"] == "aac",
        "audio_channels": p["audio_channels"] == int(render.get("audio_channels", 1)),
    }
    # Length follows the information: a null bound means "no gate", not "0".
    dmin, dmax = gates.get("duration_min_s"), gates.get("duration_max_s")
    if dmin is not None:
        checks["duration_min"] = p["duration"] >= float(dmin)
    if dmax is not None:
        checks["duration_max"] = p["duration"] <= float(dmax)
    default_target = audio_cfg.get("lufs_landscape") if p["height"] > p["width"] else audio_cfg.get("lufs")
    target = a.target_lufs if a.target_lufs is not None else default_target
    measured = loudness(a.video)
    blacks = black_segments(a.video)
    loud = {"target_lufs": target, "measured": measured}
    if target is not None and measured:
        loud["delta_lu"] = round(measured["integrated_lufs"] - float(target), 2)
    result = {"pass": all(checks.values()), "probe": p, "checks": checks,
              "loudness": loud, "black_segments": blacks, "enforced": bool(a.enforce)}
    if a.enforce:
        result["checks"]["loudness"] = (target is not None and measured is not None
                                        and abs(loud.get("delta_lu", 99)) <= 1.0)
        result["checks"]["no_black_frames"] = blacks == 0
        result["pass"] = all(result["checks"].values())
    if a.emit_qa:
        import os
        qa = {
            "project_id": str(c.get("project_id", "project")),
            "file": a.video,
            "technical": {"decode_ok": True, "width": p["width"], "height": p["height"],
                          "fps": p["fps"], "duration_seconds": round(p["duration"], 3),
                          "audio_present": p["has_audio"], "video_codec": p["video_codec"],
                          "pixel_format": p["pix_fmt"], "sample_rate": p["sample_rate"],
                          "audio_channels": p["audio_channels"]},
            "visual": {"contact_sheet_reviewed": False, "safe_zones_pass": False,
                       "brand_pass": False, "no_unwanted_black_frames": blacks == 0},
            "audio": {"listened_full": False, "voice_profile_verified_by_listening": False,
                      "music_license_verified": False, "music_approved": False,
                      "sync_pass": False, "loudness_measured": measured is not None,
                      "true_peak_dbtp": (measured or {}).get("true_peak_db"),
                      "integrated_lufs": (measured or {}).get("integrated_lufs")},
            "content": {"fact_check_pass": False, "language_pass": False, "captions_match_voice": False},
            "assets": {"rights_cleared": False, "no_watermarks": False},
            "human_review": {"reviewer": "", "scope": ""},
            "result": "pass" if result["pass"] else "fail",
            "limitations": ["الفحص الآلي مش بديل عن المشاهدة والسمع"],
        }
        os.makedirs(os.path.dirname(os.path.abspath(a.emit_qa)) or ".", exist_ok=True)
        with open(a.emit_qa, "w", encoding="utf-8") as f:
            json.dump(qa, f, ensure_ascii=False, indent=2)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["pass"] else 1)


if __name__ == "__main__":
    main()


