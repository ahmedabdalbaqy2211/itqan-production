#!/usr/bin/env python3
"""سجل الرفض — رفض من غير قاعدة واختبار مابيتكتبش.

Every rejection that changes how we work has to name the rule it became and the
test that stops it coming back. This checks that the table in
references/rejections.md is real, and appends new rows in the same shape.

    python3 scripts/rejection_check.py check --file references/rejections.md
    python3 scripts/rejection_check.py add --file references/rejections.md \\
        --date 2026-12-23 --what "..." --words "..." --rule "..." \\
        --ref references/content-rules.md --test test_v9_limits

Exit 0 = the log is sound, 1 = a row is not, 2 = usage.
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
ROW_RE = re.compile(r"^\|\s*(R\d+)\s*\|(.*)\|\s*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HEADER = ("| # | التاريخ | اللي اترفض | كلامه / المصدر | القاعدة اللي اتولدت | المرجع | الاختبار |\n"
          "|---|---|---|---|---|---|---|\n")


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def test_exists(name):
    """الاختبار ممكن يكون ملف كامل أو دالة جوه ملف — الاتنين مقبولين لو موجودين فعلًا."""
    tests = os.path.join(SKILL, "tests")
    if not os.path.isdir(tests):
        return False
    if os.path.isfile(os.path.join(tests, name + ".py")):
        return True
    needle = re.compile(r"^\s*(?:def|class)\s+%s\b" % re.escape(name), re.M)
    for entry in os.listdir(tests):
        if not entry.endswith(".py"):
            continue
        with open(os.path.join(tests, entry), encoding="utf-8") as f:
            if needle.search(f.read()):
                return True
    return False


def check(path):
    if not os.path.isfile(path):
        return ["ملف السجل مش موجود: %s" % os.path.basename(path)]
    problems, rows = [], 0
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            m = ROW_RE.match(line)
            if not m:
                continue
            rows += 1
            rid = m.group(1)
            c = cells(line)
            if len(c) < 7:
                problems.append("%s: السطر ناقص أعمدة" % rid)
                continue
            date, what, words, rule, ref, test = c[1], c[2], c[3], c[4], c[5], c[6]
            if not DATE_RE.match(date):
                problems.append("%s: التاريخ مش YYYY-MM-DD" % rid)
            for name, value in (("اللي اترفض", what), ("كلامه", words), ("القاعدة", rule)):
                if not value:
                    problems.append("%s: %s فاضي" % (rid, name))
            ref_path = ref.strip("`")
            if ref_path and not os.path.isfile(os.path.join(SKILL, ref_path)):
                problems.append("%s: المرجع مش موجود (%s)" % (rid, ref_path))
            if test and not test_exists(test.strip("`")):
                problems.append("%s: الاختبار مش موجود (%s)" % (rid, test))
    if rows == 0 and not problems:
        problems.append("السجل فاضي — مفيش ولا رفض متسجل")
    return problems


def add(args):
    path = args.file
    if not os.path.isfile(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write("# سجل الرفض\n\n" + HEADER)
    with open(path, encoding="utf-8") as f:
        text = f.read()
    ids = [int(m) for m in re.findall(r"^\|\s*R(\d+)\s*\|", text, re.M)]
    rid = "R%d" % ((max(ids) + 1) if ids else 1)
    row = "| %s | %s | %s | %s | %s | `%s` | %s |\n" % (
        rid, args.date, args.what, args.words, args.rule, args.ref, args.test)
    with open(path, "a", encoding="utf-8") as f:
        f.write(row)
    problems = check(path)
    print("%s: اتضاف %s" % (path, rid))
    for p in problems:
        print("  -", p)
    return 1 if problems else 0


def main():
    ap = argparse.ArgumentParser(description="سجل الرفض")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--file", default=os.path.join("references", "rejections.md"))
    a = sub.add_parser("add")
    a.add_argument("--file", default=os.path.join("references", "rejections.md"))
    for name in ("date", "what", "words", "rule", "ref", "test"):
        a.add_argument("--" + name, required=True)
    args = ap.parse_args()
    path = args.file if os.path.isabs(args.file) else os.path.join(SKILL, args.file)
    if args.cmd == "add":
        return add(argparse.Namespace(**{**vars(args), "file": path}))
    problems = check(path)
    if problems:
        print("FAIL — السجل فيه مشاكل:")
        for p in problems:
            print("  -", p)
        return 1
    print("PASS — كل رفض في السجل له تاريخ وكلام ومرجع واختبار موجودين.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
