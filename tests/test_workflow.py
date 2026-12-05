"""Exercise the installed CLI from a different cwd with local contract fixtures."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".agents/skills/researchclaw/scripts"
EXAMPLE = ROOT / "examples/summation.py"
TEST_BIB = "@article{higham1993,\n title={The Accuracy of Floating Point Summation},\n doi={10.1137/0914050}\n}\n"


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value if isinstance(value, str) else json.dumps(value) + "\n", encoding="utf-8")


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.run_dir = self.base / "run with spaces"

    def cli(self, command, *args, success=True):
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "flow.py"), command, str(self.run_dir), *args],
            cwd=self.base,
            text=True,
            capture_output=True,
            check=False,
        )
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout
        self.assertNotEqual(result.returncode, 0, result.stdout)
        return result.stderr

    def init(self, *options):
        return json.loads(self.cli("init", "--topic", "Offline summation contract fixture", *options))

    def status(self):
        return json.loads(self.cli("status"))

    def current(self, command, *args, success=True):
        return self.cli(command, "--at", self.status()["at"], *args, success=success)

    def populate(self, s, decision="PROCEED"):
        n = s["stage"]
        folder = Path(s["output_dir"])
        for name in s["outputs"]:
            if name.endswith("/"):
                write(folder / name / "fixture.txt", "Offline workflow contract fixture.\n")
            elif name.endswith(".json"):
                write(folder / name, {"fixture_for_stage": n})
            elif name.endswith(".jsonl"):
                write(folder / name, {"id": "W1"})
            elif name.endswith(".yaml"):
                write(folder / name, "fixture: local\n")
            else:
                write(folder / name, "Local contract fixture for step " + str(n))
        if n == 4:
            write(
                folder / "candidates.jsonl",
                {
                    "id": "W1",
                    "title": "The Accuracy of Floating Point Summation",
                    "source": "local fixture",
                    "doi": "10.1137/0914050",
                },
            )
        elif n == 5:
            write(
                folder / "screening.jsonl",
                {"id": "W1", "decision": "include", "reason": "Relevant to floating point summation"},
            )
        elif n == 12:
            if s["study"] == "empirical":
                batch = folder / "batch"
                subprocess.run([sys.executable, str(EXAMPLE), str(batch)], check=True)
                for p in batch.iterdir():
                    shutil.move(str(p), str(folder / "runs" / p.name))
                batch.rmdir()
            else:
                write(
                    folder / "evidence.jsonl",
                    {
                        "id": "E1",
                        "claim": "Identity checked in test fixture",
                        "source": "local source",
                        "locator": "record 1",
                        "status": "checked",
                    },
                )
        elif n == 14:
            if s["study"] == "empirical":
                ledger = Path(s["inputs"]["12"]) / "runs/measurements.jsonl"
                result = subprocess.check_output(
                    [
                        sys.executable,
                        str(SCRIPTS / "evidence.py"),
                        "metrics",
                        "--root",
                        str(self.run_dir),
                        str(ledger),
                    ],
                    text=True,
                )
                write(folder / "experiment_summary.json", result)
            else:
                write(
                    folder / "evidence_map.json",
                    {"links": [{"finding": "Fixture", "evidence_ids": ["E1"]}]},
                )
        elif n == 15:
            write(folder / "decision_structured.json", {"decision": decision})
        elif n in (17, 19):
            write(
                folder / "claims.jsonl",
                {"id": "C1", "claim": "Fixture", "source": "analysis.md", "locator": "table 1"},
            )
        elif n == 20:
            write(
                folder / "quality_report.json",
                {"score_1_to_10": 8, "verdict": "pass", "blocking_issues": []},
            )
        elif n == 22:
            write(folder / "paper_final.md", "Original export [@higham1993].")
            write(folder / "references.bib", TEST_BIB)
        elif n == 23:
            write(folder / "paper_final_verified.md", "Reconciled export [@higham1993].")
            write(folder / "references_verified.bib", TEST_BIB)
            write(
                folder / "verification_report.json",
                {
                    "entries": [
                        {
                            "key": "higham1993",
                            "action": "keep",
                            "status": "verified",
                            "record": "local metadata fixture",
                            "support": "fixture linking the study title",
                        }
                    ]
                },
            )
        return folder

    def until(self, number):
        s = self.status()
        while s["stage"] < number:
            self.populate(s)
            s = json.loads(self.cli("finish", "--at", s["at"]))
            self.assertEqual(s["status"], "working", s)
        return s

    def test_empirical_pipeline_and_verified_bundle(self):
        self.init("--mode", "full-auto")
        s = self.until(14)
        stage14 = self.populate(s)
        summary = json.loads((stage14 / "experiment_summary.json").read_text())
        actual = {(g["dataset"], g["condition"]): (g["n"], g["mean"]) for g in summary["groups"]}
        self.assertEqual(actual[("large-scale", "sequential")], (5, 5.8))
        self.assertEqual(actual[("large-scale", "fsum")], (5, 0.0))
        summary["groups"][0]["mean"] = 63
        write(stage14 / "experiment_summary.json", summary)
        self.assertIn("differs", self.current("finish", success=False))
        self.assertIn("stage 23", self.cli("bundle", success=False))
        s = self.until(20)
        folder = self.populate(s)
        write(
            folder / "quality_report.json",
            {"score_1_to_10": 10, "verdict": "pass", "blocking_issues": ["unresolved number"]},
        )
        self.assertIn("blocking", self.current("finish", success=False))
        s = self.until(23)
        folder = self.populate(s)
        write(folder / "paper_final_verified.md", "Unexpected key [@missing].")
        self.assertIn("missing", self.current("finish", success=False))
        self.populate(s)
        self.assertEqual(json.loads(self.current("finish"))["status"], "complete")
        package = Path(self.cli("bundle").strip())
        self.assertEqual((package / "paper_final.md").read_text(), "Reconciled export [@higham1993].")
        self.assertIn("references.bib", json.loads((package / "manifest.json").read_text()))
        self.assertEqual(self.cli("bundle").strip(), str(package))
        write(package / "paper_final.md", "User edits.")
        self.assertIn("differs", self.cli("bundle", success=False))
        self.assertEqual((package / "paper_final.md").read_text(), "User edits.")

    def test_gate_edit_reject_resume_and_old_approvals(self):
        self.init()
        s = self.until(5)
        folder = self.populate(s)
        old = json.loads(self.current("finish"))
        self.assertEqual(old["status"], "review")
        write(
            folder / "screening.jsonl",
            {"id": "W1", "decision": "include", "reason": "Reassessed selection"},
        )
        self.assertIn(
            "changed", self.cli("approve", "--at", old["at"], "--reason", "Fixture", success=False)
        )
        updated = json.loads(self.current("finish"))
        self.assertNotEqual(old["at"], updated["at"])
        self.assertIn(
            "Stale", self.cli("approve", "--at", old["at"], "--reason", "Fixture", success=False)
        )
        rejected = json.loads(self.current("reject", "--reason", "Collect a closer baseline"))
        self.assertEqual((rejected["stage"], rejected["at"]), (4, "04.2"))
        self.assertTrue(folder.is_dir())
        self.assertEqual(
            json.loads(self.current("block", "--reason", "Offline library unavailable"))["status"],
            "blocked",
        )
        self.current("finish", success=False)
        self.assertEqual(
            json.loads(self.current("resume", "--reason", "Restored library"))["at"], "04.2"
        )
        self.populate(self.status())
        s = json.loads(self.current("finish"))
        self.assertEqual(s["inputs"]["4"], rejected["output_dir"])
        self.populate(s)
        self.current("finish")
        self.assertEqual(
            json.loads(self.current("approve", "--reason", "Human decision in fixture"))["stage"], 6
        )

    def test_documentary_trace_and_finalization(self):
        self.init("--study", "documentary", "--mode", "full-auto")
        s = self.until(13)
        stage13 = self.populate(s)
        write(
            stage13 / "evidence.jsonl",
            {
                "id": "E2",
                "claim": "Supplement",
                "source": "record",
                "locator": "p. 2",
                "status": "checked",
            },
        )
        s = json.loads(self.current("finish"))
        folder = self.populate(s)
        write(
            folder / "evidence_map.json",
            {"links": [{"finding": "Fixture", "evidence_ids": ["unknown"]}]},
        )
        self.assertIn("checked evidence", self.current("finish", success=False))
        write(
            folder / "evidence_map.json",
            {"links": [{"finding": "Supplemented", "evidence_ids": ["E1", "E2"]}]},
        )
        self.current("finish")
        s = self.until(23)
        self.populate(s)
        self.current("finish")
        dest = Path(self.cli("bundle").strip())
        self.assertTrue((dest / "materials").is_dir())
        self.assertTrue((dest / "evidence_map.json").is_file())
        self.assertFalse((dest / "code").exists())
        write(Path(s["inputs"]["19"]) / "paper_revised.md", "Edited an accepted input")
        self.assertIn("changed", self.cli("verify", success=False))
        s = json.loads(
            self.current("reopen", "--from-stage", "19", "--reason", "Revise the evidence scope")
        )
        self.assertEqual(s["at"], "19.2")
        self.assertTrue(dest.is_dir())
        self.cli("verify")

    def test_research_decisions_and_limit(self):
        self.init("--mode", "full-auto")
        for decision, target in (("REFINE", 13), ("PIVOT", 8), ("REFINE", 15)):
            s = self.until(15)
            folder = self.populate(s, decision)
            s = json.loads(self.current("finish"))
            self.assertEqual(s["stage"], target)
            self.assertTrue((folder / "decision_structured.json").is_file())
        self.assertEqual((s["status"], s["decision_loops"]), ("blocked", 2))

    def test_design_and_quality_rejection_use_distinct_targets(self):
        self.init("--mode", "full-auto")
        self.until(9)
        redesign = json.loads(self.current("reject", "--reason", "Competing hypotheses need revision"))
        self.assertEqual(redesign["at"], "08.2")
        self.until(20)
        first_outline = self.run_dir / "stage-16/v1/outline.md"
        rewrite = json.loads(self.current("reject", "--reason", "Outline overstates the evidence"))
        self.assertEqual(rewrite["at"], "16.2")
        self.assertTrue(first_outline.is_file())

    def test_atomic_profile_gate_and_refine_target(self):
        self.init("--mode", "full-auto", "--profile", "hep_ph", "--engine", "atomic")
        s = self.until(10)
        self.assertIn("collider_plan.md", s["outputs"])
        self.populate(s)
        self.assertEqual(json.loads(self.current("finish"))["status"], "review")
        self.assertEqual(json.loads(self.current("reject", "--reason", "Revisit plan"))["stage"], 9)
        self.populate(self.until(10))
        self.current("finish")
        self.current("approve", "--reason", "Plan reviewed in test")
        self.populate(self.until(15), "REFINE")
        self.assertEqual(json.loads(self.current("finish"))["stage"], 12)

    def test_simultaneous_finish_and_missing_outputs(self):
        s = self.init("--mode", "full-auto")
        self.assertIn("Missing", self.current("finish", success=False))
        self.populate(s)
        cmd = [sys.executable, str(SCRIPTS / "flow.py"), "finish", str(self.run_dir), "--at", s["at"]]
        processes = [
            subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(2)
        ]
        for process in processes:
            process.communicate(timeout=10)
        self.assertEqual(sorted(p.returncode for p in processes), [0, 1])
        self.assertEqual(self.status()["at"], "02.1")
