"""بوابة الهوية: كل قاعدة واختبارها."""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import brand_lint  # noqa: E402


def scan(text, surface="public"):
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
        f.write(text)
        path = f.name
    try:
        return brand_lint.scan_paths([path], surface=surface)
    finally:
        os.unlink(path)


class BrandLintTests(unittest.TestCase):
    def test_clean_public_file_passes(self):
        self.assertEqual(scan("<div style='background:#F4ECDA;color:#1B2B4B'>تشطيبات داخلية</div>"), [])

    def test_black_and_red_fail(self):
        self.assertTrue(scan("<div style='color:#000000'>x</div>"))
        self.assertTrue(scan("<div style='color:#E53935'>x</div>"))

    def test_superseded_palette_fails(self):
        self.assertTrue(any("ملغي" in p[3] for p in scan("<div style='color:#122C46'>x</div>")))

    def test_city_and_phone_fail(self):
        self.assertTrue(scan("<p>طنطا</p>"))
        self.assertTrue(scan("<p>٠١٠١٢٣٤٥٦٧٨</p>"))
        self.assertTrue(scan("<p>+20 101 234 5678</p>"))

    def test_claims_fail(self):
        self.assertTrue(scan("<p>معاينة مجانية</p>"))
        self.assertTrue(scan("<p>ضمان سنتين</p>"))
        self.assertTrue(scan("<p>خبرة ١٥ سنة</p>"))

    def test_service_listing_fails(self):
        self.assertTrue(scan("<p>جبس بورد ودهانات وسيراميك</p>"))

    def test_exclamation_in_arabic_fails_but_not_in_code(self):
        self.assertTrue(scan("<p>شغل عالي!</p>"))
        self.assertEqual(scan("<script>if(!paused){run()}</script>"), [])

    def test_internal_surface_skips_public_rules(self):
        self.assertEqual(scan("<p>الضمان ممنوع، وطنطا ممنوعة، والرقم 01012345678</p>",
                              surface="internal"), [])

    def test_on_screen_colon(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write("القاعدة: اللون عُرف مصنّع\n")
            path = f.name
        try:
            self.assertTrue(brand_lint.on_screen(path))
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()

