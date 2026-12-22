#!/usr/bin/env bash
# Run every test that does not need a render engine: python contracts + shell suites.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE/.."

# بوابة التغليف: الحزمة المفكوكة لازم تكون نضيفة من __pycache__ و*.pyc
if find . \( -name '__pycache__' -o -name '*.pyc' \) | grep -q .; then
  echo "FAIL: الحزمة فيها __pycache__ أو .pyc — التغليف لازم يستثنيهم" >&2
  find . \( -name '__pycache__' -o -name '*.pyc' \) | head -5 >&2
  exit 1
fi
echo "package clean: مفيش بايت كود متغلّف"

export PYTHONDONTWRITEBYTECODE=1
python3 -m unittest discover -s tests -p 'test_*.py' -v
echo "== integration (render simulated) =="
bash tests/test_runner_integration.sh
echo "== self check =="
python3 scripts/verify_skill.py >/dev/null && echo "verify_skill: PASS"

