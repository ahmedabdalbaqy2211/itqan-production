#!/usr/bin/env python3
"""سجل النشر — بعد النشر، مش قبله.

The post-publish ledger. Publishing is the one step that leaves the machine, so
it gets a record that outlives the session: what went out, where, when, under
which owner approval, and what still has to be checked after it.

    python3 scripts/publish_ledger.py append --ledger <job>/publish-ledger.jsonl \\
        --entry entry.json [--pack platform-packs/instagram.json]

    python3 scripts/publish_ledger.py verify --ledger <job>/publish-ledger.jsonl \\
        [--packs <job>/platform-packs] [--due]

append refuses:
  * an entry that misses a required field or has a bad value
  * an entry whose publishing pack is not approved (final_video_approved or
    publish_approved false) — L1
  * a second publish of the same project on the same platform (L2: no silent
    re-publish; the owner decides)
  * an entry whose approval is not the owner's, with a date

verify fails on a broken line, on a published pack with no ledger line, and
--due lists entries whose post-publish check is overdue.

Exit 0 = ok, 1 = refused or broken, 2 = bad usage.
"""
import argparse
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCHEMA = os.path.join(SKILL, "schemas", "publish-ledger.schema.json")
REQUIRED = ("project_id", "platform", "post_url", "published_at", "media_sha256",
            "approval", "checks_after", "monitor")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_ledger(path):
    entries, broken = [], []
    if not os.path.isfile(path):
        return entries, broken
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                entries.append(json.loads(line))
            except ValueError:
                broken.append(i)
    return entries, broken


def validate(entry, pack=None):
    problems = []
    if not isinstance(entry, dict):
        return ["السطر لازم يكون كائن JSON"]
    for key in REQUIRED:
        if not entry.get(key):
            problems.append("خانة ناقصة: %s" % key)
    if problems:
        return problems
    if entry["platform"] not in ("instagram", "tiktok", "youtube", "facebook"):
        problems.append("منصة مش معروفة: %s" % entry["platform"])
    if not str(entry["post_url"]).startswith("https://"):
        problems.append("اللينك لازم يبدأ بـ https://")
    if not DATE_RE.match(str(entry["published_at"])):
        problems.append("published_at لازم يبدأ بتاريخ YYYY-MM-DD")
    if not SHA_RE.match(str(entry["media_sha256"])):
        problems.append("media_sha256 لازم يكون بصمة sha256 كاملة")
    approval = entry.get("approval") or {}
    if approval.get("by") != "owner":
        problems.append("الاعتماد لازم يكون من المالك (L1)")
    if not DATE_RE.match(str(approval.get("at") or "")):
        problems.append("تاريخ اعتماد المالك مش مكتوب")
    monitor = entry.get("monitor") or {}
    if monitor.get("status") not in ("pending", "done", "stopped"):
        problems.append("حالة المتابعة مش معروفة: %s" % monitor.get("status"))
    for check in entry.get("checks_after") or []:
        if not isinstance(check, dict) or not all(check.get(k) for k in ("at", "what", "result")):
            problems.append("سطر متابعة ناقص (لازم at وwhat وresult)")
    if pack is not None:
        if pack.get("final_video_approved") is not True:
            problems.append("الفيديو النهائي مش معتمد في حزمة النشر (L1)")
        if pack.get("publish_approved") is not True:
            problems.append("النشر نفسه مش معتمد في حزمة النشر (L1)")
        if pack.get("platform") and pack.get("platform") != entry["platform"]:
            problems.append("المنصة في السطر مش زي الحزمة (%s ≠ %s)"
                            % (entry["platform"], pack.get("platform")))
        if pack.get("project_id") and pack.get("project_id") != entry["project_id"]:
            problems.append("المشروع في السطر مش زي الحزمة")
    return problems


