"""Verify imported Harbor trials against a frozen agent comparison."""

import argparse
import json
import math
import re
from pathlib import Path, PurePosixPath

from harbor_task import SCHEMA as TASK_MANIFEST_SCHEMA, verify_manifest
from research_spec import branch, decode, load, load_frozen
from workflow_study import EVIDENCE_LIMIT, canonical, digest, mapping, name, read

SCHEMA = "exoverse.harbor-study.v1"
TRIAL_BOOKKEEPING = {"job_id", "trial_name", "trials_dir"}


def _number(value):
    if type(value) not in (float, int) or (isinstance(value, float) and not math.isfinite(value)):
        raise ValueError("Harbor rewards and rubric thresholds must be finite numbers.")
    return value


def finished_without_error(trial):
    return bool(trial["finished_at"] and trial["exception_info"] is None
                and not any(step.get("exception_info") for step in trial.get("step_results") or []))


def comparable_config(trial, staged_path):
    shared_fields = TRIAL_BOOKKEEPING | {"agent"}
    settings = {key: value for key, value in trial["config"].items() if key not in shared_fields}
    if staged_path is not None:
        task = settings["task"]
        if task["path"] != staged_path:
            raise ValueError("Harbor trial task path differs from its staged input.")
        settings["task"] = {key: value for key, value in task.items() if key != "path"}
    return settings


def validate_comparison(baseline, candidate, parent_sha, task_manifest):
    expected = branch(baseline, parent_sha, "agent", candidate["protocol"]["variables"]["agent"])
    if canonical(expected) != canonical(candidate):
        raise ValueError("Expected a verified branch changing only the Harbor agent.")
    plan = baseline["protocol"]
    env = plan["environment"]
    fields = {"adapter", "task_name", "task_checksum"}
    if "input_manifest_sha256" in env:
        fields.add("input_manifest_sha256")
        fingerprint = env["input_manifest_sha256"]
        if not isinstance(fingerprint, str) or not re.fullmatch(r"[a-f0-9]{64}", fingerprint):
            raise ValueError("Expected a SHA-256 fingerprint for the Harbor input manifest.")
    if "input_manifest_schema" in env:
        fields.add("input_manifest_schema")
        if env["input_manifest_schema"] != TASK_MANIFEST_SCHEMA or task_manifest is None:
            raise ValueError("Provide the task manifest bound to the frozen Harbor protocol.")
        verify_manifest(canonical(task_manifest), env["input_manifest_sha256"])
    elif task_manifest is not None:
        raise ValueError("The frozen Harbor protocol does not bind a portable task manifest.")
    mapping(env, fields, "Harbor environment")
    if env["adapter"] != "harbor":
        raise ValueError("The frozen environment must use Harbor.")
    if plan["seeds"] != [0]:
        raise ValueError("This importer supports one trial per arm with seed placeholder 0.")
    rubric = plan["rubric"]
    fields = {"minimum_rewards"}
    if "structured_rubric_sha256" in rubric:
        fields.add("structured_rubric_sha256")
        pin = rubric["structured_rubric_sha256"]
        if not isinstance(pin, str) or not re.fullmatch(r"[0-9a-f]{64}", pin):
            raise ValueError("Expected a SHA-256 fingerprint for the structured rubric.")
    mapping(rubric, fields, "Harbor rubric")
    thresholds = rubric["minimum_rewards"]
    if not isinstance(thresholds, dict) or not thresholds:
        raise ValueError("Provide at least one named minimum reward.")
    for criterion, minimum in thresholds.items():
        if not isinstance(criterion, str) or not criterion.strip():
            raise ValueError("Provide nonempty names for all Harbor rewards.")
        _number(minimum)
    return env, thresholds


