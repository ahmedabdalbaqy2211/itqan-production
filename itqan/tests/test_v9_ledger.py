"""سجل النشر — الاختبارات اللي بتفشل لو نشر حصل من غير سطر أو من غير اعتماد.

The ledger is the only record that survives a session. Every test writes a real
entry through the CLI and asserts what the ledger refuses.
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

LEDGER = os.path.join(ROOT, "scripts", "publish_ledger.py")
SHA = "a" * 64


def run(args):
    return subprocess.run([sys.executable, LEDGER] + args, capture_output=True, text=True)


def good_entry(**over):
    entry = {
        "project_id": "film-12",
        "platform": "instagram",
        "post_url": "https://www.instagram.com/reel/abc123/",
        "published_at": "2026-12-20T17:00:00+02:00",
        "media_sha256": SHA,
        "caption_sha256": "b" * 64,
        "pack": "platform-packs/instagram.json",
        "approval": {"by": "owner", "at": "2026-12-19"},
        "checks_after": [{"at": "2026-12-21", "what": "المنشور ظاهر", "result": "ظاهر"}],
        "monitor": {"next_check_at": "2026-12-27", "status": "pending"},
    }
    entry.update(over)
    return entry


def good_pack(**over):
    pack = {
        "project_id": "film-12",
        "platform": "instagram",
        "media_file": "delivery/final.mp4",
        "cover_file": "delivery/cover.jpg",
        "title": "الوزرة",
        "caption": "الوزرة بتحمي الحيطة من الماية",
        "final_video_approved": True,
        "publish_approved": True,
        "publish_status": "published",
    }
    pack.update(over)
    return pack


class PublishLedger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ledger-")
        self.job = os.path.join(self.tmp, "job")
        self.packs = os.path.join(self.job, "platform-packs")
        os.makedirs(self.packs)
        self.ledger = os.path.join(self.job, "publish-ledger.jsonl")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def entry_file(self, entry):
        path = os.path.join(self.tmp, "entry.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(entry, f, ensure_ascii=False)
        return path

    def pack_file(self, pack, name="instagram.json"):
        path = os.path.join(self.packs, name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(pack, f, ensure_ascii=False)
        return path

    def append(self, entry, pack=None):
        args = ["append", "--ledger", self.ledger, "--entry", self.entry_file(entry)]
        if pack is not None:
            args += ["--pack", self.pack_file(pack)]
        return run(args)

    def test_a_good_publish_is_recorded(self):
        r = self.append(good_entry(), good_pack())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        lines = [l for l in open(self.ledger, encoding="utf-8").read().splitlines() if l.strip()]
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0])["project_id"], "film-12")

    def test_missing_owner_approval_is_refused(self):
        r = self.append(good_entry(approval={"by": "publisher", "at": "2026-12-19"}))
        self.assertEqual(r.returncode, 1)
        self.assertIn("المالك", r.stdout)

    def test_approval_without_a_date_is_refused(self):
        r = self.append(good_entry(approval={"by": "owner", "at": ""}))
        self.assertEqual(r.returncode, 1)

    def test_an_unapproved_pack_is_refused(self):
        r = self.append(good_entry(), good_pack(publish_approved=False))
        self.assertEqual(r.returncode, 1)
        self.assertIn("النشر نفسه مش معتمد", r.stdout)

    def test_an_unapproved_video_is_refused(self):
        r = self.append(good_entry(), good_pack(final_video_approved=False))
        self.assertEqual(r.returncode, 1)
        self.assertIn("الفيديو النهائي مش معتمد", r.stdout)

    def test_pack_platform_mismatch_is_refused(self):
        r = self.append(good_entry(), good_pack(platform="tiktok"))
        self.assertEqual(r.returncode, 1)

    def test_the_same_publish_twice_is_refused(self):
        self.assertEqual(self.append(good_entry()).returncode, 0)
        r = self.append(good_entry())
        self.assertEqual(r.returncode, 1)
        self.assertIn("متسجل قبل كده", r.stdout)

    def test_a_second_publish_of_the_same_film_is_refused(self):
        self.assertEqual(self.append(good_entry()).returncode, 0)
        r = self.append(good_entry(post_url="https://www.instagram.com/reel/zzz999/"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("L2", r.stdout)

    def test_a_bad_sha_is_refused(self):
        r = self.append(good_entry(media_sha256="abc"))
        self.assertEqual(r.returncode, 1)

    def test_an_unknown_platform_is_refused(self):
        r = self.append(good_entry(platform="myspace"))
        self.assertEqual(r.returncode, 1)

    def test_verify_fails_on_an_empty_ledger(self):
        r = run(["verify", "--ledger", self.ledger])
        self.assertEqual(r.returncode, 1)

    def test_verify_passes_on_a_recorded_publish(self):
        self.append(good_entry())
        r = run(["verify", "--ledger", self.ledger])
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_a_published_pack_with_no_ledger_line_fails(self):
        self.append(good_entry())
        self.pack_file(good_pack(platform="tiktok", project_id="film-13"), "tiktok.json")
        r = run(["verify", "--ledger", self.ledger, "--packs", self.packs])
        self.assertEqual(r.returncode, 1)
        self.assertIn("tiktok.json", r.stdout)

    def test_a_broken_line_fails_verify(self):
        with open(self.ledger, "w", encoding="utf-8") as f:
            f.write('{"project_id": "film-12"}\n')
        r = run(["verify", "--ledger", self.ledger])
        self.assertEqual(r.returncode, 1)

    def test_due_lists_the_post_publish_check(self):
        self.append(good_entry(monitor={"next_check_at": "2020-01-01", "status": "pending"}))
        r = run(["verify", "--ledger", self.ledger, "--due"])
        report = json.loads(r.stdout)
        self.assertTrue(report["due"], "الفحص المتأخر لازم يظهر في --due")

    def test_done_monitoring_is_not_due(self):
        self.append(good_entry(monitor={"next_check_at": "2020-01-01", "status": "done"}))
        r = run(["verify", "--ledger", self.ledger, "--due"])
        self.assertEqual(json.loads(r.stdout)["due"], [])

    def test_the_schema_is_a_real_schema(self):
        schema = load("schemas/publish-ledger.schema.json")
        self.assertIn("$schema", schema)
        self.assertIn("properties", schema)
        self.assertIn("post_url", schema["required"])


if __name__ == "__main__":
    unittest.main()
