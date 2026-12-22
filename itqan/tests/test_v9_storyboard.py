"""بوابة الستوري بورد — الاختبارات اللي بتفشل لو ستوري بورد وحش عدّى للرندر.

A storyboard must be rejectable on its own. Every test builds a real storyboard
in a temp dir, mutates one thing, and asserts the gate says no.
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

CHECK = os.path.join(ROOT, "scripts", "storyboard_check.py")


def run(args):
    return subprocess.run([sys.executable, CHECK] + args, capture_output=True, text=True)


def good_board():
    return {
        "project_id": "film-12",
        "version": 2,
        "derived_from": "shot-plan.json",
        "film_subject": "الوزرة",
        "total_seconds": 12.0,
        "shots": [
            {"index": 1, "seconds": 4.0, "subject": "الوزرة على الحيطة",
             "caption": "الوزرة بتحمي الحيطة من الماية", "plate": "plates/01.png",
             "plate_source": "itqan", "motion": "push in", "transition": "cut",
             "voiceover_line": "الوزرة دي اللي بتحمي الحيطة"},
            {"index": 2, "seconds": 4.0, "subject": "الوزرة وهي بتتقص",
             "caption": "بتتقص على مقاس الحيطة بالظبط", "plate": "plates/02.png",
             "plate_source": "itqan", "motion": "pan right", "transition": "fade",
             "voiceover_line": "بتتقص على المقاس"},
            {"index": 3, "seconds": 4.0, "subject": "الوزرة بعد التركيب",
             "caption": "وبعد التركيب مفيش أي فراغ", "plate": "plates/03.png",
             "plate_source": "designed", "motion": "still", "transition": "fade",
             "voiceover_line": "وبعد التركيب مفيش فراغ"},
        ],
        "preview": {"frames": ["preview/01.jpg", "preview/02.jpg"],
                    "contact_sheet": None, "checked_by_eye": True},
        "approved": {"by": "owner", "at": "2026-12-23"},
    }


class StoryboardGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="board-")
        self.job = os.path.join(self.tmp, "job")
        for sub in ("plates", "preview"):
            os.makedirs(os.path.join(self.job, sub))
        for name in ("plates/01.png", "plates/02.png", "plates/03.png",
                     "preview/01.jpg", "preview/02.jpg"):
            with open(os.path.join(self.job, name), "wb") as f:
                f.write(b"x")
        self.board = good_board()
        self.save()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def save(self):
        with open(os.path.join(self.job, "storyboard.json"), "w", encoding="utf-8") as f:
            json.dump(self.board, f, ensure_ascii=False)

    def fails(self, args=None):
        self.save()
        r = run([self.job] + (args or []))
        self.assertEqual(r.returncode, 1, "المفروض البوابة ترفض: %s" % r.stdout)
        return r.stdout

    def passes(self, args=None):
        self.save()
        r = run([self.job] + (args or []))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_complete_storyboard_passes(self):
        self.passes(["--require-approval"])

    def test_schema_declares_its_required_keys(self):
        schema = load("schemas/storyboard.schema.json")
        self.assertIn("$schema", schema)
        self.assertIn("properties", schema)
        self.assertIn("shots", schema["required"])
        self.assertEqual(set(schema["properties"]["shots"]["items"]["required"]),
                         {"index", "seconds", "subject", "caption", "plate", "plate_source",
                          "motion", "transition", "voiceover_line"})

    def test_missing_storyboard_fails(self):
        os.unlink(os.path.join(self.job, "storyboard.json"))
        r = run([self.job])
        self.assertEqual(r.returncode, 1)

    def test_missing_key_fails(self):
        del self.board["film_subject"]
        self.assertIn("film_subject", self.fails())

    def test_a_shot_that_does_not_show_the_subject_fails(self):
        self.board["shots"][1]["subject"] = "لقطة للفني وهو شغال"
        self.assertIn("مش موضوع الفيلم", self.fails())

    def test_caption_fragment_fails(self):
        self.board["shots"][0]["caption"] = "الوزرة"
        self.assertIn("كلمة مش جملة", self.fails())

    def test_colon_in_caption_fails(self):
        self.board["shots"][0]["caption"] = "الوزرة: الحماية من الماية"
        self.assertIn("نقطتين", self.fails())

    def test_missing_plate_fails(self):
        os.unlink(os.path.join(self.job, "plates/02.png"))
        self.assertIn("اللوحة مش موجودة", self.fails())

    def test_stock_plate_fails(self):
        self.board["shots"][0]["plate_source"] = "stock"
        self.assertIn("ستوك", self.fails())

    def test_duration_that_does_not_add_up_fails(self):
        self.board["total_seconds"] = 20.0
        self.assertIn("المدة المعلنة", self.fails())

    def test_no_preview_frames_fails(self):
        self.board["preview"]["frames"] = []
        self.assertIn("فريمات معاينة", self.fails())

    def test_preview_frame_that_does_not_exist_fails(self):
        self.board["preview"]["frames"] = ["preview/99.jpg"]
        self.assertIn("فريم معاينة مش موجود", self.fails())

    def test_nobody_looked_at_it_fails(self):
        self.board["preview"]["checked_by_eye"] = False
        self.assertIn("بعينه", self.fails())

    def test_contact_sheet_required_above_three_shots(self):
        shot = dict(self.board["shots"][0], index=4)
        self.board["shots"].append(shot)
        self.board["total_seconds"] = 16.0
        self.assertIn("contact_sheet", self.fails())

    def test_unapproved_storyboard_cannot_reach_render(self):
        self.board["approved"] = {"by": None, "at": None}
        self.passes()                                   # المخرج سليم في ذاته
        self.assertIn("مش معتمد من المالك", self.fails(["--require-approval"]))

    def test_approval_without_a_date_fails(self):
        self.board["approved"] = {"by": "owner", "at": ""}
        self.assertIn("تاريخ اعتماد", self.fails(["--require-approval"]))

    def test_broken_json_fails(self):
        with open(os.path.join(self.job, "storyboard.json"), "w", encoding="utf-8") as f:
            f.write("{oops")
        r = run([self.job])
        self.assertEqual(r.returncode, 1)

    def test_missing_job_dir_is_a_usage_error(self):
        r = run([os.path.join(self.tmp, "nowhere")])
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
