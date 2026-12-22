#!/usr/bin/env python3
"""قياس إزاحة الصوت عن الصورة من الملف — مش رقم مكتوب بالإيد.

Measure the A/V offset: the first frame where the voice is audible vs the first
frame where the picture moves. Positive = sound arrives after the picture.

    python3 sync_check.py out/final.mp4 [--fps 25]
"""
import argparse
import json
import subprocess
import sys
import tempfile


def audio_frames(path, fps, sr=16000):
    import array
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr),
                        "-f", "f32le", "-"], capture_output=True)
    if p.returncode != 0 or not p.stdout:
        return []
    a = array.array("f")
    a.frombytes(p.stdout)
    per = max(1, int(round(sr / float(fps))))
    out = []
    for i in range(0, len(a), per):
        chunk = a[i:i + per]
        if not chunk:
            break
        out.append(sum(v * v for v in chunk) / len(chunk))
    return [v ** 0.5 for v in out]


def video_frames(path, w=135, h=240):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf",
                        "fps=25,scale=%d:%d" % (w, h), "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                       capture_output=True)
    if p.returncode != 0:
        return []
    step = w * h
    data = p.stdout
    frames = [data[i:i + step] for i in range(0, len(data) - step + 1, step)]
    diffs = [0.0]
    for i in range(1, len(frames)):
        a, b = frames[i - 1], frames[i]
        diffs.append(sum(abs(x - y) for x, y in zip(a, b)) / float(step))
    return diffs


def measure(path, fps=25, audio_thresh=0.05, video_thresh=1.0):
    au = audio_frames(path, fps)
    vd = video_frames(path)
    if not au or not vd:
        return {"ok": False, "error": "missing audio or video stream"}
    peak = max(au) or 1.0
    first_audio = next((i for i, v in enumerate(au) if v / peak >= audio_thresh), None)
    first_video = next((i for i, v in enumerate(vd) if v >= video_thresh), None)
    if first_audio is None or first_video is None:
        return {"ok": False, "error": "no audible frame or no visual change",
                "first_audio_frame": first_audio, "first_video_frame": first_video}
    off = first_audio - first_video
    return {"ok": True, "fps": fps, "first_audio_frame": first_audio,
            "first_video_frame": first_video, "offset_frames": off,
            "offset_ms": round(1000.0 * off / fps, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--fps", type=int, default=25)
    ap.add_argument("--max-frames", type=int, default=2)
    a = ap.parse_args()
    r = measure(a.file, a.fps)
    if r.get("ok"):
        r["pass"] = abs(r["offset_frames"]) <= a.max_frames
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r.get("pass") else 1


if __name__ == "__main__":
    sys.exit(main())

