"""فحص الاستوديو = فحص الفيديو + عقود المشروع."""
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
PREFLIGHT = os.path.join(ROOT, "scripts", "studio", "preflight.py")


def run(job):
    r = subprocess.run([sys.executable, PREFLIGHT, job], capture_output=True, text=True)
    return json.loads(r.stdout)


class StudioPreflightTests(unittest.TestCase):
    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")
    def test_valid_project_passes(self):
        with tempfile.TemporaryDirectory() as d:
            out = run(make_job(d))
            self.assertTrue(out["pass"], out["errors"])

    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")

    def test_technical_errors_are_reported_by_the_wrapper(self):
        with tempfile.TemporaryDirectory() as d:
            out = run(make_job(d, with_music=False))
            self.assertFalse(out["pass"])
            self.assertTrue(any("music" in e for e in out["errors"]), out["errors"])

    @unittest.skipUnless(BRAND_PACK, "brand pack not installed")

    def test_published_pack_without_approval_fails(self):
        with tempfile.TemporaryDirectory() as d:
            job = make_job(d)
            packs = os.path.join(job, "delivery", "platform-packs")
            os.makedirs(packs, exist_ok=True)
            write_json(os.path.join(packs, "tiktok.json"),
                       {"project_id": "J", "platform": "tiktok",
                        "publish_status": "published", "publish_approved": False})
            out = run(job)
            self.assertFalse(out["pass"])
            self.assertTrue(any("publish_approved" in e for e in out["errors"]), out["errors"])

    def test_shot_plan_missing_keys_fails(self):
        with tempfile.TemporaryDirectory() as d:
            job = make_job(d)
            write_json(os.path.join(job, "shot-plan.json"), {"scenes": [{"scene_id": "S01"}]})
            out = run(job)
            self.assertFalse(out["pass"])


if __name__ == "__main__":
    unittest.main()

