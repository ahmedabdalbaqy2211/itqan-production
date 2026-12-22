"""تقرير الجودة: يقرا شكل الإعداد الواحد (render/gates/audio) ومش بيفشل على مدة مفتوحة.

Regression for two review findings:
- P1-4: quality_report read a parallel set of top-level config keys
  (width/fps/duration_min) that no other script wrote, so it crashed with
  KeyError on every real config.
- The duration bound is null by design (length follows the information), and a
  null bound must mean "no gate", never "0 seconds".
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPT = os.path.join(ROOT, "scripts", "studio", "quality_report.py")
HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def make_clip(path, seconds=2.0):
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-f", "lavfi", "-i", "color=c=0xF4ECDA:s=1080x1920:r=25:d=%s" % seconds,
         "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono",
         "-shortest", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-ac", "1", "-ar", "48000", path],
        check=True)


def config(**gates):
    g = {"freeze_max_s": 0.12, "end_card_max_s": 1.4, "duration_min_s": None,
         "duration_max_s": None}
    g.update(gates)
    return {
        "composition": "ITQANFilm",
        "render": {"width": 1080, "height": 1920, "fps": 25, "codec": "h264",
                   "sample_rate": 48000, "audio_channels": 1},
        "gates": g,
        "audio": {"lufs": -16, "lufs_landscape": -15, "true_peak_max": -1},
    }


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg is not available")
class QualityReportTests(unittest.TestCase):
    def run_report(self, cfg):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        clip = os.path.join(d, "final.mp4")
        make_clip(clip)
        cp = os.path.join(d, "config.json")
        json.dump(cfg, open(cp, "w", encoding="utf-8"), ensure_ascii=False)
        r = subprocess.run([sys.executable, SCRIPT, clip, "--config", cp],
                           capture_output=True, text=True)
        return r

    def test_reads_the_single_config_shape(self):
        r = self.run_report(config())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rep = json.loads(r.stdout)
        self.assertTrue(rep["checks"]["resolution"], rep)
        self.assertTrue(rep["checks"]["fps"], rep)
        self.assertEqual(rep["probe"]["width"], 1080)
        self.assertEqual(rep["probe"]["height"], 1920)

    def test_null_duration_bound_is_not_a_gate(self):
        r = self.run_report(config())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        checks = json.loads(r.stdout)["checks"]
        self.assertNotIn("duration_min", checks)
        self.assertNotIn("duration_max", checks)

    def test_a_real_duration_bound_still_fails(self):
        r = self.run_report(config(duration_max_s=1.0))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        rep = json.loads(r.stdout)
        self.assertFalse(rep["checks"]["duration_max"], rep)
        self.assertFalse(rep["pass"], rep)


if __name__ == "__main__":
    unittest.main()

