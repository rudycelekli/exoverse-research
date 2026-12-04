import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/exoverse/bin/exoverse-plugin"


class HarborStudyTest(unittest.TestCase):
    def test_import_verify_and_reject_score_tampering(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            def write(name, data):
                output = root / name
                output.write_text(json.dumps(data, sort_keys=True, separators=(",", ":")))
                return output

            def cli(*args, code=0):
                done = subprocess.run([sys.executable, str(PLUGIN), *map(str, args)],
                                      text=True, capture_output=True)
                self.assertEqual(done.returncode, code, done.stdout + done.stderr)
                return json.loads(done.stdout)

            rubric = write("rubric", {"schema": "exoverse.structured-rubric.v1",
                                      "criteria": {"review": {"weight": 1, "required": True}},
                                      "references": {"one": {"review": True}, "two": {"review": True}}})
            frozen = root / "frozen"
            rubric_sha = cli("rubric", "freeze", rubric, "--out", frozen)["sha256"]

            source = write("protocol", {
                "question": "Does the agent change procedure compliance?",
                "hypothesis": "The candidate complies more often.",
                "environment": {"adapter": "harbor", "task_name": "review", "task_checksum": "fixture-checksum"},
                "rubric": {"minimum_rewards": {"reviewed": 1}, "structured_rubric_sha256": rubric_sha},
                "judge": {"model": "planned"},
                "seeds": [0],
                "budget_microusd": 0,
                "stopping_rule": "One trial per arm.",
                "variables": {"agent": "nop"},
            })
            base, candidate, evidence, draft = (root / x for x in ("base", "candidate", "evidence", "draft"))
            parent = cli("spec", "freeze", source, "--out", base)["sha256"]
            child = cli("spec", "branch", base, "agent", write("replacement", "oracle"),
                        "--parent-sha256", parent, "--out", candidate)["sha256"]

            def trial(agent, reward):
                return {
                    "id": agent, "task_name": "review", "task_checksum": "fixture-checksum",
                    "agent_info": {"name": agent}, "finished_at": "fixture",
                    "config": {"agent": {"name": agent}, "environment": {"type": "docker"}},
                    "exception_info": None, "verifier_result": {"rewards": {"reviewed": reward}},
                }

            left = write("left", trial("nop", 0))
            right = write("right", trial("oracle", 1))
            imported = cli("harbor", "import", base, candidate, left, right,
                           "--parent-sha256", parent, "--candidate-sha256", child, "--out", evidence)
            self.assertEqual([row["passed"] for row in imported["results"]], [False, True])
            self.assertEqual(imported["judge_status"], "pending")
            verified = cli("harbor", "verify", evidence, "--sha256", imported["sha256"], "--draft", draft)
            self.assertTrue(verified["verified"])
            historical_draft = (
                "# Harbor study draft\n\nDoes the agent change procedure compliance?\n\n"
                f"Evidence SHA-256: `{imported['sha256']}`\n\n## Results\n\n"
                f"```json\n{json.dumps(imported['results'], indent=2)}\n```\n\n"
                "## Limitations\n\nScores were recomputed from two imported Harbor trial records. "
                "This verifies the exported records and rubric arithmetic. AI judge status: pending.\n"
            )
            self.assertEqual(draft.read_bytes(), historical_draft.encode())
            reference = write("reference.json", [{"case_id": "one", "expected": "review"}])
            answers = write("answers.json", [{"case_id": "one", "baseline": "skip", "treatment": "review"}])
            key = root / "key.json"
            key_fingerprint = cli("paired", "key", reference, "--out", key)["sha256"]
            paired = root / "paired"
            cli("paired", "score", answers, "--key", key, "--key-sha256", key_fingerprint,
                "--question", "Do answers match?", "--baseline-label", "A", "--treatment-label", "B", "--out", paired)
            paired_evidence = paired / "study.json"
            receipts = [(evidence, imported["sha256"]),
                        (paired_evidence, hashlib.sha256(paired_evidence.read_bytes()).hexdigest())]
            paper, sender, recipient = (root / name for name in ("mixed.md", "author.sqlite", "recipient.sqlite"))
            for project, order in ((sender, receipts), (recipient, list(reversed(receipts)))):
                cli("project", project, "init", "--question", "Can the reviewer reproduce both scores?")
                for artifact, fingerprint in order:
                    cli("project", project, "import", artifact, "--sha256", fingerprint)
            cli("project", sender, "draft", paper)
            self.assertIn("Harbor trial comparison", paper.read_text())
            self.assertIn("Paired exact-match answers", paper.read_text())
            self.assertTrue(cli("project", recipient, "verify", paper)["verified"])
            paper.write_text(paper.read_text() + "Edited")
            cli("project", recipient, "verify", paper, code=1)
            outputs = write("outputs", {"baseline": {"one": {"review": False}},
                                        "candidate": {"one": {"review": True}, "two": {"review": True}}})
            linked = root / "linked"
            scored = cli("harbor-rubric", "score", evidence, frozen, outputs, "--harbor-sha256", imported["sha256"],
                         "--rubric-sha256", rubric_sha, "--out", linked)
            self.assertEqual(scored["analysis"]["matched_cases"], 1)
            self.assertEqual(scored["analysis"]["unmatched_cases"], 1)
            html = root / "review.html"
            verified = cli("harbor-rubric", "verify", linked, "--sha256", scored["sha256"], "--html", html)
            self.assertIn("Criterion outcomes", html.read_text())
            self.assertIn(scored["sha256"], html.read_text())
            rejected_html = root / "rejected.html"
            cli("harbor-rubric", "verify", linked, "--sha256", "0" * 64, "--html", rejected_html, code=1)
            self.assertFalse(rejected_html.exists())
            self.assertTrue(verified["verified"])
            for project in (sender, recipient):
                cli("project", project, "import", linked, "--sha256", scored["sha256"])
            linked_paper = root / "linked.md"
            cli("project", sender, "draft", linked_paper)
            self.assertIn("Harbor comparison with structured rubric", linked_paper.read_text())
            self.assertTrue(cli("project", recipient, "verify", linked_paper)["verified"])
            replacement = json.loads(frozen.read_bytes())
            replacement["criteria"]["review"]["weight"] += 1
            changed_rubric = write("changed-rubric", replacement)
            changed_sha = hashlib.sha256(changed_rubric.read_bytes()).hexdigest()
            rejected = root / "changed-rubric-link"
            error = cli("harbor-rubric", "score", evidence, changed_rubric, outputs,
                        "--harbor-sha256", imported["sha256"], "--rubric-sha256", changed_sha,
                        "--out", rejected, code=1)
            self.assertIn("differs from the frozen Harbor protocol", error["error"])
            self.assertFalse(rejected.exists())
            drift = json.loads(linked.read_bytes())
            drift["outputs"]["baseline"]["one"]["review"] = True
            edited = write("edited-link", drift)
            cli("harbor-rubric", "verify", edited,
                "--sha256", hashlib.sha256(edited.read_bytes()).hexdigest(), code=1)
            canonical_evidence = evidence.read_bytes()
            corrupted = json.loads(canonical_evidence)
            corrupted["results"][0]["passed"] = True
            write("evidence", corrupted)
            cli("harbor", "verify", evidence, "--sha256", hashlib.sha256(evidence.read_bytes()).hexdigest(), code=1)
            extra = json.loads(canonical_evidence)
            extra["trials"].append(trial("extra", 0))
            write("evidence", extra)
            cli("harbor", "verify", evidence, "--sha256", hashlib.sha256(evidence.read_bytes()).hexdigest(), code=1)
            drifted = trial("oracle", 1)
            drifted["config"]["extra_instructions"] = "The agent received additional instructions."
            write("right", drifted)
            cli("harbor", "import", base, candidate, left, right,
                "--parent-sha256", parent, "--candidate-sha256", child, "--out", root / "drifted", code=1)
            failed = trial("oracle", 0)
            failed["exception_info"] = {"exception_type": "SetupFailed"}
            write("right", failed)
            cli("harbor", "import", base, candidate, left, right,
                "--parent-sha256", parent, "--candidate-sha256", child, "--out", root / "failed", code=1)

            partial = root / "partial"
            partial_report = cli("harbor", "import", base, candidate, left, right,
                                 "--parent-sha256", parent, "--candidate-sha256", child,
                                 "--retain-unscored", "--out", partial)
            scored, unavailable = partial_report["results"]
            self.assertEqual(scored["status"], "scored")
            self.assertIs(scored["passed"], False)
            self.assertEqual(unavailable["status"], "unscored")
            self.assertEqual(unavailable["reason"], "trial_incomplete_or_failed")
            self.assertIsNone(unavailable["passed"])
            self.assertIsNone(unavailable["rubric"])
            partial_sha = partial_report["sha256"]
            partial_draft = root / "partial-harbor.md"
            self.assertTrue(cli("harbor", "verify", partial, "--sha256", partial_sha,
                                "--draft", partial_draft)["verified"])
            self.assertIn("Scored outcomes were recomputed", partial_draft.read_text())
            for project in (sender, recipient):
                cli("project", project, "import", partial, "--sha256", partial_sha)
            partial_paper = root / "partial.md"
            cli("project", sender, "draft", partial_paper)
            self.assertIn('"status": "unscored"', partial_paper.read_text())
            self.assertTrue(cli("project", recipient, "verify", partial_paper)["verified"])
            changed = json.loads(partial.read_bytes())
            changed["results"][1]["passed"] = False
            changed_file = write("changed-partial", changed)
            cli("harbor", "verify", changed_file, "--sha256",
                hashlib.sha256(changed_file.read_bytes()).hexdigest(), code=1)

            for verifier, message in (
                (None, "has no verifier rewards"),
                ({"rewards": {}}, "missing required verifier rewards: reviewed"),
            ):
                with self.subTest(verifier=verifier):
                    unscorable = trial("oracle", 1)
                    unscorable["verifier_result"] = verifier
                    write("right", unscorable)
                    output = root / "unscorable"
                    rejected = cli("harbor", "import", base, candidate, left, right,
                                   "--parent-sha256", parent, "--candidate-sha256", child,
                                   "--out", output, code=1)
                    self.assertIn(message, rejected["error"])
                    self.assertFalse(output.exists())
                    retained = cli("harbor", "import", base, candidate, left, right,
                                   "--parent-sha256", parent, "--candidate-sha256", child,
                                   "--retain-unscored", "--out", output)
                    row = retained["results"][1]
                    self.assertEqual(row["reason"], "no_verifier_rewards" if verifier is None
                                     else "missing_required_rewards")
                    self.assertEqual(row["missing_rewards"], [] if verifier is None else ["reviewed"])
                    cli("harbor", "verify", output, "--sha256", retained["sha256"])
                    output.unlink()
