"""اختبارات تمنع رجوع أخطاء مراجعة ٢٢ ديسمبر (حزمة 8.2.2).

كل اختبار هنا بيفشل لو الخطأ اللي اتصلح رجع تاني: تعارض قاعدة الشعار، مثال خطة لقطات
مش مطابق للـschema، ادعاء محرك مش موجود، إحالات معلقة، أو كود مكرر/ميت في البوابات.
"""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT, read, load  # noqa: E402

LOGO_FILES = (
    "SKILL.md",
    "assets/brand-tokens.json",
    "references/brand.md",
    "references/video-pipeline.md",
    "references/three-scene.md",
    "SOURCES.md",
)


class ReviewFixes(unittest.TestCase):
    # قاعدة الشعار: ذهبي على عاجي أساس في كل الملفات، ومفيش الصيغة القديمة
    def test_logo_rule_is_gold_on_ivory_everywhere(self):
        for rel in LOGO_FILES:
            text = read(rel)
            self.assertNotIn("كحلي على عاجي، عاجي على كحلي", text, "قاعدة قديمة في " + rel)
            self.assertNotIn("ممنوع ذهبي على عاجي", text, "قاعدة قديمة في " + rel)
        for rel in ("SKILL.md", "assets/brand-tokens.json", "references/brand.md",
                    "references/video-pipeline.md"):
            self.assertIn("ذهبي على عاجي", read(rel), rel)
        self.assertIn("ذهبي على فاتح", read("references/three-scene.md"))

    # القرار المفتوح القديم عن «نسخة كحلية ناقصة» اتقفل — ممنوع يرجع
    def test_no_stale_missing_navy_logo_claim(self):
        self.assertNotIn("نسخة الشعار الكحلي على العاجي مش موجودة", read("SKILL.md"))
        self.assertNotIn("تحت `missing`", read("SOURCES.md"))
        self.assertNotIn("missing.lockup-horizontal-navy", read("MIGRATION.md"))
        manifest = load("assets/brand/manifest.json")
        self.assertNotIn("missing", manifest)

    # مثال خطة اللقطات لازم يتحقق ضد الـschema بتاعه
    def test_shot_plan_example_matches_schema(self):
        schema = load("schemas/shot-plan.schema.json")
        example = load("schemas/examples/shot-plan.json")
        try:
            import jsonschema
        except ImportError:
            jsonschema = None
        if jsonschema is not None:
            jsonschema.validate(example, schema)
        self.assertEqual(set(schema["required"]) - set(example), set())
        allowed_shot = set(schema["properties"]["shots"]["items"]["properties"])
        for shot in example["shots"]:
            self.assertEqual(set(shot) - allowed_shot, set())
            for word in shot.get("words", []):
                self.assertEqual(set(word) - {"text", "at", "line", "size"}, set())
                self.assertGreaterEqual(word["size"], 1)
        self.assertGreater(example["totalFrames"], 0)
        self.assertEqual(example["totalFrames"], example["shots"][-1]["to"])

    # المحرك المذكور لازم يكون موجود فعلًا في الحزمة
    def test_engine_claim_is_backed_by_files(self):
        for rel in ("references/video-pipeline.md", "SOURCES.md", "references/dependencies.md"):
            self.assertNotIn("HyperFrames", read(rel), rel)
        text = read("references/video-pipeline.md")
        self.assertIn("Remotion", text)
        self.assertIn("scripts/video/motion.py", text)
        self.assertIn("Remotion", read("SOURCES.md"))
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "scripts/video/motion.py")))

    # بوابات الفيديو: قياس مزامنة واحد، وحد صوت ٢٤٥، ومفيش كود ميت
    def test_gates_single_sync_and_audio_floor(self):
        gates = read("scripts/video/gates.py")
        self.assertEqual(gates.count("import sync_check"), 1, "بلوك المزامنة مكرر")
        self.assertEqual(gates.count("sync_check.measure("), 1, "القياس بيتكرر")
        self.assertIn('g.get("audio_bitrate_min_kbps", 245)', gates)
        self.assertNotIn('"audio_bitrate_min_kbps", 128', gates)
        self.assertNotIn("min_text = min(", gates, "متغير مش مستخدم")

    # الإحالات في golden-ratio لازم تكون لمكان فيه الأرقام فعلًا
    def test_golden_ratio_references_resolve(self):
        text = read("references/golden-ratio.md")
        self.assertNotIn("المقاسات في `references/ui-ux.md`", text)
        self.assertIn("templates/remotion/config.json", text)
        self.assertNotIn("عرض الأعمدة من مضاعفات النسبة", text)
        layout = load("templates/remotion/config.json")["layout"]
        for key in ("caption_font_px", "caption_panel_px", "safe_margin_px", "mark_px"):
            self.assertIn(key, layout)

    # نضافة النصوص: مفيش ترقيم مزدوج ولا غلطة إملائية معروفة
    def test_reference_text_hygiene(self):
        for rel in ("references/team-roles.md", "references/brand.md", "SKILL.md"):
            self.assertNotIn("،.", read(rel), rel)
        self.assertNotIn("يتستخدم", read("references/brand.md"))
        self.assertNotIn("ممنوع خط رابع", read("references/ui-ux.md"))

    # عدّ بوابات الموافقة: خمس + موافقة نشر منفصلة، ومفيش لبس
    def test_approval_gates_wording(self):
        studio = read("references/studio-system.md")
        self.assertIn("بوابات الموافقة الخمس + موافقة نشر منفصلة", studio)
        self.assertIn("**موافقة منفصلة** للنشر", studio)
        self.assertIn("**موافقة منفصلة** للنشر", read("references/publishing-gates.md"))

    # حد النص في الفيلم = ٦٦px في كل موضع، ومفتاح واحد للحد
    def test_film_text_minimum_is_66px(self):
        pipeline = read("references/video-pipeline.md")
        self.assertNotIn("٣٠px", pipeline)
        self.assertIn("٦٦px", pipeline)
        golden = read("references/golden-ratio.md")
        self.assertIn("الحد الأدنى لنص الفيلم ٦٦px", golden)
        self.assertNotIn("أقل مقاس في السلم (٤١px) هو الحد الأدنى", golden)
        gates = load("templates/remotion/config.json")["gates"]
        self.assertEqual(gates["text_min_ratio_h"], 0.0344)
        self.assertNotIn("min_text_ratio_h", load("templates/remotion/config.json")["type"])
        self.assertIn('g.get("text_min_ratio_h", 0.0344)', read("scripts/video/gates.py"))

    # أقل نص في الواجهات = ١٤px (سلم الهوية)
    def test_ui_text_minimum_is_14px(self):
        ui = read("references/ui-ux.md")
        self.assertIn("نص أصغر من 14px", ui)
        self.assertNotIn("نص أصغر من 12px", ui)
        self.assertIn("أقل نص جسم 14", read("references/brand.md"))

    # الحزمة نضيفة من البايت كود، والفحص جوّاها مش برّاها
    def test_package_ships_no_bytecode(self):
        loose = []
        for base, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in {"node_modules", ".git"}]
            if os.path.basename(base) == "__pycache__":
                continue
            for name in files:
                if name.endswith(".pyc"):
                    loose.append(os.path.relpath(os.path.join(base, name), ROOT))
        self.assertEqual(loose, [], "بايت كود مش جوه __pycache__: %d ملف" % len(loose))
        ignore = os.path.join(ROOT, ".gitignore")
        self.assertTrue(os.path.isfile(ignore), "الحزمة مفيهاش .gitignore")
        text = open(ignore, encoding="utf-8").read()
        self.assertIn("__pycache__", text)
        self.assertIn("*.pyc", text)
        runner = read("tests/run_tests.sh")
        self.assertIn("__pycache__", runner)
        self.assertIn("*.pyc", runner)

    # المكتبة الخارجية مسجلة كتبعية، مش مسار مفترض
    def test_external_library_is_registered(self):
        self.assertIn("مكتبة مهارات خارجية", read("references/dependencies.md"))
        self.assertIn("مش جزء من الحزمة دي", read("references/video-pipeline.md"))


if __name__ == "__main__":
    unittest.main()

