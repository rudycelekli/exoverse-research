import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


class JudgeCalibrationTests(unittest.TestCase):
    def test_offline_replay_and_tampering(self):
        cli = os.environ.get("EXOVERSE_TEST_CLI", str(
            Path(__file__).resolve().parents[1] / "plugins/exoverse/bin/exoverse-plugin"
        ))
        with tempfile.TemporaryDirectory() as directory:
            def run(*args, status=0):
                result = subprocess.run([cli, "judge", *args], cwd=directory, capture_output=True)
                self.assertEqual(result.returncode, status, result.stderr + result.stdout)
                return json.loads(result.stdout)

            def put(name, value):
                raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
                (Path(directory) / name).write_bytes(raw)
                return hashlib.sha256(raw).hexdigest()

            put("labels", {
                "a": {"criterion": "citation", "label": "fail"},
                "b": {"criterion": "citation", "label": "pass"},
                "c": {"criterion": "abstention", "label": "fail"},
                "d": {"criterion": "citation", "label": "pass"},
            })
            reference = run("lock-labels", "labels", "--out", "reference")["sha256"]
            observation = {"model": "example-judge", "prompt_sha256": "a" * 64,
                           "judgments": {"a": "pass", "b": "fail", "c": "abstain"}}
            put("observations", observation)
            reference_args = ("reference", "--reference-sha256", reference)
            run("calibrate", *reference_args, "observations", "--out", "receipt", status=1)
            observation["judgments"]["d"] = "pass"
            put("observations", observation)
            generated = run("calibrate", *reference_args, "observations", "--out", "receipt")
            receipt = json.loads((Path(directory) / "receipt").read_bytes())
            self.assertEqual(receipt["overall"], {
                "total": 4, "scored": 3, "agreements": 1, "true_pass": 1,
                "true_fail": 0, "false_pass": 1, "false_fail": 1,
                "abstained_expert_pass": 0, "abstained_expert_fail": 1,
            })
            self.assertEqual(receipt["criteria"]["abstention"]["scored"], 0)
            self.assertTrue(run("verify", *reference_args, "receipt",
                                "--receipt-sha256", generated["sha256"])["verified"])
            receipt["overall"]["agreements"] = 3
            forged = put("receipt", receipt)
            run("verify", *reference_args, "receipt", "--receipt-sha256", forged, status=1)
