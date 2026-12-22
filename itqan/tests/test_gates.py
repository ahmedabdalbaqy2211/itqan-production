"""بوابات الفحص: كل شرط بيتثبت على فيديو حقيقي.

Behavioural tests for gates.py: a real short video is rendered with ffmpeg and
each gate is asserted by name, so a gate that cannot fail is caught here.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT, have, make_video, write_json  # noqa: E402

GATES = os.path.join(ROOT, "scripts", "video", "gates.py")


def rows(out):
    data = json.loads(out)
    return {r["gate"]: r for r in data["rows"]}


@unittest.skipUnless(have("ffmpeg") and have("ffprobe"), "ffmpeg is not available")
class GatesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.video = make_video(os.path.join(self.tmp, "v.mp4"), dur=4)
        self.cfg = os.path.join(self.tmp, "config.json")
        write_json(self.cfg, {
            "render": {"width": 1080, "height": 1920, "fps": 25},
            "gates": {"freeze_max_ratio": 0.25, "freeze_noise": "0.001", "end_card_max_s": 1.4,
                      "last_scene_max_ratio": 0.25, "text_min_ratio_h": 0.04,
                      "duration_min_s": None, "duration_max_s": None},
            "audio": {"lufs": -16, "lufs_landscape": -15, "true_peak_max": -1,
                      "true_peak_max_landscape": -1.5},
        })

    def video_for(self, **kw):
        kw.setdefault("dur", 4)
        return make_video(os.path.join(self.tmp, "v2.mp4"), **kw)

    def run_gates(self, timeline, manual=None, video=None):
        args = [sys.executable, GATES, video or self.video, "--config", self.cfg]
        if timeline is not None:
            tl = os.path.join(self.tmp, "timeline.json")
            write_json(tl, timeline)
            args += ["--timeline", tl]
        if manual:
            m = os.path.join(self.tmp, "qa-manual.json")
            write_json(m, manual)
            args += ["--manual", m]
        r = subprocess.run(args, capture_output=True, text=True)
        return rows(r.stdout)

    def timeline(self, **kw):
        base = {"fps": 25, "totalFrames": 100, "shots": [
            {"img": "a.png", "from": 0, "to": 50, "words": [{"text": "x", "size": 80}]},
            {"img": "b.png", "from": 50, "to": 100, "words": [{"text": "y", "size": 80}]}]}
        base.update(kw)
        return base

    # --- issue 12: the end-card gate must be able to fail ---
    def test_end_card_missing_is_fail(self):
        v = self.video_for(motion=True, tone=True, dur=4, tail_s=0)
        r = self.run_gates(self.timeline(), video=v)
        self.assertFalse(r["G3 end card (pixels)"]["pass"], r["G3 end card (pixels)"])

    def test_end_card_within_limit_passes(self):
        v = self.video_for(motion=True, dur=4, tail_s=1.0)
        r = self.run_gates(self.timeline(end_card_seconds=1.2), video=v)
        self.assertTrue(r["G3 end card (pixels)"]["pass"], r["G3 end card (pixels)"])

    # --- issue 14: a single-shot film is exempt from the last-scene ratio ---
    def test_single_shot_film_passes_last_scene(self):
        r = self.run_gates({"fps": 25, "totalFrames": 100, "end_card_seconds": 1.0,
                            "shots": [{"img": "a.png", "from": 0, "to": 100,
                                       "words": [{"text": "x", "size": 80}]}]})
        self.assertTrue(r["G3 last scene"]["pass"], r["G3 last scene"])

    # --- issue 13: one text minimum, read from the config ---
    def test_min_text_below_ratio_fails(self):
        r = self.run_gates({"fps": 25, "totalFrames": 100, "end_card_seconds": 1.0,
                            "shots": [{"img": "a.png", "from": 0, "to": 100,
                                       "words": [{"text": "x", "size": 40}]}]})
        v = self.video_for(dur=3, text_px=20)
        r = self.run_gates(self.timeline(), video=v)
        self.assertFalse(r["G1 min text (pixels)"]["pass"], r["G1 min text (pixels)"])

    # --- issues 6/8: manual gates cannot pass silently ---
    def test_manual_gates_missing_fail(self):
        r = self.run_gates(self.timeline(end_card_seconds=1.0))
        for gate in ("G4 one hero per frame", "G5 no slide chrome",
                     "G6 octagon pulse", "G7 subject in every shot", "audio sync"):
            self.assertFalse(r[gate]["pass"], (gate, r[gate]))

    def test_manual_gates_pass_when_declared(self):
        # المزامنة بتتقاس من الملف، فالفيكستشر لازم صوت مسموع + حركة
        v = self.video_for(motion=True, tone=True, dur=4, tail_s=1.0)
        r = self.run_gates(self.timeline(end_card_seconds=1.0),
                           manual={"G4": {"pass": True, "note": "ok"},
                                   "G5": {"pass": True, "note": "ok"},
                                   "G6": {"pass": True, "note": "ok"},
                                   "G7": {"pass": True, "note": "ok"}},
                           video=v)
        for gate in ("G4 one hero per frame", "G5 no slide chrome",
                     "G6 octagon pulse", "G7 subject in every shot", "audio sync"):
            self.assertTrue(r[gate]["pass"], (gate, r[gate]))

    # --- rule 1 / issue 1: no fixed duration ---
    def test_no_duration_limit(self):
        r = self.run_gates(self.timeline(end_card_seconds=1.0))
        self.assertTrue(r["G0 length"]["pass"], r["G0 length"])

    # --- issue 9: a TS wrapper beside a JSON timeline is readable ---
    def test_timeline_ts_wrapper_is_parsed(self):
        tl_json = os.path.join(self.tmp, "timeline.json")
        write_json(tl_json, self.timeline(end_card_seconds=1.0))
        tl_ts = os.path.join(self.tmp, "timeline.ts")
        with open(tl_ts, "w", encoding="utf-8") as f:
            f.write('import d from "./timeline.json";\nexport const TIMELINE = d;\n')
        r = subprocess.run([sys.executable, GATES, self.video, "--config", self.cfg,
                            "--timeline", tl_ts], capture_output=True, text=True)
        self.assertTrue(rows(r.stdout)["G1 timeline present"]["pass"])


if __name__ == "__main__":
    unittest.main()

