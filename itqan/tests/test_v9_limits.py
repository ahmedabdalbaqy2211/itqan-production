"""الحدود وعلامات الكلام الآلي — الاختبارات اللي بتمنع القايمة إنها تبقى كلام.

The limits file is only a limit if something enforces it and a test proves it.
The AI-tells list is only a review tool if the scanner and the list agree.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TESTS_DIR)
from helpers import ROOT, read, load  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "scripts"))
import ai_tells  # noqa: E402

TELLS = os.path.join(ROOT, "scripts", "ai_tells.py")


def run(args):
    return subprocess.run([sys.executable, TELLS] + args, capture_output=True, text=True)


class LimitsFile(unittest.TestCase):
    def setUp(self):
        self.limits = load("schemas/limits.json")["limits"]
        self.md = read("LIMITS.md")

    def test_markdown_and_machine_list_agree(self):
        ids_md = re.findall(r"\*\*(L\d+) —", self.md)
        ids_json = [l["id"] for l in self.limits]
        self.assertEqual(sorted(ids_json), sorted(ids_md),
                         "كل حد في الماكينة لازم يكون في LIMITS.md والعكس")
        self.assertEqual(len(ids_json), len(set(ids_json)), "رقم حد مكرر")
        self.assertEqual(len(ids_md), len(set(ids_md)), "رقم حد مكرر في الملف")

    def test_every_limit_headline_is_the_same_in_both_files(self):
        for limit in self.limits:
            self.assertTrue(limit.get("head"), "%s: مفيش عنوان" % limit["id"])
            match = re.search(r"\*\*%s — (.+?)\.\*\*" % limit["id"], self.md)
            self.assertTrue(match, "%s: مفيش سطر في LIMITS.md" % limit["id"])
            self.assertEqual(match.group(1).strip(), limit["head"],
                             "%s: العنوان مختلف بين الملفين" % limit["id"])

    def test_every_limit_names_an_enforcement_that_exists(self):
        for limit in self.limits:
            enforcement = limit.get("enforcement") or {}
            for key in ("script", "test", "doc"):
                self.assertTrue(enforcement.get(key), "%s: مفيش %s" % (limit["id"], key))
            script = os.path.join(ROOT, enforcement["script"])
            self.assertTrue(os.path.isfile(script),
                            "%s: السكربت %s مش موجود" % (limit["id"], enforcement["script"]))
            test_file = os.path.join(ROOT, "tests", enforcement["test"] + ".py")
            self.assertTrue(os.path.isfile(test_file),
                            "%s: الاختبار %s مش موجود" % (limit["id"], enforcement["test"]))
            doc = os.path.join(ROOT, enforcement["doc"])
            self.assertTrue(os.path.isfile(doc),
                            "%s: المرجع %s مش موجود" % (limit["id"], enforcement["doc"]))

    def test_every_limit_says_who_may_do_it(self):
        for limit in self.limits:
            self.assertIn(limit["autonomy"], ("forbidden", "owner-only"), limit["id"])
            self.assertTrue(limit["applies_to_stages"], "%s: مفيش مراحل" % limit["id"])

    def test_publishing_is_never_autonomous(self):
        l1 = next(l for l in self.limits if l["id"] == "L1")
        self.assertEqual(l1["autonomy"], "owner-only")
        self.assertIn("09-publish", l1["applies_to_stages"])
        self.assertIn("ماينشرش", l1["text"])
        self.assertIn("L1", self.md)


class AiTells(unittest.TestCase):
    def test_the_list_and_the_scanner_agree(self):
        doc = read("references/ai-tells-ar.md")
        for tid, label, _, _ in ai_tells.TELLS:
            self.assertIn(tid, doc, "%s مش في القايمة" % tid)
            self.assertIn(label, doc, "%s: العنوان مش زي القايمة" % tid)
        ids = [t[0] for t in ai_tells.TELLS]
        self.assertEqual(len(ids), len(set(ids)), "رقم علامة مكرر")

    def test_clean_egyptian_copy_passes(self):
        text = ("الوزرة بتحمي الحيطة من الماية. بتتقص على المقاس، وبتتركب على الحيطة "
                "من غير أي فراغ. لو الحيطة فيها رطوبة، الوزرة هي اللي هتستقبلها.\n")
        self.assertEqual(ai_tells.scan(text), [])

    def test_machine_copy_is_caught(self):
        text = ("في عالم التشطيبات، من المهم أن نلاحظ أن الجبس بيتأثر بشكل كبير. "
                "خلينا نغوص في التفاصيل. بالإضافة إلى ذلك، تم اختيار الخامة بعناية.\n")
        found = {f["tell"] for f in ai_tells.scan(text)}
        for tid in ("T1", "T2", "T5", "T9", "T8"):
            self.assertIn(tid, found, "%s مش اتلقطت" % tid)

    def test_a_percentage_without_a_source_is_flagged(self):
        found = {f["tell"] for f in ai_tells.scan("بيوفر لحد 70% من الوقت.\n")}
        self.assertIn("T13", found)

    def test_a_colon_inside_an_arabic_sentence_is_flagged(self):
        found = {f["tell"] for f in ai_tells.scan("السيراميك: أهم خامة\n")}
        self.assertIn("T15", found)

    def test_findings_carry_a_line_number_and_a_fix(self):
        findings = ai_tells.scan("سطر نضيف\n\nفي الختام، يمكن القول إن الشغل حلو.\n")
        self.assertTrue(findings)
        self.assertEqual(findings[0]["line"], 3)
        self.assertTrue(findings[0]["fix"])

    def test_cli_exit_codes(self):
        clean = run(["--text", "الوزرة بتحمي الحيطة. المقاس على الحيطة نفسها."])
        self.assertEqual(clean.returncode, 0, clean.stdout)
        dirty = run(["--text", "لا شك أن الجودة مهمة، ويجب عليك اختيار فني."])
        self.assertEqual(dirty.returncode, 1)
        empty = run([])
        self.assertEqual(empty.returncode, 2)

    def test_cli_reads_a_file(self):
        path = os.path.join(TESTS_DIR, "..", "references", "ai-tells-ar.md")
        r = run([path, "--json", "--max", "5"])
        report = json.loads(r.stdout)
        self.assertEqual(len(report["findings"]), 5)
        self.assertEqual(report["verdict"], "FAIL")


class RejectionLog(unittest.TestCase):
    def test_every_rejection_names_a_real_rule_and_test(self):
        check = os.path.join(ROOT, "scripts", "rejection_check.py")
        r = subprocess.run([sys.executable, check, "check",
                            "--file", os.path.join(ROOT, "references", "rejections.md")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_row_with_a_missing_test_is_refused(self):
        check = os.path.join(ROOT, "scripts", "rejection_check.py")
        tmp = tempfile.mkdtemp(prefix="rej-")
        path = os.path.join(tmp, "rejections.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write("# سجل\n\n| # | التاريخ | اللي اترفض | كلامه / المصدر | القاعدة اللي اتولدت | المرجع | الاختبار |\n"
                    "|---|---|---|---|---|---|---|\n"
                    "| R1 | 2026-12-23 | حاجة | «كلام» | قاعدة | `references/content-rules.md` | test_does_not_exist |\n")
        r = subprocess.run([sys.executable, check, "check", "--file", path],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("الاختبار مش موجود", r.stdout)

    def test_a_row_with_a_missing_reference_is_refused(self):
        check = os.path.join(ROOT, "scripts", "rejection_check.py")
        tmp = tempfile.mkdtemp(prefix="rej-")
        path = os.path.join(tmp, "rejections.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write("# سجل\n\n| # | التاريخ | اللي اترفض | كلامه / المصدر | القاعدة اللي اتولدت | المرجع | الاختبار |\n"
                    "|---|---|---|---|---|---|---|\n"
                    "| R1 | 2026-12-23 | حاجة | «كلام» | قاعدة | `references/nowhere.md` | test_v9_limits |\n")
        r = subprocess.run([sys.executable, check, "check", "--file", path],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("المرجع مش موجود", r.stdout)

    def test_a_row_without_a_date_is_refused(self):
        check = os.path.join(ROOT, "scripts", "rejection_check.py")
        tmp = tempfile.mkdtemp(prefix="rej-")
        path = os.path.join(tmp, "rejections.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write("# سجل\n\n| # | التاريخ | اللي اترفض | كلامه / المصدر | القاعدة اللي اتولدت | المرجع | الاختبار |\n"
                    "|---|---|---|---|---|---|---|\n"
                    "| R1 | ٢٣ ديسمبر | حاجة | «كلام» | قاعدة | `references/content-rules.md` | test_v9_limits |\n")
        r = subprocess.run([sys.executable, check, "check", "--file", path],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("التاريخ", r.stdout)


if __name__ == "__main__":
    unittest.main()
