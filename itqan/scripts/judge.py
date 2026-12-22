#!/usr/bin/env python3
"""الحكم بين المراحل — مستقل، بيفشل مقفول، ومابيصلّحش حاجة.

The judge that stands between stages. It reads what one role produced and
decides whether the next role may start. It never edits an artifact, never
publishes, and never passes a stage it cannot prove:

  * a declared output that is missing, empty or unreadable is a FAIL
  * a JSON artifact that does not parse, or misses a required key, is a FAIL
  * an unresolved placeholder ({{...}}, TODO, FIXME, TBD) is a FAIL
  * a claim whose source does not resolve, or a number with no claim, is a FAIL
  * a stage that needs the owner's approval without a matching entry in
    approvals.json is a FAIL
  * the role that produced a stage may not judge it (--actor)
  * anything the judge cannot read (missing contracts, unknown stage) is a FAIL

    python3 scripts/judge.py --stage 04-storyboard --project <job-dir>
    python3 scripts/judge.py --stage 04-storyboard --project <job-dir> --record

Exit 0 = PASS, 1 = FAIL, 2 = bad usage. Prints one JSON verdict.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import claims_check  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
CONTRACTS = os.path.join(SKILL, "schemas", "stage-contracts.json")
APPROVALS = "approvals.json"
VERDICTS = "judge-verdicts.jsonl"
PLACEHOLDERS = ("{{", "}}", "TODO", "FIXME", "TBD", "___")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def probe_media(path):
    """Media must exist and, when ffprobe is installed, must decode."""
    if not shutil.which("ffprobe"):
        return True, "ffprobe مش متاح — اتحقق من الوجود والحجم بس"
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "json", path], capture_output=True, text=True)
    if r.returncode != 0:
        return False, "ffprobe رفض الملف"
    try:
        dur = float((json.loads(r.stdout or "{}").get("format") or {}).get("duration") or 0)
    except (TypeError, ValueError):
        return False, "مدة الملف مش مقروءة"
    if dur <= 0:
        return False, "المدة صفر"
    return True, "%.2f ثانية" % dur


def check_markdown(path, spec):
    if not os.path.isfile(path):
        return False, "الملف مش موجود"
    text = read_text(path)
    if len(text.strip()) < 40:
        return False, "الملف فاضي أو أقصر من ٤٠ حرف"
    for phrase in spec.get("must_contain") or []:
        if phrase not in text:
            return False, "ناقص فيه: %s" % phrase
    for mark in PLACEHOLDERS:
        if mark in text:
            return False, "فيه مكان فاضي لسه (%s)" % mark
    return True, "%d حرف" % len(text)


def check_json_artifact(path, spec):
    if not os.path.isfile(path):
        return False, "الملف مش موجود"
    try:
        data = load_json(path)
    except ValueError as e:
        return False, "مش JSON صالح (%s)" % e
    schema_rel = spec.get("schema")
    if schema_rel:
        schema_path = os.path.join(SKILL, schema_rel)
        if not os.path.isfile(schema_path):
            return False, "الـschema المعلن مش موجود: %s" % schema_rel
        required = load_json(schema_path).get("required") or []
        if isinstance(data, dict):
            missing = [k for k in required if k not in data]
            if missing:
                return False, "مفاتيح ناقصة: %s" % ", ".join(missing)
    return True, "JSON سليم"


def check_media(path):
    if not os.path.isfile(path):
        return False, "الملف مش موجود"
    if os.path.getsize(path) == 0:
        return False, "حجم الملف صفر"
    return probe_media(path)


def check_dir(path):
    if not os.path.isdir(path):
        return False, "المجلد مش موجود"
    n = sum(len(files) for _, _, files in os.walk(path))
    if n == 0:
        return False, "المجلد فاضي"
    return True, "%d ملف" % n


def check_ledger(path):
    if not os.path.isfile(path):
        return False, "السجل مش موجود"
    rows, bad = 0, []
    for i, line in enumerate(read_text(path).splitlines(), 1):
        if not line.strip():
            continue
        rows += 1
        try:
            entry = json.loads(line)
        except ValueError:
            bad.append(i)
            continue
        for key in ("project_id", "platform", "post_url", "published_at"):
            if not entry.get(key):
                bad.append(i)
                break
    if bad:
        return False, "سطور مش مكتملة: %s" % ", ".join(str(b) for b in bad[:5])
    if rows == 0:
        return False, "السجل فاضي — مفيش سطر نشر واحد"
    return True, "%d سطر" % rows


CHECKERS = {
    "markdown": lambda p, s: check_markdown(p, s),
    "json": check_json_artifact,
    "media": lambda p, s: check_media(p),
    "dir": lambda p, s: check_dir(p),
    "ledger": lambda p, s: check_ledger(p),
}


def owner_approved(project, stage_id):
    """سطر اعتماد المالك: هو بيوافق في الكلام، والمساعد بيسجّل السطر.

    The owner approves in conversation; the assistant records the line. The
    line must say who approved, when, what exactly was approved, and who wrote
    the line — an approval nobody can trace is not an approval.
    """
    path = os.path.join(project, APPROVALS)
    if not os.path.isfile(path):
        return False, "مفيش approvals.json في المشروع"
    try:
        data = load_json(path)
    except ValueError:
        return False, "approvals.json مش JSON صالح"
    entries = data.get("approvals") if isinstance(data, dict) else data
    if not isinstance(entries, list):
        return False, "approvals.json مفيهوش قايمة approvals"
    for e in entries:
        if not isinstance(e, dict) or e.get("stage") != stage_id:
            continue
        if e.get("decision") != "approved":
            continue
        if e.get("by") != "owner":
            continue
        if not re.match(r"^\d{4}-\d{2}-\d{2}", str(e.get("at") or "")):
            continue
        if not str(e.get("recorded_by") or "").strip():
            continue
        if not str(e.get("what") or "").strip():
            continue
        return True, "اعتماد المالك بتاريخ %s، سجّله %s" % (e["at"], e["recorded_by"])
    return False, "مفيش اعتماد مالك مسجّل للمرحلة %s (لازم by وat وrecorded_by وwhat)" % stage_id


def judge(args):
    reasons, artifacts = [], []
    if not os.path.isfile(args.contracts):
        return False, ["عقد المراحل مش موجود: %s" % args.contracts], []
    try:
        contracts = load_json(args.contracts)
    except ValueError as e:
        return False, ["عقد المراحل مش JSON صالح (%s)" % e], []
    stage = next((s for s in contracts.get("stages") or [] if s.get("id") == args.stage), None)
    if stage is None:
        known = ", ".join(s.get("id", "?") for s in contracts.get("stages") or [])
        return False, ["مرحلة مش معروفة: %s (المعروف: %s)" % (args.stage, known)], []

    if args.actor and args.actor == stage.get("role"):
        return False, ["قاعدة الفصل: %s نفّذ المرحلة دي ومايقدرش يحكم عليها" % args.actor], []

    if not os.path.isdir(args.project):
        return False, ["مجلد المشروع مش موجود: %s" % args.project], []

    for spec in stage.get("outputs") or []:
        rel = spec.get("artifact")
        path = os.path.join(args.project, rel)
        kind = spec.get("type")
        if kind == "claims":
            problems_c, stats = claims_check.check(args.project, spec.get("script", "script.md"), rel)
            ok = not problems_c
            why = ("%d ادعاء، %d سطر فيه رقم، كله متغطي" % (stats.get("claims", 0), stats.get("numbered_lines", 0))
                   if ok else problems_c[0])
            artifacts.append({"artifact": rel, "type": kind, "ok": ok, "detail": why,
                              "sha256": sha256(path) if os.path.isfile(path) else None})
            if not ok:
                reasons.extend("%s: %s" % (rel, p) for p in problems_c[:5])
            continue
        checker = CHECKERS.get(kind)
        if checker is None:
            ok, why = False, "نوع مخرج مش معروف: %s" % kind
        else:
            ok, why = checker(path, spec)
        artifacts.append({"artifact": rel, "type": kind, "ok": ok, "detail": why,
                          "sha256": sha256(path) if ok and os.path.isfile(path) else None})
        if not ok:
            reasons.append("%s: %s" % (rel, why))

    if stage.get("approval") == "owner":
        ok, why = owner_approved(args.project, stage["id"])
        if not ok:
            reasons.append(why)
        else:
            artifacts.append({"artifact": APPROVALS, "type": "approval", "ok": True,
                              "detail": why, "sha256": sha256(os.path.join(args.project, APPROVALS))})

    return (not reasons), reasons, artifacts


def main():
    ap = argparse.ArgumentParser(description="الحكم بين المراحل — fail-closed")
    ap.add_argument("--stage", required=True, help="معرّف المرحلة من schemas/stage-contracts.json")
    ap.add_argument("--project", required=True, help="مجلد المشروع")
    ap.add_argument("--contracts", default=CONTRACTS)
    ap.add_argument("--actor", default="", help="مين اللي بيطلب الحكم (لو نفس دور المرحلة، الحكم بيرفض)")
    ap.add_argument("--record", action="store_true", help="اكتب الحكم في judge-verdicts.jsonl")
    a = ap.parse_args()

    ok, reasons, artifacts = judge(a)
    verdict = {
        "stage": a.stage,
        "verdict": "PASS" if ok else "FAIL",
        "reasons": reasons,
        "artifacts": artifacts,
        "judged_by": "judge",
        "judged_at": datetime.datetime.now().astimezone().replace(microsecond=0).isoformat(),
    }
    if a.record and os.path.isdir(a.project):
        with open(os.path.join(a.project, VERDICTS), "a", encoding="utf-8") as f:
            f.write(json.dumps(verdict, ensure_ascii=False) + "\n")
    print(json.dumps(verdict, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
