"""فحص مجلد الشغل — على القالب الحقيقي مش على ملفات فيها حرف x."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from helpers import make_job, write_json, BRAND_PACK  # noqa: E402

ROOT = os.path.dirname(HERE)
PREFLIGHT = os.path.join(ROOT, "scripts", "video", "preflight.py")


def run(job):
    r = subprocess.run([sys.executable, PREFLIGHT, job], capture_output=True, text=True)
    return json.loads(r.stdout)


class VideoPreflightTests(unittest.TestCase):
    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")
    def test_valid_job_passes(self):
        with tempfile.TemporaryDirectory() as d:
            out = run(make_job(d))
            self.assertTrue(out["pass"], out["errors"])

    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")

    def test_missing_music_fails(self):
        with tempfile.TemporaryDirectory() as d:
            out = run(make_job(d, with_music=False))
            self.assertFalse(out["pass"])
            self.assertTrue(any("music" in e for e in out["errors"]), out["errors"])

    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")

    def test_music_without_approval_fails(self):
        with tempfile.TemporaryDirectory() as d:
            job = make_job(d)
            os.unlink(os.path.join(job, "audio", "music-approval.json"))
            out = run(job)
            self.assertTrue(any("music-approval" in e for e in out["errors"]), out["errors"])

    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")

    def test_unapproved_voice_fails(self):
        with tempfile.TemporaryDirectory() as d:
            job = make_job(d)
            write_json(os.path.join(job, "vo", "voice-profile.json"),
                       {"voice": "Other", "tone_hz": 120, "approved": True})
            out = run(job)
            self.assertTrue(any("Algieba" in e for e in out["errors"]), out["errors"])

    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")

    def test_tone_outside_range_fails(self):
        with tempfile.TemporaryDirectory() as d:
            job = make_job(d)
            write_json(os.path.join(job, "vo", "voice-profile.json"),
                       {"voice": "Algieba", "tone_hz": 160, "approved": True})
            out = run(job)
            self.assertTrue(any("هرتز" in e for e in out["errors"]), out["errors"])

    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")

    def test_logo_hash_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as d:
            job = make_job(d)
            cfg = json.load(open(os.path.join(job, "remotion", "config.json"), encoding="utf-8"))
            open(os.path.join(job, "remotion", cfg["approved_mark_path"]), "wb").write(b"not the mark")
            out = run(job)
            self.assertTrue(any("SHA-256" in e for e in out["errors"]), out["errors"])

    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")

    def test_missing_timeline_image_fails(self):
        with tempfile.TemporaryDirectory() as d:
            job = make_job(d)
            os.unlink(os.path.join(job, "remotion", "public", "shots", "shot-01.png"))
            out = run(job)
            self.assertTrue(any("missing timeline image" in e for e in out["errors"]), out["errors"])

    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")

    def test_timeline_fps_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as d:
            job = make_job(d)
            tl_path = os.path.join(job, "remotion", "src", "timeline.json")
            tl = json.load(open(tl_path, encoding="utf-8"))
            tl["fps"] = 30
            write_json(tl_path, tl)
            out = run(job)
            self.assertTrue(any("fps" in e for e in out["errors"]), out["errors"])


if __name__ == "__main__":
    unittest.main()

