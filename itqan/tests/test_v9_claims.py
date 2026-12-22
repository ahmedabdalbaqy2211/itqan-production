"""فحص الادعاءات — الاختبارات اللي بتفشل لو رقم بلا مصدر عدّى.

The picture and sound gates never ask whether a sentence is true. These tests
build a script with numbers in it and assert the claims gate refuses to let an
unsourced number, or a source that does not resolve, reach the next stage.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT, load  # noqa: E402

CHECK = os.path.join(ROOT, "scripts", "claims_check.py")
JUDGE = os.path.join(ROOT, "scripts", "judge.py")

SCRIPT = """# سكريبت

المعجون بياخد يوم بدل يومين على الحيطة ٣ متر.
الوزرة بتحمي الحيطة من الماية.
سعر المتر ١٢٠ جنيه في التشغيلة.
"""


def run(cmd, args):
    return subprocess.run([sys.executable, cmd] + args, capture_output=True, text=True)


class ClaimsGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="claims-")
        self.job = os.path.join(self.tmp, "job")
        os.makedirs(self.job)
        self.write("script.md", SCRIPT)
        self.write("sources/catalog.txt", "كتالوج المصنع: المعجون بياخد يوم على ٣ متر.\nسعر المتر ١٢٠ جنيه.\n")
        self.claims = {"claims": [
            {"id": "C1", "text": "المعجون بياخد يوم بدل يومين على الحيطة ٣ متر",
             "source": {"kind": "file", "ref": "sources/catalog.txt",
                        "quote": "المعجون بياخد يوم على ٣ متر"}},
            {"id": "C2", "text": "سعر المتر ١٢٠ جنيه في التشغيلة",
             "source": {"kind": "owner", "ref": "أحمد في المكالمة",
                        "retrieved_at": "2026-12-20", "recorded_by": "assistant"}},
        ]}
        self.save()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, rel, text):
        path = os.path.join(self.job, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True) if os.path.dirname(path) else None
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def save(self):
        self.write("claims.json", json.dumps(self.claims, ensure_ascii=False))

    def fails(self):
        self.save()
        r = run(CHECK, [self.job, "--json"])
        self.assertEqual(r.returncode, 1, r.stdout)
        return r.stdout

    def passes(self):
        self.save()
        r = run(CHECK, [self.job, "--json"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return json.loads(r.stdout)

    def test_a_fully_sourced_script_passes(self):
        report = self.passes()
        self.assertEqual(report["verdict"], "PASS")
        self.assertEqual(report["stats"]["claims"], 2)

    def test_a_number_with_no_claim_fails(self):
        self.claims["claims"].pop()
        self.assertIn("بلا ادعاء", self.fails())

    def test_a_claim_that_is_not_in_the_script_fails(self):
        self.claims["claims"][0]["text"] = "حاجة مش موجودة في السكريبت خالص"
        self.assertIn("مش في السكريبت", self.fails())

    def test_a_missing_source_file_fails(self):
        os.unlink(os.path.join(self.job, "sources/catalog.txt"))
        self.assertIn("ملف المصدر مش موجود", self.fails())

    def test_a_quote_that_is_not_in_the_source_fails(self):
        self.claims["claims"][0]["source"]["quote"] = "الجملة دي مش في الكتالوج"
        self.assertIn("الاقتباس مش موجود", self.fails())

    def test_a_link_without_a_read_date_fails(self):
        self.claims["claims"][1]["source"] = {"kind": "url", "ref": "https://example.com/page"}
        self.assertIn("تاريخ قراءة", self.fails())

    def test_an_owners_words_without_who_recorded_them_fails(self):
        self.claims["claims"][1]["source"].pop("recorded_by")
        self.assertIn("اللي سجّله", self.fails())

    def test_missing_claims_file_fails(self):
        os.unlink(os.path.join(self.job, "claims.json"))
        r = run(CHECK, [self.job])
        self.assertEqual(r.returncode, 1)

    def test_the_schema_is_a_real_schema(self):
        schema = load("schemas/claims.schema.json")
        self.assertIn("$schema", schema)
        self.assertIn("properties", schema)
        self.assertIn("claims", schema["required"])

    def test_the_judge_blocks_the_script_stage_without_sources(self):
        self.write("hook.md", "# هوك\n\nالوزرة اللي بتحمي الحيطة.\n")
        self.write("fact-check.md", "# فحص\n\n- مصدر: كتالوج المصنع، تاريخ 2026-12-01\n")
        self.claims["claims"].pop()
        self.save()
        r = run(JUDGE, ["--stage", "03-script", "--project", self.job])
        self.assertEqual(r.returncode, 1)
        self.assertIn("بلا ادعاء", r.stdout)

    def test_the_judge_passes_the_script_stage_when_claims_resolve(self):
        self.write("hook.md", "# هوك\n\nالوزرة اللي بتحمي الحيطة.\n")
        self.write("fact-check.md", "# فحص\n\n- مصدر: كتالوج المصنع، تاريخ 2026-12-01\n")
        r = run(JUDGE, ["--stage", "03-script", "--project", self.job])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
