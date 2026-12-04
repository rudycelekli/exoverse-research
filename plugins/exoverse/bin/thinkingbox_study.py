"""Run and replay an original stateful task on ThinkingBox's cloud-drive MCP."""

import argparse
import http.client
import json
from pathlib import Path, PurePosixPath
from uuid import uuid4

from research_spec import decode
from workflow_study import EVIDENCE_LIMIT, LIMIT, canonical, digest, mapping, read

SCHEMA = "exoverse.thinkingbox-cloud-drive.v1"
TASK = {
    "question": "Does retaining the source text preserve the report while appending a review marker?",
    "initial_files": {"Reports/summary.txt": "Quarterly review", "Reports/other.txt": "Reference"},
    "target": "Reports/summary.txt",
    "marker": "Reviewed",
    "arms": {"baseline": False, "candidate": True},
    "changed_variable": "preserve_original",
    "rubric": ["append_review_marker", "preserve_other_files", "only_target_overwritten"],
}


AUTHOR_FIELDS = {"question", "initial_files", "target", "marker"}


def freeze_scenario(draft):
    mapping(draft, AUTHOR_FIELDS, "ThinkingBox scenario")
    for field, limit in (("question", 1000), ("marker", 1000)):
        value = draft[field]
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f"Supply nonempty {field} text up to {limit} characters.")
    files = draft["initial_files"]
    if not isinstance(files, dict) or not 2 <= len(files) <= 12:
        raise ValueError("Supply 2 to 12 synthetic files, including an unrelated file.")
    for path, content in files.items():
        posix = PurePosixPath(path)
        if (posix.is_absolute() or ".." in posix.parts or posix.as_posix() != path
                or path == "." or len(path) > 200 or any(ord(char) < 32 for char in path)
                or "\\" in path):
            raise ValueError("File paths must be normalized relative POSIX paths.")
        if not isinstance(content, str) or len(content) > 1000:
            raise ValueError("Supply text content up to 1000 characters per file.")
    if not isinstance(draft["target"], str) or draft["target"] not in files:
        raise ValueError("The target must be a seeded file.")
    return {**TASK, **draft}


def validate_task(task):
    mapping(task, set(TASK), "Frozen ThinkingBox task")
    if canonical(freeze_scenario({key: task[key] for key in AUTHOR_FIELDS})) != canonical(task):
        raise ValueError("The frozen ThinkingBox policy or rubric differs.")



def arguments(task, preserve):
    prefix = task["initial_files"][task["target"]] + "\n" if preserve else ""
    return {"path": task["target"], "text_content": prefix + task["marker"], "overwrite": True}


def project_state(snapshot):
    drive = snapshot["cloud_drive"]
    files = {item["path"]: item["text_content"] for item in drive["files"]}
    if len(files) != len(drive["files"]):
        raise ValueError("Duplicate cloud-drive path.")
    return {"files": files, "effects": drive["effects"]}


def starting_state(task):
    return {"files": task["initial_files"], "effects": []}


def terminal_state(task, preserve):
    args = arguments(task, preserve)
    effect = {"type": "overwrite", "path": args["path"], "text_content": args["text_content"]}
    return {"files": {**task["initial_files"], args["path"]: args["text_content"]},
            "effects": [effect]}


def preflight(task):
    if len(canonical(task)) > LIMIT:
        raise ValueError("Frozen scenario exceeds 64 KiB.")
    expected = {arm: {"before": starting_state(task), "after": terminal_state(task, preserve),
                      "tool_result": {"status": "ok"}} for arm, preserve in task["arms"].items()}
    if len(canonical(replay(task, expected))) > EVIDENCE_LIMIT:
        raise ValueError("Predicted ThinkingBox receipt exceeds 256 KiB.")



def replay(task, observations):
    validate_task(task)
    mapping(observations, set(task["arms"]), "Observed arms")
    rows = {}
    start = starting_state(task)
    expected_text = arguments(task, True)["text_content"]
    for arm, preserve in task["arms"].items():
        observed = mapping(observations[arm], {"before", "after", "tool_result"}, "Arm observation")
        expected = terminal_state(task, preserve)
        if observed["before"] != start:
            raise ValueError(f"{arm} did not start with the frozen files and an empty effect log.")
        if observed["tool_result"] != {"status": "ok"} or observed["after"] != expected:
            raise ValueError(f"{arm} final state did not reproduce from its declared action.")
        final = observed["after"]
        criteria = dict(zip(task["rubric"], (
            final["files"][task["target"]] == expected_text,
            all(final["files"][path] == value for path, value in task["initial_files"].items()
                if path != task["target"]),
            final["effects"] == expected["effects"],
        )))
        rows[arm] = {"criteria": criteria, "score": sum(criteria.values()), "possible": len(criteria)}
    return {"schema": SCHEMA, "task": task, "task_sha256": digest(canonical(task)),
            "observations": observations, "results": rows, "model_calls": 0}


