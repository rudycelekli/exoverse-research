"""Run a frozen Harbor comparison with local, model-free control agents."""

import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path
import subprocess
import sys

from harbor_study import compare, finished_without_error
from harbor_task import SCHEMA, stage_task, verify_manifest
from research_spec import branch, load, load_frozen
from workflow_study import EVIDENCE_LIMIT, canonical, digest, read

ARMS = ("baseline", "candidate")
CONTROLS = {"nop", "oracle"}


def load_plan(args):
    baseline = load_frozen(args.baseline)
    candidate = load_frozen(args.candidate)
    if digest(canonical(candidate)) != args.candidate_sha256:
        raise ValueError("Candidate fingerprint differs.")
    before, after = baseline["protocol"], candidate["protocol"]
    first, second = (plan["variables"]["agent"] for plan in (before, after))
    if any(not isinstance(agent, str) or agent not in CONTROLS for agent in (first, second)):
        raise ValueError("This local runner accepts Harbor's nop and oracle controls.")
    expected = branch(baseline, args.parent_sha256, "agent", second)
    if canonical(expected) != canonical(candidate):
        raise ValueError("Expected a verified branch changing only the Harbor agent.")
    env = before["environment"]
    if env.get("adapter") != "harbor" or env.get("input_manifest_schema") != SCHEMA:
        raise ValueError("Use harbor task-bind to freeze the protocol and task manifest.")
    if before["budget_microusd"] != 0 or before["judge"] is not None:
        raise ValueError("Local control runs require zero model budget and no judge.")
    return baseline, candidate, (first, second)


def binding(task, baseline, raw):
    from harbor.models.task.task import Task

    env = baseline["protocol"]["environment"]
    manifest = verify_manifest(raw, env["input_manifest_sha256"], task)
    actual = Task(task)
    if actual.name != env["task_name"] or actual.checksum != env["task_checksum"]:
        raise ValueError("Harbor task identity differs from the frozen protocol.")
    config = actual.config
    if config.environment.network_mode != "no-network":
        raise ValueError("The Harbor task environment must resolve to no-network.")
    for verifier in (config.verifier, *(step.verifier for step in config.steps or [])):
        if verifier is None:
            continue
        modes = (verifier.network_mode, getattr(verifier.environment, "network_mode", None))
        if any(mode not in (None, "no-network") for mode in modes):
            raise ValueError("Harbor verifier environments must inherit or use no-network.")
    return manifest


def execute(args):
    baseline, candidate, agents = load_plan(args)
    raw = read(args.manifest, EVIDENCE_LIMIT)
    binding(args.task, baseline, raw)
    output = args.out.resolve()
    if output.is_relative_to(args.task.resolve()):
        raise ValueError("Keep run output outside the task directory.")
    paths = stage_task(args.task, raw, baseline["protocol"]["environment"]["input_manifest_sha256"], output)
    for task in paths.values():
        manifest = binding(Path(task), baseline, raw)
    results = {"harbor_version": version("harbor"), "agents": dict(zip(ARMS, agents)),
               "status": {arm: "not_run" for arm in ARMS}, "provider_model_calls": 0}
    if args.prepare_only:
        return {**results, "prepared": True}
    trials = []
    env = {key: os.environ[key] for key in ("PATH", "DOCKER_HOST", "TMPDIR") if key in os.environ}
    private_home = output / "home"
    private_home.mkdir(mode=0o700)
    env.update(HOME=str(private_home), PYTHONDONTWRITEBYTECODE="1")
    try:
        for arm, agent in zip(ARMS, agents):
            task = Path(paths[arm])
            results["status"][arm] = "unscored"
            binding(task, baseline, raw)
            with (output / f"{arm}.log").open("xb") as log:
                subprocess.run(
                    [sys.executable, "-c", "from harbor.cli.main import app; app()",
                     "run", "-e", "docker", "-p", str(task), "-a", agent,
                     "--jobs-dir", str(output / "jobs"), "--job-name", arm],
                    cwd=output, env=env, stdout=log, stderr=subprocess.STDOUT, check=True,
                )
            binding(task, baseline, raw)
            trial, = (output / "jobs" / arm).glob("*/result.json")
            receipt = load(trial)
            if not finished_without_error(receipt):
                raise ValueError(f"{arm} Harbor trial did not finish successfully.")
            trials.append(receipt)
            results["status"][arm] = "recorded"
        report = compare(baseline, candidate, trials, args.parent_sha256, manifest, paths)
        evidence = canonical(report)
        if len(evidence) > EVIDENCE_LIMIT:
            raise ValueError("Comparison evidence exceeds the evidence limit.")
        (output / "evidence.json").write_bytes(evidence)
        results["evidence_sha256"] = digest(evidence)
        return results
    finally:
        (output / "run.json").write_bytes(canonical(results))


def cli(argv):
    parser = argparse.ArgumentParser(prog="exoverse-plugin harbor run-local")
    for field in ("task", "manifest", "baseline", "candidate"):
        parser.add_argument(field, type=Path)
    parser.add_argument("--parent-sha256", required=True)
    parser.add_argument("--candidate-sha256", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(execute(args)))
        return 0
    except ImportError:
        print(json.dumps({"error": "Run with the Python environment containing Harbor."}))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.CalledProcessError) as error:
        print(json.dumps({"error": str(error)}))
    return 1
