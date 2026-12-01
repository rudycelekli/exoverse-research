import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/exoverse/bin"))

import harbor_runner
from harbor_study import verify_evidence
from harbor_task import bind_protocol, inventory, verify_manifest
from research_spec import branch
from workflow_study import canonical, digest


class LocalHarborRunnerTest(unittest.TestCase):
    def test_staged_runs_preserve_scores_and_do_not_grade_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            task = root / "document-review"
            task.mkdir()
            (task / "task.toml").write_text('version = "1.0"')
            (task / "instruction.md").write_text("Review the synthetic record.")
            manifest = root / "manifest.json"
            raw = canonical(inventory(task))
            manifest.write_bytes(raw)
            manifest_sha = digest(raw)
            baseline = bind_protocol({
                "question": "Can the control recover the reference?",
                "hypothesis": "Oracle passes.",
                "environment": {"adapter": "harbor", "task_name": task.name, "task_checksum": "fixture"},
                "rubric": {"minimum_rewards": {"reviewed": 1}},
                "judge": None, "seeds": [0], "budget_microusd": 0,
                "stopping_rule": "One attempt per arm.", "variables": {"agent": "nop"},
            }, manifest_sha)
            baseline_sha = digest(canonical(baseline))
            candidate = branch(baseline, baseline_sha, "agent", "oracle")
            baseline_path, candidate_path = root / "base.json", root / "child.json"
            baseline_path.write_bytes(canonical(baseline))
            candidate_path.write_bytes(canonical(candidate))
            args = SimpleNamespace(task=task, manifest=manifest, baseline=baseline_path, candidate=candidate_path,
                                   parent_sha256=baseline_sha, candidate_sha256=digest(canonical(candidate)),
                                   prepare_only=False, out=root / "complete")

            def verified_files(path, _baseline, original):
                return verify_manifest(original, manifest_sha, path)

            launches = []

            def fake_harbor(command, *, cwd, env, **_kwargs):
                arm = command[command.index("--job-name") + 1]
                agent = command[command.index("-a") + 1]
                staged = Path(command[command.index("-p") + 1])
                self.assertEqual(staged, cwd / arm / task.name)
                self.assertEqual(env["HOME"], str(cwd / "home"))
                self.assertNotIn("TEST_PROVIDER_CREDENTIAL", env)
                verified_files(staged, baseline, raw)
                launches.append(arm)
                trial = cwd / "jobs" / arm / "fixture" / "result.json"
                trial.parent.mkdir(parents=True)
                trial.write_bytes(canonical({
                    "id": arm, "task_name": task.name, "task_checksum": "fixture",
                    "agent_info": {"name": agent}, "finished_at": "fixture",
                    "config": {"agent": {"name": agent}, "task": {"path": str(staged), "source": "fixture"}},
                    "exception_info": {"exception_type": "SetupError"} if cwd.name == "failed" else None,
                    "verifier_result": {"rewards": {"reviewed": int(agent == "oracle")}},
                }))

            with patch.object(harbor_runner, "binding", side_effect=verified_files), \
                    patch.object(harbor_runner, "version", return_value="0.25.0"), \
                    patch.object(harbor_runner.subprocess, "run", side_effect=fake_harbor), \
                    patch.dict(harbor_runner.os.environ, {"TEST_PROVIDER_CREDENTIAL": "fixture"}):
                receipt = harbor_runner.execute(args)
                self.assertEqual(launches, ["baseline", "candidate"])
                result = verify_evidence((args.out / "evidence.json").read_bytes(), receipt["evidence_sha256"])
                self.assertEqual([arm["rubric"]["reviewed"]["reward"] for arm in result["results"]], [0, 1])
                self.assertEqual(result["task_manifest"], json.loads(raw))
                forged = json.loads((args.out / "evidence.json").read_bytes())
                forged["trials"][1]["config"]["task"]["path"] = forged["staged_task_paths"]["baseline"]
                changed = canonical(forged)
                with self.assertRaisesRegex(ValueError, "task path differs"):
                    verify_evidence(changed, digest(changed))
                forged["trials"][1]["config"]["task"]["path"] = forged["staged_task_paths"]["candidate"]
                forged["trials"][1]["config"]["task"]["source"] = "other"
                changed = canonical(forged)
                with self.assertRaisesRegex(ValueError, "settings besides the agent differ"):
                    verify_evidence(changed, digest(changed))

                args.out = root / "failed"
                launches.clear()
                with self.assertRaisesRegex(ValueError, "baseline Harbor trial did not finish"):
                    harbor_runner.execute(args)
                self.assertEqual(launches, ["baseline"])
                self.assertFalse((args.out / "evidence.json").exists())
                failed = json.loads((args.out / "run.json").read_bytes())
                self.assertEqual(failed["status"], {"baseline": "unscored", "candidate": "not_run"})

                for changes, message in (
                    ({"seeds": [1]}, "seed placeholder"),
                    ({"rubric": {"minimum_rewards": {"reviewed": "invalid"}}}, "finite numbers"),
                ):
                    with self.subTest(changes=changes):
                        invalid = {**baseline, "protocol": {**baseline["protocol"], **changes}}
                        args.parent_sha256 = digest(canonical(invalid))
                        child = branch(invalid, args.parent_sha256, "agent", "oracle")
                        args.candidate_sha256 = digest(canonical(child))
                        baseline_path.write_bytes(canonical(invalid))
                        candidate_path.write_bytes(canonical(child))
                        args.out = root / "rejected"
                        launches.clear()
                        with self.assertRaisesRegex(ValueError, message):
                            harbor_runner.execute(args)
                        self.assertEqual(launches, [])
                        self.assertFalse(args.out.exists())
