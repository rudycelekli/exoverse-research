import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class WorkflowCheckpointTest(unittest.TestCase):
    def test_restore_branch_and_reject_edited_prefix(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            spec = ROOT / "examples/review-workflow.json"

            def cli(*args, code=0):
                result = subprocess.run(
                    [sys.executable, str(ROOT / "plugins/exoverse/bin/exoverse-plugin"), "workflow", *map(str, args)],
                    cwd=work, capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                return json.loads(result.stdout)

            original = cli("run", spec, "--out", "workflow.json")
            checkpoint = cli("checkpoint", spec, "--policy", "review-first", "--steps", 1, "--out", "checkpoint.json")
            restore = cli("restore", "checkpoint.json", "--sha256", checkpoint["sha256"])
            self.assertEqual(restore["next_transition"], original["episodes"]["review-first"]["trace"][1])
            self.assertEqual(restore["model_calls"], 0)
            start = cli("checkpoint", spec, "--policy", "review-first", "--steps", 0, "--out", "start.json")
            branch = cli("restore", "start.json", "--sha256", start["sha256"], "--action", "override")
            self.assertEqual(branch["next_transition"]["next_state"], "bypassed")
            cli("restore", "start.json", "--sha256", start["sha256"], "--action", "missing", code=1)
            edited = json.loads((work / "checkpoint.json").read_bytes())
            edited["prefix"][0]["reward"] = 1
            raw = json.dumps(edited, sort_keys=True, separators=(",", ":")).encode()
            (work / "edited.json").write_bytes(raw)
            rejection = cli("restore", "edited.json", "--sha256", hashlib.sha256(raw).hexdigest(), code=1)
            self.assertEqual(rejection["error"], "Checkpoint prefix did not reproduce.")
