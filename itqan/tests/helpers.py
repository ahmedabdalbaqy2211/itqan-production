"""Shared fixtures for the contract tests."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# الحزمة بتتوزّع من غير أصول الهوية. الحالة دي معلنة، مش فشل: الاختبارات اللي محتاجة
# الأصول بتتخطى برسالة واضحة، وأي أصل موجود وغلط لسه بيفشل.
BRAND_PACK = all(os.path.isfile(os.path.join(ROOT, rel)) for rel in (
    "assets/fonts/NotoKufiArabic-Bold.ttf",
    "assets/logo/octagon-84.png",
))
LIBRARY = os.path.isdir(os.path.join(ROOT, "..", "library"))


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def load(rel):
    return json.loads(read(rel))


def have(binary):
    return shutil.which(binary) is not None


def make_video(path, dur=4.0, w=1080, h=1920, fps=25, audio=True,
               motion=False, text_px=0, tail_s=0.0, tone=False, abr="192k"):
    """A real clip: optional moving block, ink block in the caption band, still tail."""
    body = max(0.5, dur - tail_s)
    inputs, filters = [], []
    if motion:
        inputs += ["-f", "lavfi", "-i", "color=c=0xF4ECDA:s=%dx%d:r=%d:d=%s" % (w, h, fps, body),
                   "-f", "lavfi", "-i", "color=c=0x1B2B4B:s=200x200:r=%d:d=%s" % (fps, body)]
        filters.append("[0][1]overlay=x='mod(t*400,800)':y='mod(t*250,1500)':shortest=1[v0]")
        last = "[v0]"
    else:
        inputs += ["-f", "lavfi", "-i", "color=c=0xF4ECDA:s=%dx%d:r=%d:d=%s" % (w, h, fps, body)]
        last = "[0]"
    if tail_s:
        inputs += ["-f", "lavfi", "-i", "color=c=0xF4ECDA:s=%dx%d:r=%d:d=%s" % (w, h, fps, tail_s)]
        idx = 2 if motion else 1
        filters.append("%s[%d]concat=n=2:v=1:a=0[v1]" % (last, idx))
        last = "[v1]"
    if text_px:
        filters.append("%sdrawbox=x=80:y=%d:w=%d:h=%d:color=0x1B2B4B:t=fill[v2]"
                       % (last, int(h * 0.80), w - 160, text_px))
        last = "[v2]"
    n_inputs = inputs.count("-i")
    cmd = ["ffmpeg", "-y", "-v", "error"] + inputs
    if audio:
        src = ("sine=frequency=200:duration=%s" % dur) if tone else ("anullsrc=r=48000:cl=mono")
        cmd += ["-f", "lavfi", "-i", src]
    if filters:
        cmd += ["-filter_complex", ";".join(filters), "-map", last]
        if audio:
            cmd += ["-map", "%d:a" % n_inputs]
    if audio:
        cmd += ["-shortest", "-c:a", "aac", "-b:a", abr]
    cmd += ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", path]
    subprocess.run(cmd, check=True, capture_output=True)
    return path


def make_job(tmp, with_music=True, with_manual=True):
    """A complete job built from the shipped template."""
    job = os.path.join(tmp, "job")
    shutil.copytree(os.path.join(ROOT, "templates", "remotion"),
                    os.path.join(job, "remotion"))
    for d in ("vo", "audio", "out", "delivery"):
        os.makedirs(os.path.join(job, d), exist_ok=True)
    with open(os.path.join(job, "vo", "voice-profile.json"), "w", encoding="utf-8") as f:
        json.dump({"voice": "Algieba", "tone_hz": 120, "approved": True}, f)
    open(os.path.join(job, "vo", "voiceover.wav"), "wb").write(b"x")
    # مؤثر عند كل انتقال + ملف المؤثر نفسه (الفيلم مش تقطيع ساكت)
    tl = json.load(open(os.path.join(job, "remotion", "src", "timeline.json"), encoding="utf-8"))
    fps = float(tl["fps"])
    open(os.path.join(job, "audio", "whoosh.wav"), "wb").write(b"x")
    with open(os.path.join(job, "audio", "sfx.json"), "w", encoding="utf-8") as f:
        json.dump([{"at": round(float(s["from"]) / fps, 2), "file": os.path.join(job, "audio", "whoosh.wav"),
                    "gain": 0.2} for s in tl["shots"][1:]], f)
    if with_music:
        open(os.path.join(job, "audio", "music.wav"), "wb").write(b"x")
        with open(os.path.join(job, "audio", "music-approval.json"), "w", encoding="utf-8") as f:
            json.dump({"approved_by_user": True, "source": "owner", "license": "written"}, f)
    if with_manual:
        with open(os.path.join(job, "qa-manual.json"), "w", encoding="utf-8") as f:
            json.dump({"G4": {"pass": True, "note": "ok"}, "G5": {"pass": True, "note": "ok"},
                       "G6": {"pass": True, "note": "ok"}, "G7": {"pass": True, "note": "ok"},
                       "sync_offset_frames": 1}, f)
    return job


def config_of(job):
    return json.load(open(os.path.join(job, "remotion", "config.json"), encoding="utf-8"))


def write_json(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
