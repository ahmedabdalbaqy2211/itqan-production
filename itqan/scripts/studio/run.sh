#!/usr/bin/env bash
# مسار تسليم واحد: نفس خط الفيديو + تقرير جودة إلزامي جنب التسليم.
# One delivery path: run the video pipeline, then attach the quality report and
# refuse to finish without it. It never publishes.
set -euo pipefail
JOB_INPUT=${1:?usage: bash scripts/studio/run.sh <job-dir>}
JOB=$(cd "$JOB_INPUT" && pwd)
HERE=$(cd "$(dirname "$0")" && pwd)
SKILL=$(cd "$HERE/../.." && pwd)
CFG="$JOB/remotion/config.json"

python3 "$HERE/preflight.py" "$JOB"
bash "$SKILL/scripts/video/run.sh" "$JOB"

read -r W H <<EOF
$(python3 - "$CFG" <<'PY'
import json,sys
c=json.load(open(sys.argv[1],encoding="utf-8"))
print(c["render"]["width"],c["render"]["height"])
PY
)
EOF
LUFS=$(python3 - "$CFG" "$W" "$H" <<'PYCFG'
import json,sys
c=json.load(open(sys.argv[1],encoding="utf-8"))["audio"]
w,h=int(sys.argv[2]),int(sys.argv[3])
print(c.get("lufs_landscape",-15) if h>w else c.get("lufs",-16))
PYCFG
)
python3 "$HERE/quality_report.py" "$JOB/delivery/final.mp4" --config "$CFG" --target-lufs "$LUFS" \
  | tee "$JOB/delivery/quality-report.json"
test -s "$JOB/delivery/quality-report.json" || { echo "missing quality-report.json — delivery refused" >&2; exit 4; }
echo "PASS — delivery complete with quality-report.json (not published)"

