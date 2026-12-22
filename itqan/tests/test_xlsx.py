"""الشيت: عدد الأعمدة، صف الملاحظات، ومقارنة القيم المحسوبة."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPT = os.path.join(ROOT, "scripts", "xlsx", "build_xlsx.py")

try:
    import openpyxl  # noqa: F401
    HAVE = True
except ImportError:
    HAVE = False

SPEC = {
    "title": "عرض سعر", "rtl": True,
    "sheets": [{
        "name": "البنود",
        "columns": [{"header": "البند", "width": 28}, {"header": "الكمية", "width": 10},
                    {"header": "سعر الوحدة", "width": 14}, {"header": "الإجمالي", "width": 14}],
        "rows": [["جبس بورد", 120, 85, "=B2*C2"], ["دهان", 250, 35, "=B3*C3"]],
        "totals": {"label": "الإجمالي", "formula": "=SUM(D2:D3)"},
        "notes": "الأسعار قبل الضريبة",
    }],
}


@unittest.skipUnless(HAVE, "openpyxl is not available")
class XlsxTests(unittest.TestCase):
    def run_build(self, spec):
        d = tempfile.mkdtemp()
        sp = os.path.join(d, "spec.json")
        out = os.path.join(d, "out.xlsx")
        json.dump(spec, open(sp, "w", encoding="utf-8"), ensure_ascii=False)
        r = subprocess.run([sys.executable, SCRIPT, "--spec", sp, "--out", out],
                           capture_output=True, text=True)
        return r, out

    def test_builds_and_writes_notes_row(self):
        r, out = self.run_build(SPEC)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        wb = openpyxl.load_workbook(out)
        ws = wb["البنود"]
        values = [c.value for row in ws.iter_rows() for c in row]
        self.assertIn("الأسعار قبل الضريبة", values)

    def test_column_count_mismatch_is_refused(self):
        spec = json.loads(json.dumps(SPEC))
        spec["sheets"][0]["rows"].append(["ناقص", 1])
        r, _ = self.run_build(spec)
        self.assertEqual(r.returncode, 4)
        self.assertIn("SPEC FAIL", r.stderr)

    def test_reports_mismatches_field(self):
        r, _ = self.run_build(SPEC)
        report = json.loads(r.stdout)
        self.assertIn("mismatches", report)
        self.assertEqual(report["mismatches"], [])


if __name__ == "__main__":
    unittest.main()