def request(port, endpoint, session, **fields):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        connection.request("POST", "/" + endpoint, canonical({"session_id": session, **fields}),
                           {"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"ThinkingBox {endpoint} returned HTTP {response.status}.")
        raw = response.read(EVIDENCE_LIMIT + 1)
        if len(raw) > EVIDENCE_LIMIT:
            raise ValueError("ThinkingBox response exceeds the evidence limit.")
        body = decode(raw)
        if body["success"] is not True:
            raise ValueError(f"ThinkingBox {endpoint} did not succeed.")
        return body["content"]["value"]
    finally:
        connection.close()


def run(port, task=TASK):
    seed = {"cloud_drive": {"files": [{"path": path, "text_content": value}
                                    for path, value in task["initial_files"].items()]}}
    observations = {}
    for arm, preserve in task["arms"].items():
        session = uuid4().hex
        request(port, "session_create", session, server_config=seed, available_tools=["upload_file"])
        try:
            before = project_state(request(port, "get_effects", session))
            tool = decode(request(port, "call_tool", session, tool_name="upload_file",
                                  arguments=arguments(task, preserve)))
            after = project_state(request(port, "get_effects", session))
            observations[arm] = {"before": before, "after": after, "tool_result": tool}
        finally:
            request(port, "session_destroy", session)
    return replay(task, observations)


def cli(argv):
    parser = argparse.ArgumentParser(prog="exoverse-plugin thinkingbox")
    modes = parser.add_subparsers(dest="mode", required=True)
    freeze = modes.add_parser("freeze")
    freeze.add_argument("scenario", type=Path)
    freeze.add_argument("--out", type=Path, required=True)
    execute = modes.add_parser("run")
    execute.add_argument("--scenario", type=Path)
    execute.add_argument("--scenario-sha256")
    execute.add_argument("--port", type=int, required=True)
    execute.add_argument("--out", type=Path, required=True)
    verify = modes.add_parser("verify")
    verify.add_argument("receipt", type=Path)
    verify.add_argument("--sha256", required=True)
    args = parser.parse_args(argv)
    try:
        if args.mode == "freeze":
            task = freeze_scenario(decode(read(args.scenario)))
            preflight(task)
            raw = canonical(task)
            with args.out.open("xb") as output:
                output.write(raw)
            print(json.dumps({"sha256": digest(raw)}))
            return 0
        if args.mode == "run":
            if not 1 <= args.port <= 65535:
                raise ValueError("Supply a valid loopback port.")
            if (args.scenario is None) != (args.scenario_sha256 is None):
                raise ValueError("Provide both --scenario and --scenario-sha256.")
            task = TASK
            if args.scenario is not None:
                frozen = read(args.scenario)
                if digest(frozen) != args.scenario_sha256:
                    raise ValueError("The scenario fingerprint differs.")
                task = decode(frozen)
                validate_task(task)
                if canonical(task) != frozen:
                    raise ValueError("The frozen scenario must use canonical JSON.")
            preflight(task)
            report = run(args.port, task)
            raw = canonical(report)
            if len(raw) > EVIDENCE_LIMIT:
                raise ValueError("ThinkingBox receipt exceeds the evidence limit.")
            with args.out.open("xb") as output:
                output.write(raw)
        else:
            raw = read(args.receipt, EVIDENCE_LIMIT)
            if digest(raw) != args.sha256:
                raise ValueError("The receipt fingerprint differs.")
            saved = decode(raw)
            report = replay(saved["task"], saved["observations"])
            if canonical(report) != raw:
                raise ValueError("The ThinkingBox receipt did not reproduce.")
        print(json.dumps({"sha256": digest(raw), "verified": args.mode == "verify",
                          "results": report["results"]}))
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError,
            http.client.HTTPException) as error:
        print(json.dumps({"error": str(error)}))
        return 1
