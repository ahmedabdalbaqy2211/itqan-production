#!/usr/bin/env bash
# رندر وفحص مشروع محليًا. الملف ده مش بينشر حاجة.
# Render and validate one job locally. This script never publishes.
set -euo pipefail
JOB_INPUT=${1:?usage: bash scripts/video/run.sh <job-dir>}
JOB=$(cd "$JOB_INPUT" && pwd)
HERE=$(cd "$(dirname "$0")" && pwd)
OUT="$JOB/out"
CFG="$JOB/remotion/config.json"

for bin in ffmpeg ffprobe node npx python3; do
  command -v "$bin" >/dev/null 2>&1 || { echo "Missing dependency: $bin" >&2; exit 2; }
done
python3 -c 'import numpy' >/dev/null 2>&1 || { echo "Missing Python dependency: numpy" >&2; exit 2; }

echo "== 1/6 Preflight: golden ratio, voice profile and tone, brand assets, timeline, music"
python3 "$HERE/golden_check.py" "$CFG"
python3 "$HERE/tone_check.py" "$JOB/vo/voiceover.wav" --config "$CFG"
python3 "$HERE/preflight.py" "$JOB"
mkdir -p "$OUT"

read -r COMP FPS W H <<EOF
$(python3 - "$CFG" <<'PY'
import json,sys
c=json.load(open(sys.argv[1],encoding="utf-8"))
print(c["composition"],c["render"]["fps"],c["render"]["width"],c["render"]["height"])
PY
)
EOF
MUSIC_REQUIRED=$(python3 -c "import json,sys;print('1' if json.load(open(sys.argv[1]))['audio'].get('music_required',True) else '0')" "$CFG")
if [ "$H" -gt "$W" ]; then LUFS=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['audio'].get('lufs',-16))" "$CFG");
else LUFS=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['audio'].get('lufs_landscape',-15))" "$CFG"); fi
echo "Loudness target: ${LUFS} LUFS (${W}x${H}), music required: ${MUSIC_REQUIRED}"

echo "== 2/6 Render"
cd "$JOB/remotion"
if [ ! -d node_modules ]; then
  echo "-- installing render dependencies (npm install)"
  npm install --no-audit --no-fund
fi
npx remotion bundle --out-dir=build src/index.tsx
npx remotion render build "$COMP" "$OUT/silent.mp4" --codec=h264 --crf=20 --concurrency=1

echo "== 3/6 Voice mix"
cd "$JOB"
DURATION=$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "$OUT/silent.mp4")
MIX_ARGS=(--voice "$JOB/vo/voiceover.wav" --output "$OUT/mix.wav" --duration "$DURATION")
if [ "$MUSIC_REQUIRED" = "1" ] || [ -f "$JOB/audio/music.wav" ]; then
  if [ -f "$JOB/audio/music.wav" ]; then
    MIX_ARGS+=(--music "$JOB/audio/music.wav" --music-approval "$JOB/audio/music-approval.json")
  elif [ "$MUSIC_REQUIRED" = "1" ]; then
    echo "music is required by config but audio/music.wav is missing" >&2; exit 3
  fi
fi
if [ -f "$JOB/audio/sfx.json" ]; then MIX_ARGS+=(--sfx-manifest "$JOB/audio/sfx.json"); fi
python3 "$HERE/mix.py" "${MIX_ARGS[@]}"

echo "== 4/6 Loudness normalisation and mux"
ffmpeg -hide_banner -nostats -i "$OUT/mix.wav" -af "loudnorm=I=${LUFS}:TP=-1:LRA=11:print_format=json" -f null - 2>"$OUT/loudnorm-measure.json"
python3 - "$OUT/loudnorm-measure.json" "$OUT/mix.wav" "$OUT/mix-normalized.wav" "$LUFS" <<'PY'
import json,sys,subprocess
raw=open(sys.argv[1],encoding="utf-8").read()
a=raw.find("{"); b=raw.rfind("}")
if a<0 or b<a: raise SystemExit("Could not parse loudnorm measurement")
m=json.loads(raw[a:b+1])
af=("loudnorm=I=%s:TP=-1:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true"
    % (sys.argv[4],m["input_i"],m["input_tp"],m["input_lra"],m["input_thresh"],m["target_offset"]))
subprocess.run(["ffmpeg","-v","error","-y","-i",sys.argv[2],"-af",af,"-ar","48000","-ac","1",sys.argv[3]],check=True)
PY
ffmpeg -v error -y -i "$OUT/silent.mp4" -i "$OUT/mix-normalized.wav" -map 0:v:0 -map 1:a:0 \
  -c:v copy -c:a aac -b:a 320k -ar 48000 -ac 1 -shortest "$OUT/final.mp4"

echo "== 5/6 Automated gates (picture, sound, palette, logo, manual)"
MARK=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1])).get('approved_mark_path',''))" "$CFG")
python3 "$HERE/gates.py" "$OUT/final.mp4" --config "$CFG" \
  --timeline "$JOB/remotion/src/timeline.json" --manual "$JOB/qa-manual.json" \
  --palette-paths "$JOB/remotion" ${MARK:+--logo "$JOB/remotion/$MARK"}
python3 "$HERE/hook_check.py" "$OUT/final.mp4"

echo "== 6/6 Delivery package (no publishing)"
mkdir -p "$JOB/delivery"
cp "$OUT/final.mp4" "$JOB/delivery/"
cat > "$JOB/delivery/NOTE.md" <<NOTE
# Delivery
- Composition: $COMP
- FPS: $FPS, size: ${W}x${H}
- Measured source render duration: $DURATION seconds
- Voice profile: declared in vo/voice-profile.json (Algieba, 100-130 Hz); identity is not machine-verified
- Music: $([ -f "$JOB/audio/music.wav" ] && echo "included with approval metadata" || echo "not required by config")
- Audio: 320 kbps AAC (never reduced for size; the file may grow instead)
- Automated gates: PASS (the pipeline stops on any failed gate)
- Publishing: NOT performed; explicit owner approval is still required.
NOTE
echo "PASS — files: $JOB/delivery"