def cmd_append(a):
    try:
        entry = load(a.entry)
    except (OSError, ValueError) as e:
        print("FAIL — مفيش سطر صالح: %s" % e)
        return 1
    pack = None
    if a.pack:
        try:
            pack = load(a.pack)
        except (OSError, ValueError) as e:
            print("FAIL — حزمة النشر مش مقروءة: %s" % e)
            return 1
    problems = validate(entry, pack)
    entries, broken = read_ledger(a.ledger)
    if broken:
        problems.append("السجل فيه سطور مش JSON قبل كده: %s" % ", ".join(str(b) for b in broken[:5]))
    for old in entries:
        if old.get("project_id") != entry.get("project_id"):
            continue
        if old.get("platform") != entry.get("platform"):
            continue
        if old.get("post_url") == entry.get("post_url"):
            problems.append("النشر ده متسجل قبل كده — مش هنكرره")
        else:
            problems.append("فيه نشر تاني لنفس المشروع على نفس المنصة — إعادة النشر قرار مالك (L2)")
    if problems:
        print(json.dumps({"verdict": "FAIL", "problems": problems}, ensure_ascii=False, indent=1))
        return 1
    entry.setdefault("checks_after", [])
    entry.setdefault("monitor", {"next_check_at": None, "status": "pending"})
    with open(a.ledger, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(json.dumps({"verdict": "PASS", "appended": True,
                      "project_id": entry["project_id"], "platform": entry["platform"],
                      "ledger": os.path.basename(a.ledger)}, ensure_ascii=False, indent=1))
    return 0


def cmd_verify(a):
    problems = []
    entries, broken = read_ledger(a.ledger)
    if broken:
        problems.append("سطور مش JSON: %s" % ", ".join(str(b) for b in broken[:5]))
    if not entries and not problems:
        problems.append("السجل فاضي أو مش موجود")
    seen = set()
    for i, entry in enumerate(entries, 1):
        for p in validate(entry):
            problems.append("سطر %d: %s" % (i, p))
        key = (entry.get("project_id"), entry.get("platform"))
        if key in seen:
            problems.append("سطر %d: نفس المشروع والمنصة مسجلين مرتين" % i)
        seen.add(key)

    if a.packs and os.path.isdir(a.packs):
        for name in sorted(os.listdir(a.packs)):
            if not name.endswith(".json"):
                continue
            try:
                pack = load(os.path.join(a.packs, name))
            except ValueError:
                problems.append("حزمة مش JSON: %s" % name)
                continue
            if pack.get("publish_status") != "published":
                continue
            if (pack.get("project_id"), pack.get("platform")) not in seen:
                problems.append("حزمة منشورة بلا سطر في السجل: %s" % name)

    due = []
    today = datetime.date.today()
    for entry in entries:
        monitor = entry.get("monitor") or {}
        if monitor.get("status") != "pending":
            continue
        when = str(monitor.get("next_check_at") or "")
        if not DATE_RE.match(when):
            due.append({"project_id": entry.get("project_id"), "platform": entry.get("platform"),
                        "reason": "مفيش تاريخ فحص جاي"})
            continue
        try:
            day = datetime.date.fromisoformat(when[:10])
        except ValueError:
            due.append({"project_id": entry.get("project_id"), "platform": entry.get("platform"),
                        "reason": "تاريخ الفحص مش مفهوم"})
            continue
        if day <= today:
            due.append({"project_id": entry.get("project_id"), "platform": entry.get("platform"),
                        "due_at": when})

    report = {"ledger": os.path.basename(a.ledger), "entries": len(entries),
              "verdict": "FAIL" if problems else "PASS", "problems": problems}
    if a.due:
        report["due"] = due
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 1 if problems else 0


def main():
    ap = argparse.ArgumentParser(description="سجل النشر بعد النشر")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ap_a = sub.add_parser("append", help="سجّل نشر حصل")
    ap_a.add_argument("--ledger", required=True)
    ap_a.add_argument("--entry", required=True, help="ملف JSON فيه سطر النشر")
    ap_a.add_argument("--pack", default="", help="حزمة النشر اللي اتنشرت منها")
    ap_v = sub.add_parser("verify", help="افحص السجل والحزم")
    ap_v.add_argument("--ledger", required=True)
    ap_v.add_argument("--packs", default="", help="مجلد platform-packs")
    ap_v.add_argument("--due", action="store_true", help="اعرض الفحوصات اللي استحقت")
    a = ap.parse_args()
    if a.cmd == "append":
        return cmd_append(a)
    return cmd_verify(a)


if __name__ == "__main__":
    sys.exit(main())
