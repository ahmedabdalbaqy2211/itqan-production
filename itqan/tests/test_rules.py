"""قواعد المالك الإحدى عشرة — كل قاعدة معاها اختبار بيفشل لو القاعدة اتشالت.

Each test fails if its rule is removed from the package.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from helpers import ROOT, read, load, make_job, write_json, BRAND_PACK  # noqa: E402

GOLD_LOCKUP_SHA = "9fac62c6f978472e318bda08860462bfceef6390d7e9b7c6488145634999b780"
import brand_lint  # noqa: E402

PREFLIGHT = os.path.join(ROOT, "scripts", "video", "preflight.py")
BUILD_PROPS = os.path.join(ROOT, "scripts", "video", "build_props.py")


def lint(text, surface="public"):
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
        f.write(text)
        path = f.name
    try:
        return brand_lint.scan_paths([path], surface=surface)
    finally:
        os.unlink(path)


def preflight(job):
    r = subprocess.run([sys.executable, PREFLIGHT, job], capture_output=True, text=True)
    return json.loads(r.stdout)


class OwnerRules(unittest.TestCase):
    # ١ — الطول حسب المعلومة
    # ٤ — ممنوع تقليل جودة الصوت أو الفيديو لأي سبب (وبالأخص الحجم)
    def test_rule_4_no_quality_reduction(self):
        cfg = load("templates/remotion/config.json")
        self.assertNotIn("crf_light", cfg["render"])
        self.assertTrue(cfg["audio"]["never_reduce_for_size"])
        run = read("scripts/video/run.sh")
        self.assertNotIn("final-light", run)          # مفيش نسخة أخف
        self.assertNotIn("-crf 22", run)              # مفيش إعادة ترميز أخف
        self.assertIn("-c:v copy", run)               # الفيديو بيتنقل زي ما هو
        for f in ("scripts/video/mix.py", "scripts/studio/quality_report.py"):
            self.assertNotIn("bitrate_min", read(f).split("audio_bitrate_min")[0])

    # ٥ — النبرة طبيعية، وممنوع قفزة مفاجئة (بتقيس سرعة التغيّر)
    def test_rule_5_tone_no_jumps(self):
        cfg = load("templates/remotion/config.json")
        self.assertIn("tone_max_jump_semitones", cfg["audio"])
        self.assertIn("tone_check.py", read("scripts/video/run.sh"))
        sys.path.insert(0, os.path.join(ROOT, "scripts", "video"))
        import tone_check
        d = tempfile.mkdtemp()
        try:
            steady = os.path.join(d, "steady.wav")
            jumpy = os.path.join(d, "jumpy.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                            "sine=frequency=180:duration=4", steady], check=True)
            # نغمة ثابتة ثم قفزة أوكتاف كامل في النص
            a1 = os.path.join(d, "a1.wav")
            a2 = os.path.join(d, "a2.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                            "sine=frequency=180:duration=2", a1], check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                            "sine=frequency=360:duration=2", a2], check=True)
            lst = os.path.join(d, "l.txt")
            open(lst, "w").write("file '%s'\nfile '%s'\n" % (a1, a2))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0",
                            "-i", lst, "-c", "copy", jumpy], check=True)
            ok = tone_check.analyse(steady)
            bad = tone_check.analyse(jumpy, max_jump=7.0)
            self.assertTrue(ok["ok"], ok)
            self.assertFalse(bad["ok"], bad)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    # ٦ — مفيش نسخة تتبعت قبل ما تتصلح بالكامل
    def test_rule_6_nothing_sent_unfixed(self):
        studio = read("scripts/studio/run.sh")
        self.assertIn("quality-report.json", studio)
        self.assertIn("delivery refused", studio)
        self.assertIn("NOT performed", read("scripts/video/run.sh"))   # مفيش نشر تلقائي
        self.assertIn("ممنوع", read("references/publishing-gates.md"))

    # ٨ — التعليق نضيف لوحده، والموسيقى مرحلة ميكس منفصلة
    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")
    def test_rule_8_clean_voice(self):
        with tempfile.TemporaryDirectory() as d:
            job = make_job(d)
            open(os.path.join(job, "vo", "music.wav"), "wb").write(b"x")
            out = preflight(job)
            self.assertFalse(out["pass"])
            self.assertTrue(any("التعليق لوحده" in e for e in out["errors"]), out["errors"])
        mix = read("scripts/video/mix.py")
        self.assertIn("--voice", mix)
        self.assertIn("--music", mix)          # الموسيقى بتتضاف في الميكس، مش في ملف التعليق
        self.assertIn("--sfx-manifest", mix)

    # ٩ — الفيلم مش تقطيع ساكت: مؤثر عند كل انتقال + cross-fade + ducking
    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")
    def test_rule_9_sound_design(self):
        with tempfile.TemporaryDirectory() as d:
            job = make_job(d)
            os.remove(os.path.join(job, "audio", "sfx.json"))   # نشيل المؤثرات عشان نتأكد إن البوابة بتمسك
            out = preflight(job)
            self.assertFalse(out["pass"])
            self.assertTrue(any("sfx.json" in e for e in out["errors"]), out["errors"])
            # بمؤثر عند كل انتقال بيعدّي
            tl = json.load(open(os.path.join(job, "remotion", "src", "timeline.json"), encoding="utf-8"))
            fps = float(tl["fps"])
            cues = [{"at": round(float(s["from"]) / fps, 2),
                     "file": os.path.join(job, "audio", "whoosh.wav"), "gain": 0.2}
                    for s in tl["shots"][1:]]
            write_json(os.path.join(job, "audio", "sfx.json"), cues)
            out2 = preflight(job)
            self.assertTrue(out2["pass"], out2["errors"])
        self.assertIn("duck", read("scripts/video/mix.py"))
        self.assertIn("opacity: Math.min", read("templates/remotion/src/Film.tsx"))  # cross-fade

    # ١٠ — فيسبوك وإنستجرام بوست واحد
    def test_rule_10_single_meta_post(self):
        text = read("references/publishing-gates.md")
        self.assertIn("Meta Business Suite", text)
        self.assertIn("بوست واحد", text)
        self.assertIn("ممنوع بوستين منفصلين", text)
        self.assertNotIn("بوست منفصل لكل منصة", text)

    # ١ — النسبة الذهبية ١.٦١٨
    def test_rule_1_golden_ratio(self):
        cfg = load("templates/remotion/config.json")
        self.assertAlmostEqual(cfg["golden_ratio"], 1.618, places=3)
        w, h = cfg["render"]["width"], cfg["render"]["height"]
        R = 1.618
        want = {
            "caption_panel_px": round(h / R ** 3),
            "caption_font_px": round(round(h / R ** 3) / R ** 3),
            "safe_margin_px": round(w / R ** 4),
            "mark_px": min(240, round(w / R ** 3)),
        }
        for k, v in want.items():
            self.assertEqual(cfg["layout"][k], v, (k, cfg["layout"][k], v))
        film = read("templates/remotion/src/Film.tsx")
        self.assertIn("CFG.layout", film)
        self.assertNotIn("height * 0.34", film)
        with tempfile.TemporaryDirectory() as d:
            bad = json.loads(json.dumps(cfg))
            bad["layout"]["caption_panel_px"] = 600
            cp = os.path.join(d, "config.json")
            json.dump(bad, open(cp, "w", encoding="utf-8"), ensure_ascii=False)
            r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "video", "golden_check.py"), cp],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("caption_panel_px", r.stdout)
        self.assertIn("النسبة الذهبية", read("references/golden-ratio.md"))

    # ٢ — جودة الصوت: ٣٢٠k، وممنوع تقليل الجودة عشان الحجم
    def test_rule_3_audio_bitrate(self):
        cfg = load("templates/remotion/config.json")
        self.assertGreaterEqual(int(cfg["render"]["audio_bitrate"].rstrip("k")), 245)
        self.assertEqual(cfg["audio"]["bitrate_min_kbps"], 245)
        self.assertTrue(cfg["audio"]["never_reduce_for_size"])
        run = read("scripts/video/run.sh")
        self.assertIn("-b:a 320k", run)
        self.assertNotIn("final-light", run)          # مفيش نسخة مخفّضة
        self.assertIn("audio bitrate", read("scripts/video/gates.py"))
        # بوابة فعلية: ملف بصوت ٦٤k بيفشل
        with tempfile.TemporaryDirectory() as d:
            clip = os.path.join(d, "low.mp4")
            subprocess.run(["ffmpeg", "-v", "error", "-y",
                            "-f", "lavfi", "-i", "color=c=0xF4ECDA:s=1080x1920:r=25:d=3",
                            "-f", "lavfi", "-i", "sine=frequency=200:duration=3",
                            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-b:a", "64k", "-shortest", clip], check=True)
            r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "video", "gates.py"),
                                clip, "--config", os.path.join(ROOT, "templates", "remotion", "config.json")],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, r.stdout[-400:])
            self.assertIn("audio bitrate", r.stdout)

    def test_practice_length_follows_information(self):
        cfg = load("templates/remotion/config.json")
        self.assertIsNone(cfg["gates"]["duration_min_s"])
        self.assertIsNone(cfg["gates"]["duration_max_s"])
        src = read("scripts/video/gates.py")
        self.assertIn("duration_min_s", src)
        self.assertNotIn('"duration_s"', src)
        self.assertNotIn("35", str(cfg["gates"].get("duration_min_s")))

    # ٢ — الصوت Algieba بنبرة ١٠٠–١٣٠
    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")
    def test_practice_voice_profile(self):
        tok = load("assets/brand-tokens.json")
        self.assertEqual(tok["voice"]["name"], "Algieba")
        self.assertEqual(tok["voice"]["tone_hz"], [100, 130])
        with tempfile.TemporaryDirectory() as d:
            job = make_job(d)
            prof = json.load(open(os.path.join(job, "vo", "voice-profile.json"), encoding="utf-8"))
            prof["tone_hz"] = 95
            write_json(os.path.join(job, "vo", "voice-profile.json"), prof)
            out = preflight(job)
            self.assertFalse(out["pass"])
            self.assertTrue(any("هرتز" in e for e in out["errors"]), out["errors"])

    # ٣ — ممنوع الترجمة الحرفية والكلمات المخترعة
    def test_practice_no_invented_words(self):
        self.assertTrue(lint("<p>بنعمل كوف للسقف</p>"))
        self.assertIn("إضاءة مخفية", read("references/content-rules.md"))
        self.assertIn("كوف", load("assets/brand-tokens.json")["banned"]["terms"])

    # ٤ — النشر ٥ مساءً على الأربع منصات
    def test_practice_publishing_time(self):
        text = read("references/publishing-gates.md")
        self.assertIn("٥ مساءً", text)
        for platform in ("يوتيوب شورتس", "فيسبوك", "إنستجرام", "تيك توك"):
            self.assertIn(platform, text)

    # ٥ — الأوكتاجون بينبض مع الكلام في كل لقطة
    def test_practice_octagon_pulse(self):
        self.assertIn("بينبض مع الكلام في كل لقطة", read("references/brand.md"))
        self.assertIn("G6 octagon pulse", read("scripts/video/gates.py"))
        self.assertIn("octagon_pulses_with_speech", json.dumps(load("templates/remotion/config.json"), ensure_ascii=False))

    # ٦ — الشعار ذهبي على عاجي (الأساس)، والكحلي خلفية عند الضرورة
    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")
    def test_rule_2_logo_ink(self):
        tok = load("assets/brand-tokens.json")
        self.assertNotIn("forbidden_pairs", tok.get("logo", {}))
        self.assertIn("gold on ivory", tok["logo"]["primary"])
        # الذهبي على العاجي بيعدّي البوابة
        with tempfile.TemporaryDirectory() as d:
            job = make_job(d)
            cfg = json.load(open(os.path.join(job, "remotion", "config.json"), encoding="utf-8"))
            cfg["background"] = "light"
            cfg["deliver_cover"] = True
            cfg["cover_lockup_path"] = "public/lockup-hero-horizontal-gold.png"
            cfg["cover_lockup_sha256"] = GOLD_LOCKUP_SHA
            shutil.copy(os.path.join(ROOT, "assets", "logo", "lockup-hero-horizontal-gold.png"),
                        os.path.join(job, "remotion", "public", "lockup-hero-horizontal-gold.png"))
            write_json(os.path.join(job, "remotion", "config.json"), cfg)
            out = preflight(job)
            self.assertTrue(out["pass"], out["errors"])

        # النسخة العاجية على سطح عاجي بتفشل (حبرها لخلفية داكنة)
        with tempfile.TemporaryDirectory() as d:
            job = make_job(d)
            cfg = json.load(open(os.path.join(job, "remotion", "config.json"), encoding="utf-8"))
            cfg["background"] = "light"
            cfg["deliver_cover"] = True
            write_json(os.path.join(job, "remotion", "config.json"), cfg)
            out = preflight(job)
            self.assertFalse(out["pass"])
            self.assertTrue(any("مرسوم لخلفية" in e for e in out["errors"]), out["errors"])

        # والذهبي كنص على العاجي لسه ممنوع (تباين 2.37:1)
        self.assertTrue(lint('<p style="color:#BE9536">نص ذهبي</p>'))

    # ٩ — اللوحة عاجية والكابشن كحلي جوّه تدرّج عاجي تحت بس
    def test_practice_film_panel(self):
        film = read("templates/remotion/src/Film.tsx")
        self.assertIn("linear-gradient(to top, ${IVORY}", film)
        self.assertIn("color: NAVY", film)
        self.assertNotIn("color: IVORY", film)

    # ٨ — كل لقطة تعرض موضوع الفيلم
    def test_practice_subject_in_every_shot(self):
        self.assertIn("G7 subject in every shot", read("scripts/video/gates.py"))
        self.assertIn("موضوع الفيلم", read("references/brand.md"))
        tl = load("templates/remotion/src/timeline.json")
        self.assertTrue(all("subject" in s for s in tl["shots"]))

    # ٩ — اللوحة تاخد الفريم كله والتدرّج تحت بس
    def test_practice_full_frame_plate(self):
        film = read("templates/remotion/src/Film.tsx")
        self.assertIn("linear-gradient(to top", film)
        self.assertIn("objectFit: \"cover\"", film)
        self.assertNotIn("borderRadius", film)
        self.assertIn("اللوحة تاخد الفريم كله", read("references/brand.md"))

    # ١٠ — الكابشن جملة كاملة
    def test_practice_caption_is_a_sentence(self):
        project = {"fps": 25, "hook_seconds": 0.0, "tail_seconds": 0.0,
                   "sentences": [{"text": "اللون مش ذوق", "segments": [0, 0],
                                  "words": ["اللون", "مش", "ذوق"], "claim": False, "source": ""}],
                   "shots": [{"img": "a.png", "sentence": 0, "from": 0.0, "to": 1.0}],
                   "hook_words": []}
        with tempfile.TemporaryDirectory() as d:
            pp = os.path.join(d, "p.json")
            tp = os.path.join(d, "t.json")
            out = os.path.join(d, "tl.json")
            write_json(pp, project)
            write_json(tp, [{"t": 0.0, "dur": 2.0}])
            r = subprocess.run([sys.executable, BUILD_PROPS, "--project", pp, "--tmap", tp,
                                "--out", out], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            tl = json.load(open(out, encoding="utf-8"))
            self.assertEqual(tl["shots"][0]["caption"], "اللون مش ذوق")

    # ١١ — ممنوع مدينة أو رقم في أي تصميم
    def test_rule_7_no_city_or_phone(self):
        self.assertTrue(lint("<div>طنطا</div>"))
        self.assertTrue(lint("<div>01012345678</div>"))
        self.assertIn("اللينك في الكابشن", read("references/content-rules.md"))


    # ١٢ — الصوت مصدره إتقان: ممنوع على أي نموذج أو منصة تانية تعمل الصوت أو الرندر
    def test_rule_11_voice_source_is_itqan(self):
        skill = read("SKILL.md")
        self.assertIn("| ١١ | **الصوت مصدره إتقان**", skill)
        self.assertIn("test_rule_11_voice_source_is_itqan", skill)
        self.assertIn("### ١١ — مصدر الصوت: إتقان فقط (قاعدة حاكمة)", skill)
        pipeline = read("references/video-pipeline.md")
        self.assertIn("## مصدر الصوت: إتقان فقط (قاعدة حاكمة)", pipeline)
        for phrase in ("TTS إتقان", "Algieba", "١٠٠–١٣٠ هرتز", "٢٤٥", "٣٢٠",
                       "vo/voiceover.wav", "scripts/video/mix.py",
                       "ممنوعة تعمل الصوت", "shot-plan.json", "الصوت والرندر يتعملوا عند إتقان"):
            self.assertIn(phrase, pipeline, "ناقص من مرجع الصوت: " + phrase)
        voice = load("assets/brand-tokens.json")["voice"]
        self.assertEqual(voice["name"], "Algieba")
        self.assertEqual(voice["tone_hz"], [100, 130])


if __name__ == "__main__":
    unittest.main()

