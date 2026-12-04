import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/exoverse/bin/exoverse-plugin"


class StructuredRubricTest(unittest.TestCase):
    def test_freeze_grade_and_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)

            def write(filename, data):
                path = root / filename
                path.write_text(json.dumps(data, sort_keys=True, separators=(",", ":")))
                return path

            def cli(*args, status=0, tool="rubric"):
                run = subprocess.run([sys.executable, str(PLUGIN), tool, *map(str, args)],
                                     text=True, capture_output=True)
                self.assertEqual(run.returncode, status, run.stdout + run.stderr)
                return json.loads(run.stdout)

            rubric = {
                "schema": "exoverse.structured-rubric.v1",
                "criteria": {"review": {"weight": 3, "required": True},
                             "source": {"weight": 1, "required": False}},
                "references": {"one": {"review": True, "source": "r7"},
                               "two": {"review": True, "source": "r8"}},
            }
            source = write("rubric.json", rubric)
            frozen = root / "frozen.json"
            seal = cli("freeze", source, "--out", frozen)["sha256"]
            attempts = write("attempts.json", {
                "one": {"baseline": {"status": "error"},
                        "candidate": {"status": "completed", "output": {"review": True}}},
                "two": {"baseline": {"status": "missing"},
                        "candidate": {"status": "completed", "output": {"review": 1, "source": "wrong"}}},
            })
            receipt = root / "receipt.json"
            result = cli("score", frozen, attempts, "--rubric-sha256", seal, "--out", receipt)
            evidence = json.loads(receipt.read_bytes())
            one, two = (evidence["results"][case] for case in ("one", "two"))
            self.assertIsNone(one["baseline"]["score"])
            self.assertEqual(two["baseline"]["status"], "missing")
            self.assertEqual(one["candidate"]["score"], {"earned": 3, "possible": 4})
            self.assertEqual(one["candidate"]["criteria"]["source"], "missing")
            self.assertTrue(one["candidate"]["required_passed"])
            self.assertEqual(two["candidate"]["score"]["earned"], 0)
            self.assertFalse(two["candidate"]["required_passed"])
            self.assertTrue(cli("verify", receipt, "--sha256", result["sha256"])["verified"])
            ambiguous = root / "ambiguous.json"
            ambiguous.write_bytes(source.read_bytes().replace(b'"weight":3', b'"weight":3,"weight":9'))
            rejected = cli("freeze", ambiguous, "--out", root / "ambiguous-frozen.json", status=1)
            self.assertIn("Duplicate JSON key: weight", rejected["error"])
            ambiguous.write_bytes(attempts.read_bytes().replace(b'"review":true', b'"review":true,"review":false'))
            rejected = cli("score", frozen, ambiguous, "--rubric-sha256", seal,
                           "--out", root / "ambiguous-receipt.json", status=1)
            self.assertIn("Duplicate JSON key: review", rejected["error"])
            rubric["criteria"]["review"]["weight"] = 1
            output = root / "rejected.json"
            drift = cli("score", write("drift.json", rubric), attempts, "--rubric-sha256", seal,
                        "--out", output, status=1)
            self.assertIn("retained fingerprint", drift["error"])
            self.assertFalse(output.exists())
            one["candidate"]["score"]["earned"] = 4
            forged = write("forged.json", evidence)
            rejection = cli("verify", forged, "--sha256", hashlib.sha256(forged.read_bytes()).hexdigest(), status=1)
            self.assertIn("did not reproduce", rejection["error"])

            author, recipient = root / "author.sqlite", root / "recipient.sqlite"
            workflow = PLUGIN.parents[3] / "examples/review-workflow.json"
            question = "How does the structured rubric compare with the workflow?"
            for database in (author, recipient):
                cli(database, "init", "--question", question, tool="project")
            workflow_sha = cli(author, "run", workflow, tool="project")["sha256"]
            cli(author, "import", receipt, "--sha256", result["sha256"], tool="project")
            paper = root / "paper.md"
            cli(author, "draft", paper, tool="project")
            self.assertIn("Weighted structured-output rubric", paper.read_text())
            self.assertIn(seal, paper.read_text())
            self.assertIn('"unmatched_cases": 2', paper.read_text())
            self.assertIn('"mean_normalized_delta": null', paper.read_text())
            self.assertNotIn("r7", paper.read_text())
            cli(recipient, "import", forged, "--sha256", hashlib.sha256(forged.read_bytes()).hexdigest(),
                tool="project", status=1)
            rubric_export, workflow_export = root / "rubric-export.json", root / "workflow-export.json"
            cli(author, "export", result["sha256"], rubric_export, tool="project")
            cli(author, "export", workflow_sha, workflow_export, tool="project")
            self.assertEqual(rubric_export.read_bytes(), receipt.read_bytes())
            cli(recipient, "import", rubric_export, "--sha256", result["sha256"], tool="project")
            cli(recipient, "import", workflow_export, "--sha256", workflow_sha, tool="project")
            self.assertTrue(cli(recipient, "verify", paper, tool="project")["verified"])
            paper.write_bytes(paper.read_bytes() + b"changed")
            self.assertIn("did not reproduce", cli(recipient, "verify", paper, tool="project", status=1)["error"])

            analysis = cli("analyze", receipt, "--sha256", result["sha256"])
            self.assertEqual(analysis["unmatched_cases"], 2)
            self.assertEqual(analysis["arm_status_counts"]["baseline"], {"scored": 0, "missing": 1, "error": 1})
            self.assertIsNone(analysis["candidate_minus_baseline"]["mean_normalized_delta"])
            matched = json.loads(attempts.read_bytes())
            matched["one"]["baseline"] = {"status": "completed", "output": {"review": False, "source": "r7"}}
            matched["two"]["baseline"] = {"status": "completed", "output": {}}
            matched_receipt = root / "matched-receipt.json"
            matched_seal = cli("score", frozen, write("matched.json", matched), "--rubric-sha256", seal,
                               "--out", matched_receipt)["sha256"]
            report = cli("analyze", matched_receipt, "--sha256", matched_seal)
            self.assertEqual(report["matched_cases"], 2)
            self.assertEqual(report["candidate_minus_baseline"], {
                "improved": 1, "regressed": 0, "tied": 1,
                "mean_normalized_delta": {"numerator": 1, "denominator": 4},
                "case_weight_deltas": {"one": 2, "two": 0},
            })
            self.assertEqual(report["criterion_transitions"]["source"], {"missing_to_fail": 1, "pass_to_missing": 1})
            cli(author, "import", matched_receipt, "--sha256", matched_seal, tool="project")
            cli(recipient, "import", matched_receipt, "--sha256", matched_seal, tool="project")
            updated_paper = root / "paper-with-matched.md"
            cli(author, "draft", updated_paper, tool="project")
            sections = updated_paper.read_text().split("### Study")
            section = next(row for row in sections if row.startswith(f" `{matched_seal}`"))
            summary = json.loads(section.split("```json\n", 1)[1].split("```", 1)[0])
            self.assertEqual(summary["paired_analysis"], report)
            self.assertTrue(cli(recipient, "verify", updated_paper, tool="project")["verified"])
            self.assertIn("did not reproduce",
                          cli("analyze", forged, "--sha256", hashlib.sha256(forged.read_bytes()).hexdigest(),
                              status=1)["error"])
