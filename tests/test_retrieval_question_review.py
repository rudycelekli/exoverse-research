import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "examples/harbor/run_retrieval_study.py"
spec = importlib.util.spec_from_file_location("retrieval_study", SCRIPT)
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


class QuestionReviewTest(unittest.TestCase):
    def test_checks_bytes_used_for_question_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            trial = root / "Direct/trial/result.json"
            labels = root / "tests/labels.json"
            labels.parent.mkdir()
            labels.write_text(json.dumps({"q": None}))
            answers = trial.parent / "verifier/answers.json"
            answers.parent.mkdir(parents=True)
            answers.write_text(json.dumps({"q": None}))
            receipt = {
                "input_sha256": {"tests/labels.json": hashlib.sha256(labels.read_bytes()).hexdigest()},
                "answer_checks": {"Direct": {"answers_sha256": hashlib.sha256(answers.read_bytes()).hexdigest()}},
            }

            rows = study.question_results([trial], root, receipt)
            self.assertTrue(rows[0]["arms"]["Direct"]["passed"])

            original = answers.read_bytes()
            answers.write_bytes(original + b" ")
            with self.assertRaisesRegex(ValueError, "answers changed"):
                study.question_results([trial], root, receipt)

            answers.write_bytes(original)
            labels.write_bytes(labels.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "labels changed"):
                study.question_results([trial], root, receipt)

    def test_reissued_receipt_cannot_change_frozen_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            task = study.retain_task(root)
            frozen_inputs = study.input_hashes(task)
            trials = [{"agent": "Direct"}, {"agent": "Grounded"}]
            for trial in trials:
                result = root / "jobs" / trial["agent"] / "trial" / "result.json"
                result.parent.mkdir(parents=True)
                result.write_text(json.dumps(trial))
            bundle = {
                "baseline": {"protocol": {"environment": {
                    "input_manifest_sha256": study.manifest_digest(frozen_inputs),
                }}},
                "trials": trials,
            }
            evidence = json.dumps(bundle).encode()
            (root / "evidence.json").write_bytes(evidence)
            evidence_sha = hashlib.sha256(evidence).hexdigest()
            corpus = task / "environment/corpus.json"
            corpus.write_bytes(corpus.read_bytes() + b"\n")
            receipt = json.dumps({
                "evidence_sha256": evidence_sha,
                "input_sha256": study.input_hashes(task),
                "answer_checks": {},
            }).encode()
            (root / "verification.json").write_bytes(receipt)
            (root / "paper.md").write_text("Original paper")

            def replay_harbor(*args):
                # This test isolates the subsequent frozen-input comparison.
                args[-1].write_text("Original paper")

            with patch.object(study, "cli", side_effect=replay_harbor), \
                    patch.object(study, "score_trials", return_value={}), \
                    patch.object(study, "question_results", return_value=[]):
                with self.assertRaisesRegex(ValueError, "Receipt inputs do not match the frozen protocol"):
                    study.verify(root, evidence_sha, hashlib.sha256(receipt).hexdigest())
