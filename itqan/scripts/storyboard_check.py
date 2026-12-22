#!/usr/bin/env python3
"""بوابة الستوري بورد — قبل الرندر، مش بعده.

A storyboard is a contract between the writer and the motion producer, and it
is the cheap place to reject a film. This gate refuses a storyboard that:

  * misses a declared key, or is not valid JSON
  * has a shot whose subject is not the film's subject
  * has a caption that is a fragment, a colon, a question mark, or a single word
  * points at a plate that does not exist, or declares a stock plate
  * has a shot count or duration that does not add up
  * has no preview frames, or preview frames that do not exist
  * is not approved by the owner (only with --require-approval)

    python3 scripts/storyboard_check.py <job-dir>
    python3 scripts/storyboard_check.py <job-dir> --require-approval

Exit 0 = the storyboard may go forward, 1 = it may not, 2 = bad usage.
Prints one JSON report.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCHEMA = os.path.join(SKILL, "schemas", "storyboard.schema.json")
FILE = "storyboard.json"
DURATION_TOLERANCE = 0.06
MIN_CAPTION_WORDS = 3
CONTACT_SHEET_AFTER_SHOTS = 3
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def subject_covered(film_subject, shot_subject):
    """اللقطة لازم تعرض موضوع الفيلم: كلمة من الموضوع (٣ حروف أو أكتر) موجودة في نص اللقطة."""
    words = [w for w in re.split(r"[\s،,.\-–—/]+", film_subject) if len(w) >= 3]
    if not words:
        return False
    return any(w in shot_subject for w in words)


def check(job, require_approval):
    problems = []
    path = os.path.join(job, FILE)
    if not os.path.isfile(path):
        return ["الستوري بورد مش موجود: %s" % FILE]
    try:
        board = load(path)
    except ValueError as e:
        return ["ستوري بورد مش JSON صالح (%s)" % e]
    if not isinstance(board, dict):
        return ["ستوري بورد لازم يكون كائن JSON"]

    schema = load(SCHEMA)
    for key in schema.get("required") or []:
        if key not in board:
            problems.append("مفتاح ناقص: %s" % key)
    if problems:
        return problems

    film_subject = board.get("film_subject") or ""
    shots = board.get("shots") or []
    if not shots:
        problems.append("مفيش لقطات")
        return problems

    total = 0.0
    for i, shot in enumerate(shots, 1):
        where = "لقطة %s" % shot.get("index", i)
        for key in ("index", "seconds", "subject", "caption", "plate", "plate_source",
                    "motion", "transition", "voiceover_line"):
            if not shot.get(key) and shot.get(key) != 0:
                problems.append("%s: خانة ناقصة %s" % (where, key))
        if shot.get("index") != i:
            problems.append("%s: الترقيم مش متسلسل (المفروض %d)" % (where, i))
        seconds = shot.get("seconds") or 0
        try:
            total += float(seconds)
        except (TypeError, ValueError):
            problems.append("%s: المدة مش رقم" % where)
        subject = shot.get("subject") or ""
        if film_subject and subject and not subject_covered(film_subject, subject):
            problems.append("%s: الموضوع «%s» مش موضوع الفيلم «%s»" % (where, subject, film_subject))
        caption = shot.get("caption") or ""
        if caption:
            if any(ch in caption for ch in ":؛؟"):
                problems.append("%s: الكابشن فيه نقطتين أو استفهام" % where)
            if len(caption.split()) < MIN_CAPTION_WORDS:
                problems.append("%s: الكابشن كلمة مش جملة" % where)
        if shot.get("plate_source") == "stock":
            problems.append("%s: ستوك ممنوع (L8)" % where)
        plate = shot.get("plate") or ""
        if plate and not os.path.exists(os.path.join(job, plate)):
            problems.append("%s: اللوحة مش موجودة (%s)" % (where, plate))

    declared = board.get("total_seconds") or 0
    if abs(float(declared) - total) > DURATION_TOLERANCE:
        problems.append("المدة المعلنة %.2f مش مطابقة لمجموع اللقطات %.2f" % (float(declared), total))

    preview = board.get("preview") or {}
    frames = preview.get("frames") or []
    if not frames:
        problems.append("مفيش فريمات معاينة — الستوري بورد لازم يتشاف قبل الرندر")
    for frame in frames:
        if not os.path.exists(os.path.join(job, frame)):
            problems.append("فريم معاينة مش موجود: %s" % frame)
    if len(shots) > CONTACT_SHEET_AFTER_SHOTS and not preview.get("contact_sheet"):
        problems.append("أكتر من %d لقطات: لازم contact_sheet" % CONTACT_SHEET_AFTER_SHOTS)
    if preview.get("checked_by_eye") is not True:
        problems.append("محدش بص على الفريمات بعينه (checked_by_eye)")

    if require_approval:
        approved = board.get("approved") or {}
        if approved.get("by") != "owner":
            problems.append("الستوري بورد مش معتمد من المالك")
        elif not DATE_RE.match(str(approved.get("at") or "")):
            problems.append("تاريخ اعتماد المالك مش مكتوب")

    return problems


def main():
    ap = argparse.ArgumentParser(description="بوابة الستوري بورد قبل الرندر")
    ap.add_argument("job", help="مجلد المشروع")
    ap.add_argument("--require-approval", action="store_true",
                    help="ارفض لو المالك مش معتمد الستوري بورد (استخدمها قبل الرندر)")
    ap.add_argument("--json", action="store_true", help="اطبع التقرير JSON")
    a = ap.parse_args()
    if not os.path.isdir(a.job):
        print("مجلد المشروع مش موجود: %s" % a.job)
        return 2
    problems = check(a.job, a.require_approval)
    report = {"job": os.path.basename(os.path.abspath(a.job)),
              "gate": "storyboard", "require_approval": a.require_approval,
              "verdict": "FAIL" if problems else "PASS", "problems": problems}
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    elif problems:
        print("FAIL — الستوري بورد مايعديش:")
        for p in problems:
            print("  -", p)
    else:
        print("PASS — الستوري بورد سليم%s." % (" ومعتمد من المالك" if a.require_approval else ""))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
