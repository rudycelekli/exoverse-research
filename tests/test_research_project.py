import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ResearchProjectTest(unittest.TestCase):
    def test_draft_replays_and_rejects_changed_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder) / "project.sqlite"
            draft = Path(folder) / "paper.md"
            def command(*args):
                return subprocess.run(
                    [sys.executable, str(ROOT / "plugins/exoverse/bin/exoverse-plugin"),
                     "project", str(project), *args], capture_output=True, text=True, cwd=ROOT,
                )
            self.assertEqual(command("init", "--question", "Does review help?").returncode, 0)
            first = command("run", "examples/review-workflow.json")
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            self.assertEqual(command("run", "examples/review-workflow.json").returncode, 0)
            fingerprint = json.loads(first.stdout)["sha256"]
            self.assertEqual(json.loads(command("list").stdout)["studies"], [fingerprint])
            exported = command("draft", str(draft))
            self.assertEqual(exported.returncode, 0, exported.stdout + exported.stderr)
            self.assertIn(fingerprint, draft.read_text())
            bundle = Path(folder) / "workflow.json"
            self.assertEqual(command("export", fingerprint, str(bundle)).returncode, 0)
            self.assertEqual(command("export", fingerprint, str(bundle)).returncode, 1)
            recipient = Path(folder) / "recipient.sqlite"
            def recipient_command(*args):
                return subprocess.run(
                    [sys.executable, str(ROOT / "plugins/exoverse/bin/exoverse-plugin"),
                     "project", str(recipient), *args], capture_output=True, text=True, cwd=ROOT,
                )
            self.assertEqual(recipient_command("init", "--question", "Independent replay").returncode, 0)
            self.assertEqual(recipient_command("import", str(bundle), "--sha256", "0" * 64).returncode, 1)
            self.assertEqual(recipient_command("import", str(bundle), "--sha256", fingerprint).returncode, 0)
            self.assertEqual(json.loads(recipient_command("list").stdout)["studies"], [fingerprint])
            with sqlite3.connect(project) as db:
                db.execute("UPDATE studies SET evidence = ?", (b"{}",))
            changed = Path(folder) / "changed.md"
            self.assertEqual(command("draft", str(changed)).returncode, 1)
            self.assertFalse(changed.exists())
            self.assertEqual(command("import", str(bundle), "--sha256", fingerprint).returncode, 1)

    def test_large_workflow_evidence_round_trip(self):
        cli = ROOT / "plugins/exoverse/bin/exoverse-plugin"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            names = [f"s{i:02d}" + "x" * 61 for i in range(32)]
            actions = [f"a{i:02d}" + "x" * 61 for i in range(12)]
            states = {state: {action: names[i + 1] for action in actions}
                      for i, state in enumerate(names[:-1])}
            states[names[-1]] = {}
            policy = {state: actions[0] for state in names[:-1]}
            workflow = {"initial": names[0], "states": states,
                        "criteria": {"goal": names[-1], "within_steps": 30},
                        "policies": {"baseline": policy, "candidate": policy}, "max_steps": 30}
            spec = root / "spec.json"
            spec.write_text(json.dumps(workflow, separators=(",", ":")))
            self.assertLess(spec.stat().st_size, 65536)
            def run(*args):
                result = subprocess.run([sys.executable, str(cli), *map(str, args)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return json.loads(result.stdout)
            sender, recipient, evidence = root / "sender.sqlite", root / "recipient.sqlite", root / "evidence.json"
            run("project", sender, "init", "--question", "Long workflow")
            fingerprint = run("project", sender, "run", spec)["sha256"]
            run("project", sender, "export", fingerprint, evidence)
            self.assertGreater(evidence.stat().st_size, 65536)
            self.assertTrue(run("workflow", "verify", evidence, "--sha256", fingerprint)["verified"])
            run("project", recipient, "init", "--question", "Replay")
            self.assertEqual(run("project", recipient, "import", evidence, "--sha256", fingerprint)["sha256"], fingerprint)
