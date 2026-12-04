from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/exoverse/bin"))

from thinkingbox_study import TASK, arguments, replay


class ThinkingBoxReplayTest(unittest.TestCase):
    def test_requires_clean_state_and_reconstructs_both_scores(self):
        observations = {}
        for arm, preserve in TASK["arms"].items():
            call = arguments(TASK, preserve)
            observations[arm] = {
                "before": {"files": deepcopy(TASK["initial_files"]), "effects": []},
                "after": {
                    "files": {**TASK["initial_files"], call["path"]: call["text_content"]},
                    "effects": [{"type": "overwrite", "path": call["path"],
                                 "text_content": call["text_content"]}],
                },
                "tool_result": {"status": "ok"},
            }
        rows = replay(TASK, observations)["results"]
        self.assertEqual([rows[arm]["score"] for arm in ("baseline", "candidate")], [2, 3])
        changed = deepcopy(observations)
        changed["candidate"]["before"] = observations["baseline"]["after"]
        with self.assertRaisesRegex(ValueError, "did not start"):
            replay(TASK, changed)
        changed = deepcopy(observations)
        changed["candidate"]["after"]["effects"] = []
        with self.assertRaisesRegex(ValueError, "final state did not reproduce"):
            replay(TASK, changed)

    def test_freezes_custom_inputs_and_rejects_paths_and_policy_drift(self):
        from thinkingbox_study import freeze_scenario, validate_task

        draft = {"question": "Keep the original?", "target": "Reviews/approval.txt",
                 "initial_files": {"Reviews/approval.txt": "Approved", "Other.txt": "Keep"},
                 "marker": "Archived"}
        frozen = freeze_scenario(draft)
        validate_task(frozen)
        self.assertEqual(arguments(frozen, True)["text_content"], "Approved\nArchived")
        with self.assertRaisesRegex(ValueError, "policy or rubric"):
            validate_task({**frozen, "arms": {"baseline": True, "candidate": True}})
        with self.assertRaisesRegex(ValueError, "relative POSIX"):
            freeze_scenario({**draft, "initial_files": {"../approval.txt": "Bad", "Other.txt": "Keep"}})

    def test_preflights_unicode_expansion_and_receipt_size(self):
        from thinkingbox_study import freeze_scenario, preflight

        draft = {"question": "Keep the original?", "target": "file-0.txt",
                 "initial_files": {f"file-{index}.txt": "😀" * 1000 for index in range(12)},
                 "marker": "Archived"}
        with self.assertRaisesRegex(ValueError, "Frozen scenario exceeds"):
            preflight(freeze_scenario(draft))
        draft["initial_files"] = {f"file-{index}.txt": "😀" * 1000 for index in range(5)}
        with self.assertRaisesRegex(ValueError, "Predicted ThinkingBox receipt exceeds"):
            preflight(freeze_scenario(draft))
