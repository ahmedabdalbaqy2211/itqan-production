#!/usr/bin/env python3
"""فحص الاستوديو: نفس فحص خط الفيديو + عقود المشروع.

Studio preflight. It is a thin wrapper: the technical checks live in
scripts/video/preflight.py so there is exactly one config shape and one set of
rules. This module adds the project contracts (shot plan, props project,
publishing packs) on top.

    python3 scripts/studio/preflight.py <job-dir>
"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(os.path.dirname(HERE))
_VIDEO = os.path.join(SKILL, "scripts", "video", "preflight.py")


def _load_video():
    spec = importlib.util.spec_from_file_location("itqan_video_preflight", _VIDEO)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def validate_contracts(job):
    """Optional contracts: only checked when the file exists."""
    errors = []
    plan = os.path.join(job, "shot-plan.json")
    if os.path.isfile(plan):
        try:
            d = read(plan)
            scenes = d.get("scenes") or []
            if not scenes:
                errors.append("shot-plan.json has no scenes")
            for i, s in enumerate(scenes):
                for key in ("scene_id", "start_seconds", "end_seconds", "rights_status"):
                    if key not in s:
                        errors.append("shot-plan scene %d missing %s" % (i, key))
        except Exception as e:
            errors.append("invalid shot-plan.json: %s" % e)
    packs = os.path.join(job, "delivery", "platform-packs")
    if os.path.isdir(packs):
        for name in sorted(os.listdir(packs)):
            if not name.endswith(".json"):
                continue
            path = os.path.join(packs, name)
            try:
                d = read(path)
                for key in ("project_id", "platform", "publish_status"):
                    if key not in d:
                        errors.append("publishing pack %s missing %s" % (name, key))
                if d.get("publish_status") == "published" and d.get("publish_approved") is not True:
                    errors.append("publishing pack %s says published without publish_approved" % name)
            except Exception as e:
                errors.append("invalid publishing pack %s: %s" % (name, e))
    return errors


def validate(job):
    errors, warnings = _load_video().validate(job)
    if not errors:
        errors.extend(validate_contracts(job))
    return errors, warnings


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: preflight.py <job-dir>")
    errors, warnings = validate(os.path.abspath(sys.argv[1]))
    print(json.dumps({"pass": not errors, "errors": errors, "warnings": warnings},
                     ensure_ascii=False, indent=2))
    raise SystemExit(0 if not errors else 1)


if __name__ == "__main__":
    main()
