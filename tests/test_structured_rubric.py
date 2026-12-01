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

            def cli(*args, status=0):
                run = subprocess.run([sys.executable, str(PLUGIN), "rubric", *map(str, args)],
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
