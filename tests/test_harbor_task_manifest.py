import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/exoverse/bin/exoverse-plugin"


class HarborTaskManifestTest(unittest.TestCase):
    def test_bind_copied_task_and_detect_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original, copied = root / "original", root / "copied"
            shutil.copytree(ROOT / "examples/harbor/retrieval", original)
            (original / "tests/test.sh").chmod(0o700)
            shutil.copytree(original, copied)
            manifest = root / "manifest.json"

            def cli(*args, status=0):
                result = subprocess.run(
                    [sys.executable, str(PLUGIN), "harbor", *map(str, args)],
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, status, result.stdout + result.stderr)
                return json.loads(result.stdout)

            frozen = cli("task-freeze", original, "--out", manifest)
            verify = ("task-verify", copied, manifest, "--sha256", frozen["sha256"])
            self.assertTrue(cli(*verify)["verified"])
            protocol = root / "study.json"
            protocol.write_text(json.dumps({
                "question": "Does fallback improve evidence handling?",
                "hypothesis": "The fallback handles missing evidence.",
                "environment": {"adapter": "harbor", "task_name": "review", "task_checksum": "fixture"},
                "rubric": {"minimum_rewards": {"reviewed": 1}},
                "judge": None, "seeds": [0], "budget_microusd": 0,
                "stopping_rule": "One trial per arm.", "variables": {"agent": "nop"},
            }))
            baseline = root / "baseline.json"
            bound = cli("task-bind", copied, manifest, protocol, "--sha256", frozen["sha256"],
                        "--out", baseline)
            plan = json.loads(baseline.read_bytes())["protocol"]
            self.assertEqual(plan["environment"]["input_manifest_sha256"], frozen["sha256"])
            self.assertEqual(plan["rubric"], {"minimum_rewards": {"reviewed": 1}})
            replacement = root / "agent.json"
            replacement.write_text('"oracle"')
            candidate = root / "candidate.json"
            subprocess.run([sys.executable, str(PLUGIN), "spec", "branch", str(baseline), "agent",
                            str(replacement), "--parent-sha256", bound["sha256"], "--out", str(candidate)],
                           check=True, capture_output=True)
            child = json.loads(candidate.read_bytes())["protocol"]
            self.assertEqual(child, {**plan, "variables": {"agent": "oracle"}})
            trial_paths = []
            for agent in ("nop", "oracle"):
                trial = root / f"{agent}.json"
                trial.write_text(json.dumps({
                    "id": agent, "task_name": "review", "task_checksum": "fixture",
                    "agent_info": {"name": agent}, "finished_at": "fixture", "exception_info": None,
                    "config": {"agent": {"name": agent}},
                    "verifier_result": {"rewards": {"reviewed": int(agent == "oracle")}},
                }))
                trial_paths.append(trial)
            bundle = root / "evidence.json"
            ingest = ("import", baseline, candidate, *trial_paths, "--parent-sha256", bound["sha256"],
                      "--candidate-sha256", hashlib.sha256(candidate.read_bytes()).hexdigest(),
                      "--out", bundle)
            self.assertIn("Provide the task manifest", cli(*ingest, status=1)["error"])
            record = cli(*ingest, "--task-dir", copied, "--task-manifest", manifest)
            self.assertEqual(json.loads(bundle.read_bytes())["task_manifest"], json.loads(manifest.read_bytes()))
            self.assertTrue(cli("verify", bundle, "--sha256", record["sha256"])["verified"])
            malformed = {"schema": "exoverse.harbor-task-manifest.v1"}
            def encode(value):
                return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()

            forged = json.loads(bundle.read_bytes())
            malformed_sha = hashlib.sha256(encode(malformed)).hexdigest()
            for arm in ("baseline", "candidate"):
                forged[arm]["protocol"]["environment"]["input_manifest_sha256"] = malformed_sha
            forged["candidate"]["parent"] = hashlib.sha256(encode(forged["baseline"])).hexdigest()
            forged["task_manifest"] = malformed
            forged_path = root / "forged.json"
            forged_path.write_bytes(encode(forged))
            rejected = cli("verify", forged_path, "--sha256",
                           hashlib.sha256(forged_path.read_bytes()).hexdigest(), status=1)
            self.assertIn("Task manifest needs exactly", rejected["error"])

            staged = root / "staged"
            prepared = cli("task-stage", copied, manifest, "--sha256", frozen["sha256"], "--out", staged)
            self.assertTrue(prepared["verified"])
            baseline_task = Path(prepared["task_dirs"]["baseline"])
            candidate_task = Path(prepared["task_dirs"]["candidate"])
            self.assertEqual(baseline_task.name, candidate_task.name)
            self.assertEqual(baseline_task.name, copied.name)
            (baseline_task / "task.toml").write_text("changed after staging")
            self.assertIn("differ from the frozen manifest",
                          cli("task-verify", baseline_task, manifest, "--sha256", frozen["sha256"],
                              status=1)["error"])
            self.assertTrue(cli("task-verify", candidate_task, manifest, "--sha256", frozen["sha256"])["verified"])
            task = copied / "task.toml"
            raw = task.read_bytes()
            task.write_bytes(raw + b"\n")
            self.assertIn("differ from the frozen manifest", cli(*verify, status=1)["error"])
            self.assertIn("differ from the frozen manifest",
                          cli("task-bind", copied, manifest, protocol, "--sha256", frozen["sha256"],
                              "--out", root / "rejected.json", status=1)["error"])
            self.assertFalse((root / "rejected.json").exists())
            task.write_bytes(raw)
            task.chmod(task.stat().st_mode ^ 0o100)
            self.assertIn("executable permissions", cli(*verify, status=1)["error"])
            task.chmod(task.stat().st_mode ^ 0o100)
            runner = copied / "tests/test.sh"
            runner.chmod(0o610)
            self.assertIn("executable permissions", cli(*verify, status=1)["error"])
            runner.chmod(0o700)
            added = copied / "new.txt"
            added.write_text("new")
            self.assertIn("differ from the frozen manifest", cli(*verify, status=1)["error"])
            added.unlink()
            (copied / "link").symlink_to(task)
            self.assertIn("Only regular files", cli(*verify, status=1)["error"])
            self.assertIn("outside the task directory",
                          cli("task-freeze", original, "--out", original / "output.json", status=1)["error"])
