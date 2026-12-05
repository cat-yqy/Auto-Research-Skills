import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".agents/skills"
sys.path.insert(0, str(SKILLS / "researchclaw/scripts"))
sys.path.insert(0, str(SKILLS / "researchclaw-discovery/scripts"))
import evidence
import lookup
import search


class ToolsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_native_install_is_idempotent_and_preserves_conflicts(self):
        project = self.root / "研究项目"
        project.mkdir()
        cmd = [sys.executable, str(ROOT / "scripts/install.py"), "--project", str(project)]
        target = project / ".agents/skills"
        conflict = target / "researchclaw-writing/SKILL.md"
        conflict.parent.mkdir(parents=True)
        conflict.write_text("Existing user skill.")
        first = subprocess.run(cmd, capture_output=True, check=False)
        self.assertNotEqual(first.returncode, 0)
        self.assertEqual(list(target.iterdir()), [conflict.parent])
        self.assertEqual(conflict.read_text(), "Existing user skill.")
        conflict.parent.rename(target / "personal-writing")
        subprocess.run(cmd, check=True, capture_output=True)
        second = subprocess.check_output(cmd, text=True)
        self.assertIn("0 new links", second)
        self.assertEqual(len(list(target.glob("researchclaw*/SKILL.md"))), 6)
        flow = target / "researchclaw/scripts/flow.py"
        subprocess.run(
            [sys.executable, str(flow), "init", str(project / "run"), "--topic", "安装测试"],
            cwd=project,
            check=True,
            capture_output=True,
        )

    def test_finite_duplicate_and_raw_measurements(self):
        raw = self.root / "raw.json"
        raw.write_text('{"scores":[{"mae":1.25}]}')
        ledger = self.root / "measurements.jsonl"
        row = {
            "kind": "measured",
            "status": "ok",
            "dataset": "v1",
            "split": "test",
            "condition": "A",
            "metric": "mae",
            "unit": "target",
            "replicate": "1",
            "value": 1.25,
            "source": "raw.json",
            "locator": "/scores/0/mae",
        }
        skipped = {"kind": "simulated", "status": "ok", "reason": "Fixture run"}
        ledger.write_text("\n".join(map(json.dumps, (row, skipped))))
        summary = evidence.summarize(self.root, [ledger])
        self.assertIsNone(summary["groups"][0]["sd"])
        self.assertEqual(len(summary["excluded"]), 1)
        for records, message in (
            ([row, row], "duplicate"),
            ([dict(row, value=float("nan"))], "finite"),
            ([dict(row, value=2)], "differs"),
            ([dict(row, locator="scores.4.mae")], "missing"),
            ([skipped], "No successful"),
        ):
            with self.subTest(message=message):
                ledger.write_text("\n".join(map(json.dumps, records)))
                with self.assertRaisesRegex(ValueError, message):
                    evidence.summarize(self.root, [ledger])

    def test_citation_formats_and_removed_originals(self):
        paper = self.root / "final.md"
        paper.write_text(
            "Local evidence [@alpha; @beta, p. 5] and \\citep[cf.]{alpha,beta}.\n"
            "<!-- [@hidden] -->\n```text\n[@example]\n```\n"
        )
        bib = self.root / "final.bib"
        bib.write_text("@article{alpha,\n title={A}\n}\n@inproceedings{beta,\n title={B}\n}\n")
        previous = self.root / "original.bib"
        previous.write_text(bib.read_text() + "@article{old,\n title={Old}\n}\n")
        report = self.root / "report.json"
        entries = [
            {"key": k, "status": "verified", "action": "keep", "record": "fixture", "support": "page 1"}
            for k in ("alpha", "beta")
        ]
        report.write_text(json.dumps({"entries": entries}))
        with self.assertRaisesRegex(ValueError, "missing from audit"):
            evidence.check_citations(paper, bib, report, previous)
        entries.append(
            {"key": "old", "action": "remove", "status": "unresolved", "reason": "Unconfirmed identity"}
        )
        report.write_text(json.dumps({"entries": entries}))
        self.assertEqual(
            evidence.check_citations(paper, bib, report, previous), {"retained": 2, "audited": 3}
        )
        entries[0]["status"] = "unresolved"
        report.write_text(json.dumps({"entries": entries}))
        with self.assertRaisesRegex(ValueError, "lacks verified"):
            evidence.check_citations(paper, bib, report)

    def test_doi_conflict_and_title_fallback(self):
        paper = {
            "title": "The Accuracy of Floating Point Summation",
            "doi": "10.1137/0914050",
            "year": 1993,
            "authors": ["Nicholas J. Higham"],
        }
        with (
            patch.object(lookup, "crossref", return_value=[paper]),
            patch.object(lookup, "openalex") as secondary,
        ):
            result = lookup.lookup("A different paper", paper["doi"])
            self.assertEqual(result["status"], "needs_review")
            secondary.assert_not_called()
        with (
            patch.object(lookup, "crossref", side_effect=ValueError("HTTP 429")),
            patch.object(lookup, "datacite", side_effect=ValueError("HTTP 404")),
            patch.object(lookup, "openalex", return_value=[paper]),
        ):
            result = lookup.lookup(paper["title"], "https://doi.org/" + paper["doi"], year=1993)
            self.assertEqual(result["status"], "metadata_match")
            self.assertEqual(result["matched"]["authors"], paper["authors"])
            self.assertEqual(len(result["attempts"]), 3)

    def test_packaged_figure_paths(self):
        paper = self.root / "paper_final_verified.md"
        paper.write_text("![Result](<figures/my plot.svg>)")
        with self.assertRaisesRegex(ValueError, "figures/"):
            evidence.check_figures(self.root)
        figures = self.root / "figures"
        figures.mkdir()
        (figures / "my plot.svg").write_text("<svg/>")
        evidence.check_figures(self.root)
        paper.write_text("![Result](../draft.svg)")
        with self.assertRaisesRegex(ValueError, "figures/"):
            evidence.check_figures(self.root)

    def test_offline_search_and_failure_reporting(self):
        export = self.root / "local.jsonl"
        export.write_text(
            '{"title":"The Accuracy of Floating Point Summation","doi":"10.1137/0914050"}\n'
            '{"title":"The Accuracy of Floating Point Summation","doi":"https://doi.org/10.1137/0914050"}\n'
        )
        out = self.root / "collect"
        cmd = [sys.executable, search.__file__, "--import-jsonl", str(export), "--out", str(out)]
        subprocess.run(cmd, check=True, capture_output=True)
        candidate = json.loads((out / "candidates.jsonl").read_text())
        self.assertEqual([h["line"] for h in candidate["hits"]], [1, 2])
        self.assertEqual(json.loads((out / "search_log.json").read_text())["unique"], 1)
        self.assertNotEqual(subprocess.run(cmd, capture_output=True, check=False).returncode, 0)

        out = self.root / "provider-test"
        argv = ["search.py", "--query", "summation", "--out", str(out)]
        fixture = {"title": "A test record", "url": "local-file", "authors": ["A"]}

        def unavailable(query, limit):
            raise ValueError("HTTP 429")

        with (
            patch.object(sys, "argv", argv),
            redirect_stdout(io.StringIO()),
            patch.dict(
                search.BACKENDS,
                openalex=unavailable,
                semantic_scholar=lambda q, n: [fixture],
                arxiv=lambda q, n: [fixture],
            ),
        ):
            search.main()
        log = json.loads((out / "search_log.json").read_text())
        self.assertEqual([x["status"] for x in log["queries"]], ["error", "ok", "ok"])
        self.assertEqual(log["unique"], 1)
