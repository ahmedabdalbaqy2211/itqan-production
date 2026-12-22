"""بناء التايم لاين: الكابشن، المصادر، النقطتين، وكلمات الحدود."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPT = os.path.join(ROOT, "scripts", "video", "build_props.py")


def build(project, tmap):
    d = tempfile.mkdtemp()
    pp, tp, out = os.path.join(d, "p.json"), os.path.join(d, "t.json"), os.path.join(d, "tl.json")
    json.dump(project, open(pp, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(tmap, open(tp, "w", encoding="utf-8"), ensure_ascii=False)
    r = subprocess.run([sys.executable, SCRIPT, "--project", pp, "--tmap", tp, "--out", out],
                       capture_output=True, text=True)
    return r, out


class BuildPropsTests(unittest.TestCase):
    def test_words_are_not_lost_at_a_boundary(self):
        project = {"fps": 25, "hook_seconds": 0.0, "tail_seconds": 0.0,
                   "sentences": [{"text": "اللون مش ذوق", "segments": [0, 0],
                                  "words": ["اللون", "مش", "ذوق"], "claim": False, "source": ""}],
                   "shots": [{"img": "a.png", "sentence": 0, "from": 0.0, "to": 0.5},
                             {"img": "b.png", "sentence": 0, "from": 0.5, "to": 1.0}],
                   "hook_words": []}
        r, out = build(project, [{"t": 0.0, "dur": 2.0}])
        self.assertEqual(r.returncode, 0, r.stderr)
        placed = [w["text"] for s in json.load(open(out, encoding="utf-8"))["shots"] for w in s["words"]]
        for w in ["اللون", "مش", "ذوق"]:
            self.assertIn(w, placed)

    def test_unsourced_claim_stops_the_build(self):
        project = {"fps": 25, "sentences": [{"text": "السماكة 12 مل", "segments": [0, 0],
                                             "words": ["السماكة", "12", "مل"], "claim": True, "source": ""}],
                   "shots": [{"img": "a.png", "sentence": 0, "from": 0.0, "to": 1.0}],
                   "hook_words": []}
        r, _ = build(project, [{"t": 0.0, "dur": 1.0}])
        self.assertEqual(r.returncode, 4)
        self.assertIn("UNSOURCED", r.stderr)

    def test_colon_is_stripped_from_on_screen_text(self):
        project = {"fps": 25, "sentences": [{"text": "القاعدة: اللون عُرف", "segments": [0, 0],
                                             "words": ["القاعدة", "اللون", "عُرف"], "claim": False, "source": ""}],
                   "shots": [{"img": "a.png", "sentence": 0, "from": 0.0, "to": 1.0}],
                   "hook_words": []}
        r, out = build(project, [{"t": 0.0, "dur": 1.0}])
        self.assertEqual(r.returncode, 0, r.stderr)
        tl = json.load(open(out, encoding="utf-8"))
        texts = [w["text"] for s in tl["shots"] for w in s["words"]] + [tl["shots"][0]["caption"]]
        self.assertFalse(any(":" in t for t in texts), texts)

    def test_caption_is_the_full_sentence(self):
        project = {"fps": 25, "sentences": [{"text": "جملة كاملة", "segments": [0, 0],
                                             "words": ["جملة", "كاملة"], "claim": False, "source": ""}],
                   "shots": [{"img": "a.png", "sentence": 0, "from": 0.0, "to": 1.0}],
                   "hook_words": []}
        r, out = build(project, [{"t": 0.0, "dur": 1.0}])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.load(open(out, encoding="utf-8"))["shots"][0]["caption"], "جملة كاملة")


if __name__ == "__main__":
    unittest.main()

