#!/usr/bin/env bash
# اختبار تكاملي لخط التسليم: preflight → رندر (محاكى) → مكس → بوابات → تقرير جودة → تسليم.
# The render step is SIMULATED: this proves the wiring, not the picture.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
JOB="$TMP/job"

python3 "$ROOT/scripts/scaffold_job.py" "$JOB" >/dev/null
python3 - "$JOB" <<'PY'
import json, math, os, struct, sys, wave
job = sys.argv[1]
rate = 48000
for rel, freq in [("vo/voiceover.wav", 220), ("audio/music.wav", 440)]:
    path = os.path.join(job, rel)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        # صوت شبيه بالكلام: نغمة ١٢٠Hz بتوافقياتها — دورية (بوابة النبرة تقيسها)
        # وواسعة النطاق (بوابة البتريت متخدعش زي النغمة النقية).
        w.writeframes(b"".join(
            struct.pack("<h", int(3000 * sum(math.sin(2 * math.pi * k * 120 * i / rate) / k
                                             for k in range(1, 13))))
            for i in range(rate * 3)))
json.dump({"approved_by_user": True, "source": "integration fixture", "license": "test-only"},
          open(os.path.join(job, "audio/music-approval.json"), "w"))
json.dump({"voice": "Algieba", "tone_hz": 120, "approved": True},
          open(os.path.join(job, "vo/voice-profile.json"), "w"))
# مؤثر عند كل انتقال + ملف المؤثر (الفيلم مش تقطيع ساكت)
import json as _json
_tl = _json.load(open(os.path.join(job, "remotion", "src", "timeline.json"), encoding="utf-8"))
_fps = float(_tl["fps"])
_w = os.path.join(job, "audio", "whoosh.wav")
with wave.open(_w, "w") as ww:
    ww.setnchannels(1); ww.setsampwidth(2); ww.setframerate(48000)
    ww.writeframes(b"\x00\x00" * 4800)
_json.dump([{"at": round(float(sh["from"]) / _fps, 2), "file": _w, "gain": 0.2}
            for sh in _tl["shots"][1:]],
           open(os.path.join(job, "audio", "sfx.json"), "w", encoding="utf-8"))
json.dump({"G4": {"pass": True, "note": "fixture"}, "G5": {"pass": True, "note": "fixture"},
           "G6": {"pass": True, "note": "fixture"}, "G7": {"pass": True, "note": "fixture"},
           "sync_offset_frames": 1},
          open(os.path.join(job, "qa-manual.json"), "w"))
PY

mkdir -p "$TMP/bin"
cat > "$TMP/bin/npm" <<'EOF'
#!/usr/bin/env bash
exit 0
EOF
cat > "$TMP/bin/npx" <<'EOF'
#!/usr/bin/env bash
# SIMULATED render: a moving navy box on ivory, 40.8s at 25fps (matches the timeline).
set -euo pipefail
out=""
for a in "$@"; do case "$a" in *.mp4) out="$a";; esac; done
[ -n "$out" ] || exit 0
# Ivory plate + a navy block that actually travels across the frame (real
# motion, so G2's freeze share and the hook check see movement), then a still
# end card of 1.2s like the composition draws.
d=$(dirname "$out")
ffmpeg -hide_banner -loglevel error -y \
  -f lavfi -i "color=c=0xF4ECDA:s=1080x1920:r=25:d=39.6" \
  -f lavfi -i "color=c=0x1B2B4B:s=480x480:r=25:d=39.6" \
  -filter_complex "[0][1]overlay=x='mod(t*500,600)':y='mod(t*300,1440)':shortest=1" \
  -c:v libx264 -preset ultrafast -pix_fmt yuv420p "$d/body.mp4"
ffmpeg -hide_banner -loglevel error -y -f lavfi -i "color=c=0xF4ECDA:s=1080x1920:r=25:d=1.2" \
  -c:v libx264 -preset ultrafast -pix_fmt yuv420p "$d/card.mp4"
printf "file '%s'\nfile '%s'\n" "$d/body.mp4" "$d/card.mp4" > "$d/list.txt"
ffmpeg -hide_banner -loglevel error -y -f concat -safe 0 -i "$d/list.txt" \
  -c:v libx264 -preset ultrafast -pix_fmt yuv420p "$out"
EOF
chmod +x "$TMP/bin/npm" "$TMP/bin/npx"

PATH="$TMP/bin:$PATH" bash "$ROOT/scripts/studio/run.sh" "$JOB"
test -s "$JOB/delivery/final.mp4"
test -s "$JOB/delivery/quality-report.json"
test -s "$JOB/delivery/NOTE.md"
python3 - "$JOB" <<'PY'
import json, sys
job = sys.argv[1]
qa = json.load(open(job + "/delivery/quality-report.json"))
assert qa["probe"]["width"] == 1080 and qa["probe"]["height"] == 1920, qa["probe"]
print("INTEGRATION PASS (render simulated):", json.dumps(qa["checks"], ensure_ascii=False))
PY

