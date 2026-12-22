#!/usr/bin/env bash
# تنزيل نسخة المكتبة المثبتة والتحقق من بصمتها قبل الاستخدام.
# Download the pinned 3D library build and refuse it unless the digest matches.
set -euo pipefail
VERSION="0.160.1"
EXPECTED_SHA256="170c6789f43217c96b3170f4b42fafe135de7f7cd48497a4218f9757ee1d49fa"
DEST="$(cd "$(dirname "$0")/../.." && pwd)/assets/vendor"
mkdir -p "$DEST"
BASE="https://unpkg.com/three@${VERSION}"
curl -fsSL -o "$DEST/three.min.js" "$BASE/build/three.min.js"
curl -fsSL -o "$DEST/three.LICENSE" "$BASE/LICENSE"
ACTUAL="$(sha256sum "$DEST/three.min.js" | awk '{print $1}')"
if [ "$ACTUAL" != "$EXPECTED_SHA256" ]; then
  echo "DIGEST FAIL: three.min.js sha256 $ACTUAL != $EXPECTED_SHA256" >&2
  rm -f "$DEST/three.min.js"
  exit 1
fi
cat > "$DEST/README.txt" <<EOF
three.js ${VERSION} — MIT — https://github.com/mrdoob/three.js
Downloaded from ${BASE} by scripts/three/fetch_three.sh
sha256 three.min.js: ${ACTUAL}
EOF
echo "three.min.js $(wc -c < "$DEST/three.min.js") bytes, digest verified"

