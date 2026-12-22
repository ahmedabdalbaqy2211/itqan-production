"""عقود المراحل والحكم — الاختبارات اللي بتفشل لو الحكم ساب مخرج وحش يعدي.

The judge is only worth having if a bad artifact cannot pass it. Every test here
builds a project in a temp dir, runs the real judge, and asserts the verdict.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT, load  # noqa: E402

JUDGE = os.path.join(ROOT, "scripts", "judge.py")
CONTRACTS = os.path.join(ROOT, "schemas", "stage-contracts.json")
LIMITS = os.path.join(ROOT, "schemas", "limits.json")
ARTIFACT_TYPES = {"markdown", "json", "media", "dir", "ledger", "claims"}


def run(args):
    return subprocess.run([sys.executable, JUDGE] + args, capture_output=True, text=True)


def verdict(out):
    return json.loads(out or "{}")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True) if os.path.dirname(path) else None
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class ContractShape(unittest.TestCase):
    def test_contracts_parse_and_cover_nine_stages(self):
        data = load("schemas/stage-contracts.json")
        stages = data["stages"]
        self.assertEqual(len(stages), 9, "خط الإنتاج تسع مراحل")
        self.assertEqual(len({s["id"] for s in stages}), 9, "معرّفات مكررة")
        self.assertEqual(data["judge"]["script"], "scripts/judge.py")

    def test_every_stage_declares_role_inputs_outputs_gate(self):
        for stage in load("schemas/stage-contracts.json")["stages"]:
            for key in ("id", "stage", "role", "role_ar", "mission", "inputs", "outputs",
                        "gate", "approval", "why"):
                self.assertIn(key, stage, "%s ناقصها %s" % (stage.get("id"), key))
            self.assertTrue(stage["outputs"], stage["id"])
            self.assertIn(stage["approval"], ("owner", "none"), stage["id"])
            for out in stage["outputs"]:
                self.assertIn(out["type"], ARTIFACT_TYPES, "%s: نوع مخرج مش معروف" % stage["id"])
                if out.get("schema"):
                    self.assertTrue(os.path.isfile(os.path.join(ROOT, out["schema"])),
                                    "%s: schema مش موجود %s" % (stage["id"], out["schema"]))

    def test_handoffs_chain_without_gaps(self):
        stages = load("schemas/stage-contracts.json")["stages"]
        for current, following in zip(stages, stages[1:]):
            self.assertEqual(current["hands_off_to"], following["id"],
                             "%s مابتسلّمش لـ%s" % (current["id"], following["id"]))
        self.assertIsNone(stages[-1]["hands_off_to"], "آخر مرحلة مابعدها حاجة")

    def test_every_gate_names_a_real_script(self):
        for stage in load("schemas/stage-contracts.json")["stages"]:
            command = stage["gate"]["command"]
            self.assertIn("scripts/", command, stage["id"])
            script = command.split("scripts/", 1)[1].split()[0]
            self.assertTrue(os.path.isfile(os.path.join(ROOT, "scripts", script)),
                            "%s: البوابة بتشاور على %s مش موجود" % (stage["id"], script))


class JudgeBlocksBadArtifacts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="judge-")
        self.job = os.path.join(self.tmp, "job")
        os.makedirs(self.job)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def approve(self, stage, by="owner", at="2026-12-23", recorded_by="assistant",
                what="اتعرض عليه ووافق", decision="approved"):
        write(os.path.join(self.job, "approvals.json"),
              json.dumps({"approvals": [{"stage": stage, "decision": decision, "by": by,
                                         "at": at, "recorded_by": recorded_by, "what": what}]},
                         ensure_ascii=False))

    def research(self):
        write(os.path.join(self.job, "brief.md"), "# بريف\n\nفيلم عن الوزرة، الجمهور ملاك جدد.\n")
        write(os.path.join(self.job, "RESEARCH.md"),
              "# بحث\n\n## المصادر\n\n- مصدر: صفحة مصنع السيراميك، تاريخ 2026-12-01\n"
              "- مصدر: كتالوج الدهانات، تاريخ 2026-11-20\n")

    def script(self):
        write(os.path.join(self.job, "script.md"), "# سكريبت\n\nالوزرة بتحمي الحيطة من الماية.\n")
        write(os.path.join(self.job, "fact-check.md"), "# فحص\n\n- مصدر: كتالوج المصنع، تاريخ 2026-12-01\n")
        write(os.path.join(self.job, "claims.json"), json.dumps({"claims": [
            {"id": "C1", "text": "الوزرة بتحمي الحيطة من الماية",
             "source": {"kind": "owner", "ref": "أحمد في المكالمة",
                        "retrieved_at": "2026-12-20", "recorded_by": "assistant"}}]},
            ensure_ascii=False))

    def publish(self):
        write(os.path.join(self.job, "quality-report.json"), json.dumps({"pass": True}))
        os.makedirs(os.path.join(self.job, "delivery"), exist_ok=True)
        write(os.path.join(self.job, "delivery", "final.mp4"), "x" * 64)
        os.makedirs(os.path.join(self.job, "platform-packs"), exist_ok=True)
        write(os.path.join(self.job, "platform-packs", "instagram.json"), "{}")
        write(os.path.join(self.job, "publish-ledger.jsonl"), json.dumps({
            "project_id": "film-12", "platform": "instagram",
            "post_url": "https://www.instagram.com/reel/abc/",
            "published_at": "2026-12-20T17:00:00+02:00"}) + "\n")

    def test_only_two_stages_ask_the_owner(self):
        stages = load("schemas/stage-contracts.json")["stages"]
        asking = [s["id"] for s in stages if s["approval"] == "owner"]
        self.assertEqual(asking, ["04-storyboard", "09-publish"],
                         "المالك بيوافق في مرحلتين بس: الستوري بورد والنشر")

    def test_automatic_stages_pass_with_no_approval_file(self):
        self.script()
        self.assertFalse(os.path.exists(os.path.join(self.job, "approvals.json")))
        r = run(["--stage", "03-script", "--project", self.job])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(verdict(r.stdout)["verdict"], "PASS")

    def test_passes_a_complete_stage(self):
        self.research()
        r = run(["--stage", "01-research", "--project", self.job])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_missing_output_fails(self):
        self.research()
        os.unlink(os.path.join(self.job, "RESEARCH.md"))
        r = run(["--stage", "01-research", "--project", self.job])
        self.assertEqual(r.returncode, 1)
        self.assertIn("RESEARCH.md", json.dumps(verdict(r.stdout)["reasons"], ensure_ascii=False))

    def test_empty_output_fails(self):
        self.research()
        write(os.path.join(self.job, "RESEARCH.md"), "   \n")
        r = run(["--stage", "01-research", "--project", self.job])
        self.assertEqual(r.returncode, 1)

    def test_unresolved_placeholder_fails(self):
        self.research()
        write(os.path.join(self.job, "RESEARCH.md"),
              "# بحث\n\n- مصدر: {{اسم المصدر}} تاريخ 2026-12-01\n- مصدر: كتالوج، تاريخ 2026-11-20\n")
        r = run(["--stage", "01-research", "--project", self.job])
        self.assertEqual(r.returncode, 1)
        self.assertIn("مكان فاضي", json.dumps(verdict(r.stdout)["reasons"], ensure_ascii=False))

    def test_missing_required_phrase_fails(self):
        self.research()
        write(os.path.join(self.job, "RESEARCH.md"), "# بحث\n\nكلام كتير من غير إشارة لأي حاجة، وكل الأرقام جاية من الدماغ.\n")
        r = run(["--stage", "01-research", "--project", self.job])
        self.assertEqual(r.returncode, 1)

    def test_the_producer_cannot_judge_itself(self):
        self.research()
        r = run(["--stage", "01-research", "--project", self.job, "--actor", "researcher"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("قاعدة الفصل", json.dumps(verdict(r.stdout)["reasons"], ensure_ascii=False))

    def test_unknown_stage_fails_closed(self):
        self.research()
        r = run(["--stage", "99-made-up", "--project", self.job])
        self.assertEqual(r.returncode, 1)
        self.assertEqual(verdict(r.stdout)["verdict"], "FAIL")

    def test_broken_json_artifact_fails(self):
        write(os.path.join(self.job, "remotion", "config.json"), "{not json")
        r = run(["--stage", "05-motion", "--project", self.job])
        self.assertEqual(r.returncode, 1)

    def test_record_writes_a_verdict_with_hashes(self):
        self.research()
        r = run(["--stage", "01-research", "--project", self.job, "--record"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        path = os.path.join(self.job, "judge-verdicts.jsonl")
        with open(path, encoding="utf-8") as f:
            line = json.loads(f.read().strip())
        self.assertEqual(line["verdict"], "PASS")
        self.assertEqual(line["judged_by"], "judge")
        hashes = [a for a in line["artifacts"] if a["artifact"] == "RESEARCH.md"]
        self.assertEqual(len(hashes[0]["sha256"]), 64)

    def test_publish_without_approval_fails(self):
        self.publish()
        r = run(["--stage", "09-publish", "--project", self.job])
        self.assertEqual(r.returncode, 1)
        reasons = json.dumps(verdict(r.stdout)["reasons"], ensure_ascii=False)
        self.assertTrue("approvals.json" in reasons or "اعتماد" in reasons, reasons)

    def test_publish_passes_with_the_line_the_assistant_records(self):
        self.publish()
        self.approve("09-publish")
        r = run(["--stage", "09-publish", "--project", self.job])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_approval_without_recorded_by_fails(self):
        self.publish()
        self.approve("09-publish", recorded_by="")
        r = run(["--stage", "09-publish", "--project", self.job])
        self.assertEqual(r.returncode, 1)

    def test_approval_without_what_was_approved_fails(self):
        self.publish()
        self.approve("09-publish", what="")
        r = run(["--stage", "09-publish", "--project", self.job])
        self.assertEqual(r.returncode, 1)

    def test_self_approval_by_a_role_does_not_count(self):
        self.publish()
        self.approve("09-publish", by="publisher")
        r = run(["--stage", "09-publish", "--project", self.job])
        self.assertEqual(r.returncode, 1)

    def test_approval_for_another_stage_does_not_count(self):
        self.publish()
        self.approve("04-storyboard")
        r = run(["--stage", "09-publish", "--project", self.job])
        self.assertEqual(r.returncode, 1)


class LimitsReachTheJudge(unittest.TestCase):
    def test_owner_only_limits_exist_and_name_stages(self):
        data = load("schemas/limits.json")
        owner_only = [l for l in data["limits"] if l["autonomy"] == "owner-only"]
        self.assertTrue(owner_only, "لازم يكون فيه حدود بأمر مالك")
        stage_ids = {s["id"] for s in load("schemas/stage-contracts.json")["stages"]}
        for limit in data["limits"]:
            for stage in limit["applies_to_stages"]:
                self.assertIn(stage, stage_ids, "%s بيشاور على مرحلة مش موجودة: %s" % (limit["id"], stage))

    def test_limits_file_is_the_single_declared_list(self):
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "LIMITS.md")))


if __name__ == "__main__":
    unittest.main()
