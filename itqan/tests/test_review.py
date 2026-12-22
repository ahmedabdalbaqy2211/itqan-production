"""الـ٦٢ مشكلة من المراجعة النقدية — كل بند واختباره.

Each test fails on the old behaviour and passes on the fixed package.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "video"))
from helpers import read, load, make_job, write_json, BRAND_PACK  # noqa: E402
import brand_lint  # noqa: E402
import palette_check  # noqa: E402

PREFLIGHT = os.path.join(ROOT, "scripts", "video", "preflight.py")
VERIFY = os.path.join(ROOT, "scripts", "verify_skill.py")
BUILD_SCENE = os.path.join(ROOT, "scripts", "three", "build_scene.py")
SCAFFOLD = os.path.join(ROOT, "scripts", "scaffold_job.py")


def lint_paths(paths, surface="public"):
    return brand_lint.scan_paths(paths, surface=surface)


class ReviewP0(unittest.TestCase):
    # ٩ — التايم لاين JSON صافي والـpreflight بيقراه
    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")
    def test_issue_9_timeline_is_json_and_preflight_reads_it(self):
        tl = load("templates/remotion/src/timeline.json")
        self.assertIn("shots", tl)
        with tempfile.TemporaryDirectory() as d:
            job = make_job(d)
            r = subprocess.run([sys.executable, PREFLIGHT, job], capture_output=True, text=True)
            out = json.loads(r.stdout)
            self.assertFalse(any("invalid job metadata" in e for e in out["errors"]), out["errors"])
            self.assertTrue(out["pass"], out["errors"])

    # ١٠ — الشعار في المشهد مش مخفي
    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")
    def test_issue_10_scene_logo_is_visible(self):
        with tempfile.TemporaryDirectory() as d:
            spec = os.path.join(d, "scene.json")
            shutil.copy(os.path.join(ROOT, "assets/logo/octagon-240.png"),
                        os.path.join(d, "octagon-240.png"))
            write_json(spec, {"title": "t", "background": "#1B2B4B", "logo": "octagon-240.png"})
            out = os.path.join(d, "scene.html")
            r = subprocess.run([sys.executable, BUILD_SCENE, "--spec", spec, "--out", out,
                                "--inline-three"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            html = open(out, encoding="utf-8").read()
            rule = re.search(r"#brandlogo\{[^}]*\}", html).group(0)
            self.assertIn("display:block", rule)
            self.assertNotIn("display:none", rule)
            self.assertIn('src="octagon-240.png"', html)

    # ١٨ — الفحص بيغطي out/ و delivery/
    def test_issue_18_out_and_delivery_are_scanned(self):
        with tempfile.TemporaryDirectory() as d:
            for sub in ("out", "delivery"):
                os.makedirs(os.path.join(d, sub))
                open(os.path.join(d, sub, "page.html"), "w", encoding="utf-8").write(
                    "<p>طنطا</p><p>01012345678</p><p>ضمان</p>")
            problems = lint_paths([d])
            self.assertGreaterEqual(len(problems), 6, problems)

    # ١٩ + ٥٥ — اللون برة الباليت والباليت القديمة = خطأ
    def test_issue_19_off_palette_is_error(self):
        with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
            f.write('<div style="color:#F6F0E3">x</div><div style="color:#123456">y</div>')
            path = f.name
        try:
            problems = lint_paths([path])
            self.assertTrue(any("ملغي" in p[3] for p in problems), problems)
            self.assertTrue(all(p[2] == "error" for p in problems), problems)
        finally:
            os.unlink(path)

    # ٣٠ — الفحص الذاتي بيمسك المسارات النسبية المكسورة
    def test_issue_30_verify_skill_catches_broken_relative_path(self):
        with tempfile.TemporaryDirectory() as d:
            copy = os.path.join(d, "itqan")
            shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            p = os.path.join(copy, "references", "brand.md")
            text = open(p, encoding="utf-8").read()
            open(p, "w", encoding="utf-8").write(text + "\n\n[مرجع مكسور](content-rules-missing.md)\n")
            r = subprocess.run([sys.executable, os.path.join(copy, "scripts", "verify_skill.py"),
                                "--root", copy], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("content-rules-missing.md", r.stdout)

    # ٣٤ — روابط نوشن العشرة
    def test_issue_34_notion_links(self):
        # الأرشيف خاص: الحزمة بتسمّي المصادر من غير لينكات، ومفيش لينكات نوشن/درايف في المستودع
        text = read("references/notion-sources.md")
        for name in ("المرجع الوحيد لهوية إتقان", "دستور إتقان", "الصوت", "أرشيف الحلقات"):
            self.assertIn(name, text)
        self.assertIn("خاصة", text)
        self.assertNotIn("app.notion.com", text)
        self.assertNotIn("drive.google.com", text)

    # ٣ — الذهبي مش لون نص
    def test_issue_3_gold_is_not_a_text_colour(self):
        with tempfile.NamedTemporaryFile("w", suffix=".css", delete=False, encoding="utf-8") as f:
            f.write("h1 { color: #BE9536; }")
            path = f.name
        try:
            problems = lint_paths([path])
            self.assertTrue(any("الذهبي مستخدم كلون نص" in p[3] for p in problems), problems)
        finally:
            os.unlink(path)


class ReviewP1(unittest.TestCase):
    # ١ + ٧ + ٦١ — مفيش مدة ثابتة في أي مكان
    def test_issue_1_no_fixed_duration(self):
        cfg = load("templates/remotion/config.json")
        self.assertIsNone(cfg["gates"]["duration_min_s"])
        self.assertIsNone(cfg["gates"]["duration_max_s"])
        for f in ("templates/remotion/config.json", "scripts/marketing/campaign_brief.py",
                  "scripts/studio/quality_report.py"):
            self.assertNotIn("٣٠–٤٥", read(f), f)
            self.assertNotIn('"duration_s"', read(f), f)

    # ٢ — الستوك ممنوع افتراضياً
    def test_issue_2_stock_is_off_by_default(self):
        self.assertIn("الستوك ممنوع افتراضياً", read("references/brand.md"))
        schema = load("schemas/shot-plan.schema.json")
        self.assertNotIn("licensed_stock", json.dumps(schema, ensure_ascii=False))

    # ٣٥ — الدروس العشرة
    def test_issue_35_platform_lessons(self):
        text = read("references/platform-lessons.md")
        self.assertEqual(len(re.findall(r"^\d+\. \*\*", text, re.M)), 10)

    # ٣٦ — G4 و G5 رجعوا
    def test_issue_36_g4_g5_restored(self):
        gates = read("scripts/video/gates.py")
        for gate in ("G4 one hero per frame", "G5 no slide chrome"):
            self.assertIn(gate, gates)
        self.assertIn("G4", read("references/video-pipeline.md"))

    # ٣٧ — تصنيف أنواع الفيديو
    def test_issue_37_content_types(self):
        text = read("references/video-pipeline.md")
        for t in ("تصوير موقع حقيقي", "ريل جرافيكي", "شرح تقني", "عرض مشروع", "إعلان", "كاروسيل"):
            self.assertIn(t, text)

    # ٤٢ — اختبار anti-PPT المعدود
    def test_issue_42_anti_ppt_is_countable(self):
        text = read("references/video-pipeline.md")
        block = text[text.index("anti-PPT"):]
        self.assertGreaterEqual(len(re.findall(r"^\d\. ", block, re.M)), 6)

    # ٤١ — المحرك الفعلي وترخيصه (مفيش ادعاء لمحرك مش موجود في الحزمة)
    def test_issue_41_engine_and_licence(self):
        text = read("references/video-pipeline.md")
        self.assertIn("Remotion", text)
        self.assertIn("مدفوع", text)
        self.assertIn("scripts/video/motion.py", text)
        self.assertNotIn("HyperFrames", text)

    # ١٥ — مفتاح الموسيقى بيتقرأ في الخط
    def test_issue_15_music_flag_is_read_by_the_pipeline(self):
        run = read("scripts/video/run.sh")
        self.assertIn("music_required", run)
        self.assertIn("MUSIC_REQUIRED", run)

    # ٢٥ — مسار تسليم واحد
    def test_issue_25_single_delivery_path(self):
        studio = read("scripts/studio/run.sh")
        self.assertIn("scripts/video/run.sh", studio)
        self.assertIn("quality-report.json", studio)

    # ٥٠ — preflight واحد
    def test_issue_50_single_preflight(self):
        studio = read("scripts/studio/preflight.py")
        self.assertIn("video", studio)
        self.assertIn("_load_video", studio)
        self.assertNotIn("APPROVED_LOGO_SHA256", studio)

    # ٥١ — خطة لقطات واحدة
    def test_issue_51_one_shot_plan_shape(self):
        schema = load("schemas/shot-plan.schema.json")
        self.assertEqual(set(schema["required"]), {"fps", "totalFrames", "shots"})
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "schemas/props-project.schema.json")))

    # ٤٣ — سلسلة التتبع + تقرير الجودة إلزامي
    def test_issue_43_trace_chain(self):
        text = read("references/studio-system.md")
        self.assertIn("quality-report.json", text)
        self.assertIn("سلسلة تتبّع الأصل", text)
        self.assertIn("quality-report.json", read("scripts/studio/run.sh"))

    # ٤٤ — أدوار الإنتاج + قاعدة الفصل
    def test_issue_44_production_roles(self):
        text = read("references/team-roles.md")
        for role in ("منسّق المشروع", "منفّذ الموشن", "مدقّق الجودة", "مسؤول الصوت", "مسؤول النشر"):
            self.assertIn(role, text)
        self.assertIn("اللي بينفّذ مش هو اللي بيدقق", text)

    # ٤٥ — جدول خطة الفشل
    def test_issue_45_failure_plan_table(self):
        text = read("references/studio-system.md")
        self.assertIn("خطة الفشل", text)
        for gate in ("preflight", "G0", "G1/G2/G3", "G4/G5", "اللاودنس"):
            self.assertIn(gate, text)

    # ٣١ — الاختبارات بتستخدم القالب الحقيقي
    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")
    def test_issue_31_tests_use_the_real_template(self):
        with tempfile.TemporaryDirectory() as d:
            job = make_job(d)
            self.assertTrue(os.path.isfile(os.path.join(job, "remotion", "src", "timeline.json")))
            self.assertTrue(os.path.isfile(os.path.join(job, "remotion", "public", "shots", "shot-01.png")))
            cfg = json.load(open(os.path.join(job, "remotion", "config.json"), encoding="utf-8"))
            self.assertIn("variants", cfg)

    # ٥٦ — سكربت تجهيز مجلد الشغل
    def test_issue_56_scaffold_builds_a_job(self):
        with tempfile.TemporaryDirectory() as d:
            job = os.path.join(d, "job")
            r = subprocess.run([sys.executable, SCAFFOLD, job], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            for rel in ("remotion/src/timeline.json", "vo/voice-profile.json",
                        "audio/music-approval.TEMPLATE.json", "qa-manual.json", "DECISIONS.md"):
                self.assertTrue(os.path.isfile(os.path.join(job, rel)), rel)
            profile = json.load(open(os.path.join(job, "vo/voice-profile.json"), encoding="utf-8"))
            self.assertEqual(profile["voice"], "Algieba")
            self.assertFalse(profile["approved"])


class ReviewP2(unittest.TestCase):
    # ٤ — قاعدة النص واحدة
    def test_issue_4_single_text_colour_rule(self):
        brand = read("references/brand.md")
        self.assertIn("النص كحلي دايماً", brand)
        self.assertIn("charcoal استثناء للواجهات", brand)

    # ٥ — CTA مش جوّه الفيديو
    def test_issue_5_cta_not_inside_the_video(self):
        self.assertIn("مش جوّه الفيديو", read("references/marketing.md"))

    # ٦ — الأوترو بالمارك مش بالـlockup
    def test_issue_6_outro_uses_the_mark(self):
        self.assertIn("octagon-240.png", read("templates/remotion/src/Film.tsx"))
        self.assertIn("الأوترو: المارك", read("references/brand.md"))

    # ١١ — مسار المكتبة في المشهد
    def test_issue_11_vendor_path(self):
        self.assertIn("__THREE_SRC__", read("templates/three/room.html"))
        self.assertIn("three.min.js", read("scripts/three/build_scene.py"))

    # ١٦ — البوابات بتقرا الأرقام من الـconfig
    def test_issue_16_gates_read_config(self):
        gates = read("scripts/video/gates.py")
        for key in ("freeze_max_ratio", "end_card_max_s", "last_scene_max_ratio", "text_min_ratio_h"):
            self.assertIn(key, gates)

    # ١٧ — contrast بوابة اختيارية
    def test_issue_17_contrast_can_fail(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "brand_lint.py"),
                            "--contrast", "--fail-on-rejected"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stdout)

    # ٢٠ — الاستثناء بالمسار مش باسم المجلد
    def test_issue_20_internal_is_root_relative(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "assets"))
            open(os.path.join(d, "assets", "page.html"), "w", encoding="utf-8").write("<p>طنطا</p>")
            self.assertTrue(lint_paths([os.path.join(d, "assets")]))

    # ٢١ — حدود الكلمة العربية
    def test_issue_21_word_boundaries(self):
        self.assertFalse(lint_paths([_tmp("<p>القناع ده</p>")]))
        self.assertFalse(lint_paths([_tmp("<p>الحيطة طنطار</p>")]))
        self.assertFalse(lint_paths([_tmp("<p>شغل باتقان</p>")]))
        self.assertTrue(lint_paths([_tmp("<p>طنطا</p>")]))

    # ٢٢ — ألوان 0x بتتفحص
    def test_issue_22_hex_zero_x_is_scanned(self):
        ok, _ = palette_check.allowed(palette_check.DEFAULT_TOKENS)
        with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
            f.write("emissive:0x0A1A2A")
            path = f.name
        try:
            bad, _ = palette_check.scan([path], ok)
            self.assertTrue(bad, "0x colours must be scanned")
        finally:
            os.unlink(path)

    # ٢٣ — hook_check من غير مسار وهمي وعتبة من الإعداد
    def test_issue_23_hook_check_path_and_threshold(self):
        text = read("scripts/video/hook_check.py")
        self.assertNotIn("pipeline/hook_check.py", text)
        self.assertIn("--freeze-noise", text)
        self.assertIn("freeze_noise", read("scripts/video/gates.py"))

    # ٢٤ — Node إلزامي لمسار الرندر
    def test_issue_24_node_is_required(self):
        self.assertIn("إلزامي", read("references/dependencies.md"))

    # ٢٦ — الشيت بيقارن القيم
    def test_issue_26_xlsx_compares_values(self):
        text = read("scripts/xlsx/build_xlsx.py")
        self.assertIn("mismatches", text)
        self.assertIn("shutil.rmtree", text)
        self.assertIn("except (subprocess.CalledProcessError", text)

    # ٢٧ — بصمة المكتبة مثبتة
    def test_issue_27_pinned_digest(self):
        text = read("scripts/three/fetch_three.sh")
        self.assertIn("EXPECTED_SHA256", text)
        self.assertIn("170c6789f43217c96b3170f4b42fafe135de7f7cd48497a4218f9757ee1d49fa", text)
        self.assertIn("DIGEST FAIL", text)

    # ٢٨ — مرجع الترجمة الصح
    def test_issue_28_yt_meta_reference(self):
        text = read("scripts/research/yt_meta.py")
        self.assertIn("references/research.md", text)
        self.assertNotIn("workspace box", text)

    # ٢٩ — run_tests بيشغّل الـ.sh
    def test_issue_29_run_tests_runs_shell(self):
        self.assertIn(".sh", read("tests/run_tests.sh"))
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "tests", "test_runner_integration.sh")))

    # ٣٣ — قائمة الأسود واحدة
    def test_issue_33_single_black_list(self):
        tok = load("assets/brand-tokens.json")
        self.assertTrue(tok["banned"]["colors"])
        self.assertNotIn("#0B0B0C", read("references/brand.md"))

    # ٣٨ — منع علامات المصانع في الكادر
    def test_issue_38_no_readable_brand_marks(self):
        self.assertIn("D-NOMARK", read("references/brand.md"))

    # ٣٩ — الأوكتاجون ٢٤٠
    def test_issue_39_octagon_240(self):
        self.assertIn("octagon-240", json.dumps(load("assets/brand/manifest.json")))
        self.assertIn("240", read("references/brand.md"))

    # ٤٠ — قواعد السلوغان
    def test_issue_40_slogan_rules(self):
        brand = read("references/brand.md")
        self.assertIn("إلزامي", brand)
        self.assertIn("#4A4D52", brand)
        self.assertIn("D-011", brand)

    # ٤٦ — مزامنة + منع تأليف الموافقة
    def test_issue_46_sync_and_no_invented_approval(self):
        self.assertIn("audio sync", read("scripts/video/gates.py"))
        self.assertIn("ممنوع تأليف ملف موافقة", read("references/video-pipeline.md"))

    # ٤٧ — مرجع المكتبة (خارجية، من غير مسار محلي مفترض)
    def test_issue_47_library_reference(self):
        text = read("references/video-pipeline.md")
        self.assertIn("المكتبة الخارجية", text)
        self.assertIn("مش جزء من الحزمة دي", text)
        self.assertIn("references/dependencies.md", text)
        self.assertIn("مكتبة مهارات خارجية", read("references/dependencies.md"))

    # ٤٩ — polish مقبول
    def test_issue_49_polish_name(self):
        self.assertIn("polish", read("references/design-review.md"))

    # ٥٢ — تقرير الجودة بيتولّد من السكربت
    def test_issue_52_qa_report_is_generated(self):
        self.assertIn("--emit-qa", read("scripts/studio/quality_report.py"))

    # ٥٣ — القالب بيستخدم عقد التايم لاين والمقاس من الإعداد
    def test_issue_53_template_uses_the_contract(self):
        film = read("templates/remotion/src/Film.tsx")
        for token in ("shot.z", "shot.x", "shot.y", "useVideoConfig"):
            self.assertIn(token, film)
        self.assertIn("variants", read("templates/remotion/src/Root.tsx"))

    # ٥٧ — بصمة الشعار من مصدر واحد
    def test_issue_57_single_logo_hash_source(self):
        self.assertNotIn("9fac62c6f978472e318bda08860462bfceef6390d7e9b7c6488145634999b780",
                         read("scripts/studio/preflight.py"))

    # ٥٨ — جدول مصطلحات
    def test_issue_58_glossary(self):
        for f in ("references/brand.md", "references/video-pipeline.md"):
            self.assertIn("المصطلح ← بالعربي", read(f))

    # ٥٩ — سطر عربي في كل docstring
    def test_issue_59_arabic_docstrings(self):
        for rel in ("scripts/video/build.py", "scripts/video/motion.py", "scripts/brand_lint.py"):
            head = read(rel)[:400]
            self.assertTrue(re.search(r"[\u0600-\u06FF]", head), rel)

    # ٦٠ — براويز مش بورديز
    def test_issue_60_spelling(self):
        text = read("templates/remotion/config.json")
        self.assertNotIn("بورديز", text)
        self.assertIn("براويز", text)

    # ٦١ — بريف الحملة بلا تعداد ولا أزمنة
    def test_issue_61_campaign_brief(self):
        text = read("scripts/marketing/campaign_brief.py")
        self.assertNotIn("٣ غلطات", text)
        self.assertNotIn("٤٥ يوم", text)
        self.assertIn("من غير أزمنة ثابتة", text)

    # ٦٢ — تسمية المراحل
    def test_issue_62_stage_naming(self):
        self.assertIn("نفس الشغل، تسميتين", read("references/studio-system.md"))


    def test_issue_54_migration_is_evidence_backed(self):
        """السجل مايدّعيش رقم، وكل بند فيه مسمّى عليه اختبار موجود فعلًا."""
        mig = read("MIGRATION.md")
        self.assertNotIn("الخلاصة**: ٥٧/٥٧", mig)
        rows = [l for l in mig.splitlines() if l.startswith("| ") and "`test_" in l]
        self.assertGreater(len(rows), 100, len(rows))
        named = set()
        for r in rows:
            for m in re.finditer(r"`(test_[A-Za-z0-9_]+)`", r):
                named.add(m.group(1))
        self.assertGreater(len(named), 100, len(named))
        tests_dir = os.path.dirname(os.path.abspath(__file__))
        loader = unittest.TestLoader()
        suite = loader.discover(tests_dir, pattern="test_*.py")

        def walk(s):
            for t in s:
                if isinstance(t, unittest.TestSuite):
                    for x in walk(t):
                        yield x
                else:
                    yield t
        known = {t._testMethodName for t in walk(suite)}
        missing = sorted(n for n in named if n not in known)
        self.assertEqual(missing, [], missing)

    def test_issue_55_superseded_is_an_error(self):
        """البالتة القديمة مرفوضة بالـCLI، مش تحذير."""
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "page.html")
            open(p, "w", encoding="utf-8").write('<div style="color:#F6F0E3">قديم</div>')
            r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "brand_lint.py"),
                                "--scan", p], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("F6F0E3", (r.stdout + r.stderr).upper())


def _tmp(text):
    f = tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8")
    f.write(text)
    f.close()
    return f.name



if __name__ == "__main__":
    unittest.main()

