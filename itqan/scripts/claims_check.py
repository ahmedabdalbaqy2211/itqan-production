#!/usr/bin/env python3
"""فحص الادعاءات — كل رقم في السكريبت له سطر في claims.json ومصدر بيتحل.

The gates measure picture, sound and identity. None of them asks whether a
sentence in the film is true. This one does, mechanically:

  * every line of the script that carries a number or a percentage must be
    covered by a claim in claims.json whose text appears in that line
  * every claim's source must resolve: a file in the project that really
    contains the quoted words, a link with the date it was read, or the owner's
    own words with who recorded them and when
  * a claim that covers nothing in the script is an orphan and fails

    python3 scripts/claims_check.py <job-dir> [--script script.md] [--claims claims.json]

Exit 0 = every claim is sourced and every number is claimed, 1 = not, 2 = usage.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCHEMA = os.path.join(SKILL, "schemas", "claims.schema.json")
NUMBER_RE = re.compile(r"[0-9٠-٩]|[%٪]")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")
KINDS = ("file", "url", "owner")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def source_resolves(job, source):
    kind = (source or {}).get("kind")
    ref = str((source or {}).get("ref") or "").strip()
    if kind not in KINDS:
        return False, "نوع المصدر مش معروف: %s" % kind
    if not ref:
        return False, "المصدر من غير مرجع"
    if kind == "file":
        path = ref if os.path.isabs(ref) else os.path.join(job, ref)
        if not os.path.isfile(path):
            return False, "ملف المصدر مش موجود: %s" % ref
        quote = str(source.get("quote") or "").strip()
        if not quote:
            return False, "مفيش اقتباس من الملف: %s" % ref
        if quote not in read(path):
            return False, "الاقتباس مش موجود في %s" % ref
        return True, "ملف واقتباس مطابق"
    if kind == "url":
        if not ref.startswith("https://"):
            return False, "اللينك لازم https://"
        if not DATE_RE.match(str(source.get("retrieved_at") or "")):
            return False, "لينك من غير تاريخ قراءة"
        return True, "لينك بتاريخ قراءة"
    if not DATE_RE.match(str(source.get("retrieved_at") or "")):
        return False, "كلام المالك من غير تاريخ"
    if not str(source.get("recorded_by") or "").strip():
        return False, "كلام المالك من غير اللي سجّله"
    return True, "كلام المالك مسجّل"


def check(job, script_rel="script.md", claims_rel="claims.json"):
    problems = []
    script_path = os.path.join(job, script_rel)
    claims_path = os.path.join(job, claims_rel)
    if not os.path.isfile(script_path):
        return ["السكريبت مش موجود: %s" % script_rel], {}
    if not os.path.isfile(claims_path):
        return ["ملف الادعاءات مش موجود: %s" % claims_rel], {}
    try:
        data = load(claims_path)
    except ValueError as e:
        return ["claims.json مش JSON صالح (%s)" % e], {}
    claims = data.get("claims") if isinstance(data, dict) else None
    if not isinstance(claims, list) or not claims:
        return ["claims.json مفيهوش قايمة claims"], {}

    script = read(script_path)
    lines = script.splitlines()
    ids = set()
    covered_lines = set()
    stats = {"claims": len(claims), "numbered_lines": 0, "covered": 0}

    for claim in claims:
        if not isinstance(claim, dict):
            problems.append("ادعاء مش كائن JSON")
            continue
        cid = str(claim.get("id") or "").strip()
        text = str(claim.get("text") or "").strip()
        if not cid:
            problems.append("ادعاء من غير رقم")
            continue
        if cid in ids:
            problems.append("%s: رقم مكرر" % cid)
        ids.add(cid)
        if not text:
            problems.append("%s: مفيش نص للادعاء" % cid)
            continue
        if text not in script:
            problems.append("%s: الادعاء مش في السكريبت — «%s»" % (cid, text[:40]))
            continue
        for i, line in enumerate(lines, 1):
            if text in line:
                covered_lines.add(i)
        ok, why = source_resolves(job, claim.get("source") or {})
        if not ok:
            problems.append("%s: %s" % (cid, why))

    for i, line in enumerate(lines, 1):
        if not NUMBER_RE.search(line):
            continue
        stats["numbered_lines"] += 1
        if i in covered_lines:
            stats["covered"] += 1
        else:
            problems.append("سطر %d فيه رقم بلا ادعاء: «%s»" % (i, line.strip()[:60]))
    return problems, stats


def main():
    ap = argparse.ArgumentParser(description="فحص الادعاءات في السكريبت")
    ap.add_argument("job")
    ap.add_argument("--script", default="script.md")
    ap.add_argument("--claims", default="claims.json")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not os.path.isdir(a.job):
        print("مجلد المشروع مش موجود: %s" % a.job)
        return 2
    problems, stats = check(a.job, a.script, a.claims)
    report = {"gate": "claims", "verdict": "FAIL" if problems else "PASS",
              "stats": stats, "problems": problems}
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    elif problems:
        print("FAIL — الادعاءات مش مسنودة:")
        for p in problems:
            print("  -", p)
    else:
        print("PASS — كل رقم في السكريبت له ادعاء، وكل ادعاء له مصدر بيتحل.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