def compare(baseline, candidate, trials, parent_sha, task_manifest=None, staged_task_paths=None, *, retain_unscored=False):
    env, thresholds = validate_comparison(baseline, candidate, parent_sha, task_manifest)
    if not isinstance(trials, list) or len(trials) != 2:
        raise ValueError("Exactly two Harbor trial records are required.")
    if not env["task_checksum"] or trials[0]["id"] == trials[1]["id"]:
        raise ValueError("Pin the Harbor task checksum and provide two distinct trials.")
    if staged_task_paths is not None:
        mapping(staged_task_paths, {"baseline", "candidate"}, "Staged task paths")
        if task_manifest is None:
            raise ValueError("Staged task paths require a bound task manifest.")
        paths = [PurePosixPath(staged_task_paths[arm]) for arm in ("baseline", "candidate")]
        if (any(not path.is_absolute() or ".." in path.parts for path in paths)
                or paths[0] == paths[1] or paths[0].name != paths[1].name):
            raise ValueError("Expected distinct absolute staged paths with the same task directory name.")
    staged = staged_task_paths or {}
    baseline_config = comparable_config(trials[0], staged.get("baseline"))
    results = []
    for arm, spec, trial in zip(("baseline", "candidate"), (baseline, candidate), trials):
        selection = spec["protocol"]["variables"]["agent"]
        if isinstance(selection, dict):
            mapping(selection, {"name", "import_path"}, "Custom Harbor agent")
            agent = name(selection["name"])
            import_path = selection["import_path"]
            if not isinstance(import_path, str) or not import_path:
                raise ValueError("Pin the custom Harbor agent import path.")
            # Harbor 0.25 stores a CLI custom agent import path in the name field.
            configured = ({"name": import_path, "import_path": None}
                          if trials[0]["config"]["agent"]["name"] is not None
                          else {"name": None, "import_path": import_path})
        else:
            agent = name(selection)
            configured = {"name": agent}
        if (trial["task_name"] != env["task_name"] or trial["task_checksum"] != env["task_checksum"]
                or trial["agent_info"]["name"] != agent):
            raise ValueError(f"{arm} trial differs from its frozen task or agent.")
        if trial["config"]["agent"] != {**trials[0]["config"]["agent"], **configured}:
            raise ValueError("Harbor agent settings besides the name differ between arms.")
        if canonical(comparable_config(trial, staged.get(arm))) != canonical(baseline_config):
            raise ValueError("Harbor trial settings besides the agent differ between arms.")
        verifier = trial.get("verifier_result")
        rewards = verifier.get("rewards") if isinstance(verifier, dict) else None
        missing = sorted(thresholds.keys() - rewards.keys()) if isinstance(rewards, dict) else []
        reason = None
        if not finished_without_error(trial):
            reason = "trial_incomplete_or_failed"
            message = "did not finish successfully."
        elif not isinstance(rewards, dict):
            reason = "no_verifier_rewards"
            message = "has no verifier rewards and cannot be scored."
        elif missing:
            reason = "missing_required_rewards"
            message = f"is missing required verifier rewards: {', '.join(missing)}."
        if reason:
            if not retain_unscored:
                raise ValueError(f"{arm} trial {message}")
            results.append({"arm": arm, "agent": agent, "trial_id": trial["id"],
                            "status": "unscored", "reason": reason,
                            "missing_rewards": missing if reason == "missing_required_rewards" else [],
                            "rubric": None, "passed": None})
            continue
        scores = {key: {"reward": _number(rewards[key]), "minimum": _number(minimum),
                        "passed": rewards[key] >= minimum} for key, minimum in thresholds.items()}
        row = {"arm": arm, "agent": agent, "trial_id": trial["id"], "rubric": scores,
               "passed": all(score["passed"] for score in scores.values())}
        if retain_unscored:
            row["status"] = "scored"
        results.append(row)
    report = {"schema": SCHEMA, "baseline": baseline, "candidate": candidate, "trials": trials,
              "results": results, "judge_status": "pending" if baseline["protocol"]["judge"] is not None else "unconfigured"}
    if task_manifest is not None:
        report["task_manifest"] = task_manifest
    if staged_task_paths is not None:
        report["staged_task_paths"] = staged_task_paths
    if retain_unscored:
        report["retain_unscored"] = True
    return report


