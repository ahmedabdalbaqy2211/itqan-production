#!/usr/bin/env python3
"""تجهيز مجلد شغل كامل من القالب.

Create a complete job folder from the template: remotion project, public
assets and fonts, vo/, audio/, out/, delivery/, plus the empty contracts that
the gates read. It never invents an approval: music approval and the manual QA
file are created as templates only.
"""
import argparse
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
TEMPLATE = os.path.join(SKILL, "templates", "remotion")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("job")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    job = os.path.abspath(a.job)
    rem = os.path.join(job, "remotion")
    if os.path.isdir(rem) and not a.force:
        print("REFUSED: %s already has a remotion/ folder (use --force)" % job, file=sys.stderr)
        return 2
    os.makedirs(job, exist_ok=True)
    shutil.copytree(TEMPLATE, rem, dirs_exist_ok=True)
    for d in ("vo", "audio", "out", "delivery"):
        os.makedirs(os.path.join(job, d), exist_ok=True)
    profile = {"voice": "Algieba", "tone_hz": 120, "approved": False,
               "approved_note": "approved=false لحد ما المالك يسمع الصوت ويأكد النبرة"}
    with open(os.path.join(job, "vo", "voice-profile.json"), "w", encoding="utf-8") as f:
        json.dump(profile, f, ensure_ascii=False, indent=2)
    with open(os.path.join(job, "audio", "music-approval.TEMPLATE.json"), "w", encoding="utf-8") as f:
        json.dump({"approved_by_user": None, "source": "", "license": ""}, f, ensure_ascii=False, indent=2)
    with open(os.path.join(job, "qa-manual.json"), "w", encoding="utf-8") as f:
        json.dump({"G4": {"pass": False, "note": ""}, "G5": {"pass": False, "note": ""},
                   "G6": {"pass": False, "note": ""}, "G7": {"pass": False, "note": ""},
                   "sync_offset_frames": None}, f, ensure_ascii=False, indent=2)
    with open(os.path.join(job, "DECISIONS.md"), "w", encoding="utf-8") as f:
        f.write("# قرارات المشروع\n\n| التاريخ | القرار | مصدره |\n|---|---|---|\n")
    print(json.dumps({"job": job, "remotion": rem,
                      "note": "voice-profile approved=false، وملف الموسيقى والبوابات اليدوية فاضيين عن قصد"},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

