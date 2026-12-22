#!/usr/bin/env python3
"""فحص مجلد الشغل قبل أي رندر مكلف.

Validate a job before any expensive render starts.

One config shape, one preflight. Checks: required files, declared voice profile,
timeline/config agreement, identity rules, palette, the approved mark by
SHA-256, music approval and SFX cues. Music is required unless the job config
says otherwise, and the pipeline reads the same switch, so the two cannot
disagree.
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(os.path.dirname(HERE))
MANIFEST = os.path.join(SKILL, "assets", "brand", "manifest.json")
TOKENS = os.path.join(SKILL, "assets", "brand-tokens.json")


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_timeline(path):
    """Timeline is JSON; a TS wrapper beside it is accepted as a fallback."""
    cand = path
    if path.endswith(".ts"):
        sibling = path[:-3] + ".json"
        if os.path.isfile(sibling):
            cand = sibling
    raw = open(cand, encoding="utf-8").read()
    if not raw.lstrip().startswith("{"):
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end < start:
            raise ValueError("timeline has no JSON object")
        raw = raw[start:end + 1]
    return json.loads(raw)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def approved_hashes():
    if os.path.isfile(MANIFEST):
        m = read_json(MANIFEST)
        return {str(v["sha256"]).lower(): k for k, v in m.get("assets", {}).items() if v.get("sha256")}
    return {}


def palette_hexes():
    tok = read_json(TOKENS)
    out = {str(v["hex"]).upper() for v in tok["palette"].values() if v.get("hex")}
    out |= {h.upper() for h in tok.get("allowed_neutrals", [])}
    return out


def validate(job):
    errors, warnings = [], []
    rem = os.path.join(job, "remotion")
    pub = os.path.join(rem, "public")
    cfg_path = os.path.join(rem, "config.json")
    cfg = {}
    if not os.path.isfile(cfg_path):
        return ["missing required file: remotion/config.json"], warnings
    try:
        cfg = read_json(cfg_path)
    except Exception as e:
        return ["config.json is not valid JSON: %s" % e], warnings

    font = cfg.get("type", {}).get("font", "NotoKufiArabic-Bold.ttf")
    required = [
        os.path.join(rem, "package.json"),
        os.path.join(rem, "src", "index.tsx"),
        os.path.join(rem, "src", "Root.tsx"),
        os.path.join(rem, "src", "timeline.json"),
        os.path.join(pub, "fonts", font),
        os.path.join(job, "vo", "voiceover.wav"),
        os.path.join(job, "vo", "voice-profile.json"),
        cfg_path,
    ]
    for p in required:
        if not os.path.isfile(p):
            errors.append("missing required file: " + os.path.relpath(p, job))
    if errors:
        return errors, warnings

    try:
        tl = load_timeline(os.path.join(rem, "src", "timeline.json"))
        profile = read_json(os.path.join(job, "vo", "voice-profile.json"))
        render = cfg.get("render", {})
        if profile.get("voice") != "Algieba":
            errors.append("voice profile must declare the approved voice Algieba")
        if profile.get("approved") is not True:
            errors.append("voice-profile.json must set approved=true")
        tone_lo, tone_hi = read_json(TOKENS)["voice"]["tone_hz"]
        tone = profile.get("tone_hz")
        if not isinstance(tone, (int, float)) or not (tone_lo <= float(tone) <= tone_hi):
            errors.append("الصوت: النبرة %s هرتز برة المدى المعتمد %s-%s هرتز"
                          % (tone, tone_lo, tone_hi))
        if int(tl.get("fps", 0)) != int(render.get("fps", 0)):
            errors.append("timeline fps does not match config render.fps")
        rules = cfg.get("rules", {})
        if rules.get("no_faces_or_hands") is not True:
            errors.append("no_faces_or_hands must remain enabled")
        if rules.get("no_unlicensed_assets") is not True:
            errors.append("no_unlicensed_assets must remain enabled")
        ok_hex = palette_hexes()
        for name, value in (cfg.get("palette") or {}).items():
            if str(value).upper() not in ok_hex:
                errors.append("config palette colour %s=%s is not in assets/brand-tokens.json"
                              % (name, value))
        if not tl.get("shots"):
            errors.append("timeline has no shots")
        for shot in tl.get("shots", []):
            img = shot.get("img")
            if img and not os.path.isfile(os.path.join(pub, img)):
                errors.append("missing timeline image: " + str(img))
    except Exception as e:
        errors.append("invalid job metadata: %s" % e)
        return errors, warnings

    hashes = approved_hashes()
    bg = cfg.get("background", "dark")
    # قاعدة الشعار: الذهبي على العاجي هو الأساس (قرار المالك). الكحلي خلفية عند
    # الضرورة. اللي بيفشل: حبر مرسوم لخلفية تانية (عاجي على عاجي)، أو ذهبي كنص.
    checks = [("approved_mark_path", "approved_mark_sha256", False)]
    if cfg.get("deliver_cover"):
        checks.append(("cover_lockup_path", "cover_lockup_sha256", True))
    for key, sha_key, flat_surface in checks:
        rel = cfg.get(key)
        if not rel:
            if flat_surface:
                errors.append("deliver_cover is on but cover_lockup_path is empty")
            continue
        p = os.path.join(rem, rel)
        if not os.path.isfile(p):
            errors.append("missing approved asset at " + str(rel))
            continue
        actual = sha256(p).lower()
        expected = str(cfg.get(sha_key) or "").lower()
        if expected and actual != expected:
            errors.append("approved asset %s SHA-256 mismatch; do not redraw or substitute it" % rel)
        elif hashes and actual not in hashes:
            errors.append("%s is not one of the approved originals in assets/brand/manifest.json" % rel)
        else:
            entry = next((v for v in read_json(MANIFEST)["assets"].values()
                          if str(v.get("sha256", "")).lower() == actual), None)
            if entry and entry.get("for_background") not in (None, "any", bg):
                # الذهبي على العاجي هو الأساس؛ اللي بيفشل هو حبر مرسوم لخلفية تانية
                errors.append("الشعار: %s مرسوم لخلفية %s والمشروع %s"
                              % (rel, entry.get("for_background"), bg))

    # ١) التعليق نضيف لوحده: ممنوع أي موسيقى أو مؤثرات جوّه مجلد الصوت الأصلي
    vo_dir = os.path.join(job, "vo")
    if os.path.isdir(vo_dir):
        allowed = {"voiceover.wav", "voice-profile.json", "voice-tmap.json"}
        extra = [f for f in os.listdir(vo_dir)
                 if f not in allowed and not f.startswith(".")]
        if extra:
            errors.append("مجلد vo/ لازم يبقى التعليق لوحده — الملفات دي مش مكانها: %s" % ", ".join(extra))

    # ٢) الفيلم مش تقطيع ساكت: مؤثر عند كل انتقال + موسيقى خلفية
    sfx_path = os.path.join(job, "audio", "sfx.json")
    shots = tl.get("shots") or []
    if len(shots) > 1:
        if not os.path.isfile(sfx_path):
            errors.append("audio/sfx.json مطلوب: مؤثر خفيف عند كل انتقال بين اللقطات")
        else:
            try:
                cues = json.load(open(sfx_path, encoding="utf-8"))
                if not isinstance(cues, list):
                    raise ValueError("must be a JSON array")
                fps = float(tl.get("fps") or 25)
                times = [float(c.get("at", -99)) for c in cues]
                for sh in shots[1:]:
                    boundary = float(sh["from"]) / fps
                    if not any(abs(t - boundary) <= 0.20 for t in times):
                        errors.append("مفيش مؤثر عند الانتقال %.2f ث (sfx.json)" % boundary)
            except Exception as e:
                errors.append("sfx.json غير صالح: %s" % e)

    music_required = bool(cfg.get("audio", {}).get("music_required", True))
    music = os.path.join(job, "audio", "music.wav")
    approval = os.path.join(job, "audio", "music-approval.json")
    if music_required and not os.path.isfile(music):
        errors.append("music is required by config but audio/music.wav is missing")
    if os.path.isfile(music):
        if not os.path.isfile(approval):
            errors.append("music.wav found but music-approval.json is missing")
        else:
            try:
                ap = read_json(approval)
                if ap.get("approved_by_user") is not True or not ap.get("license") or not ap.get("source"):
                    errors.append("music approval requires approved_by_user=true, source and license")
            except Exception as e:
                errors.append("invalid music approval: %s" % e)

    sfx = os.path.join(job, "audio", "sfx.json")
    if os.path.isfile(sfx):
        try:
            cues = read_json(sfx)
            if not isinstance(cues, list):
                raise ValueError("must be a JSON array")
            for i, c in enumerate(cues):
                if not os.path.isfile(c.get("file", "")):
                    errors.append("SFX cue %d: missing file" % i)
                if float(c.get("at", -1)) < 0 or not 0 <= float(c.get("gain", 0.1)) <= 1:
                    errors.append("SFX cue %d: invalid at/gain" % i)
        except Exception as e:
            errors.append("invalid SFX manifest: %s" % e)

    if not os.path.isdir(os.path.join(job, "out")):
        warnings.append("out/ will be created by the pipeline")
    return errors, warnings


def main():
    if len(sys.argv) != 2:
        print("usage: preflight.py <job-dir>")
        return 2
    errors, warnings = validate(os.path.abspath(sys.argv[1]))
    print(json.dumps({"pass": not errors, "errors": errors, "warnings": warnings},
                     ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())