def verify_evidence(raw, fingerprint):
    if len(raw) > EVIDENCE_LIMIT:
        raise ValueError("Harbor study evidence exceeds 256 KiB.")
    if digest(raw) != fingerprint:
        raise ValueError("Evidence fingerprint differs.")
    supplied = decode(raw)
    baseline = supplied["baseline"]
    report = compare(baseline, supplied["candidate"], supplied["trials"], digest(canonical(baseline)),
                     supplied.get("task_manifest"), supplied.get("staged_task_paths"),
                     retain_unscored=supplied.get("retain_unscored") is True)
    if canonical(report) != raw:
        raise ValueError("Harbor results did not reproduce.")
    return report


def cli(argv):
    if argv[:1] == ["run-local"]:
        from harbor_runner import cli as runner_cli

        return runner_cli(argv[1:])
    if argv[:1] in (["task-freeze"], ["task-verify"], ["task-bind"], ["task-stage"]):
        from harbor_task import cli as task_cli

        return task_cli(argv)
    parser = argparse.ArgumentParser(prog="exoverse-plugin harbor")
    commands = parser.add_subparsers(dest="mode", required=True)
    ingest = commands.add_parser("import")
    for field in ("baseline", "candidate", "baseline_trial", "candidate_trial"):
        ingest.add_argument(field, type=Path)
    ingest.add_argument("--parent-sha256", required=True)
    ingest.add_argument("--candidate-sha256", required=True)
    ingest.add_argument("--out", type=Path, required=True)
    ingest.add_argument("--retain-unscored", action="store_true")
    ingest.add_argument("--task-dir", type=Path)
    ingest.add_argument("--task-manifest", type=Path)
    verify = commands.add_parser("verify")
    verify.add_argument("evidence", type=Path)
    verify.add_argument("--sha256", required=True)
    verify.add_argument("--draft", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.mode == "import":
            candidate = read(args.candidate)
            if digest(candidate) != args.candidate_sha256:
                raise ValueError("Candidate fingerprint differs.")
            child = decode(candidate)
            if canonical(child) != candidate:
                raise ValueError("Candidate protocol bytes are not canonical.")
            baseline = load_frozen(args.baseline)
            if (args.task_dir is None) != (args.task_manifest is None):
                raise ValueError("Supply both --task-dir and --task-manifest.")
            task_manifest = None
            if args.task_manifest is not None:
                fingerprint = baseline["protocol"]["environment"].get("input_manifest_sha256")
                task_manifest = verify_manifest(read(args.task_manifest, EVIDENCE_LIMIT), fingerprint, args.task_dir)
            report = compare(baseline, child, [load(args.baseline_trial), load(args.candidate_trial)],
                             args.parent_sha256, task_manifest, retain_unscored=args.retain_unscored)
            raw = canonical(report)
            if len(raw) > EVIDENCE_LIMIT:
                raise ValueError("Harbor study evidence exceeds 256 KiB.")
            with args.out.open("xb") as output:
                output.write(raw)
        else:
            raw = read(args.evidence, EVIDENCE_LIMIT)
            report = verify_evidence(raw, args.sha256)
            if args.draft:
                question = report["baseline"]["protocol"]["question"]
                summary = ("Scored outcomes were recomputed from the imported Harbor trial records. "
                           if report.get("retain_unscored") else
                           "Scores were recomputed from two imported Harbor trial records. ")
                with args.draft.open("x", encoding="utf-8") as draft:
                    draft.write(f"# Harbor study draft\n\n{question}\n\n"
                                f"Evidence SHA-256: `{digest(raw)}`\n\n## Results\n\n"
                                f"```json\n{json.dumps(report['results'], indent=2)}\n```\n\n"
                                f"## Limitations\n\n{summary}"
                                "This verifies the exported records and rubric arithmetic. "
                                f"AI judge status: {report['judge_status']}.\n")
        print(json.dumps({"sha256": digest(raw), "verified": args.mode == "verify",
                          "judge_status": report["judge_status"], "results": report["results"]}))
        return 0
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError) as error:
        print(json.dumps({"error": str(error)}))
        return 1
