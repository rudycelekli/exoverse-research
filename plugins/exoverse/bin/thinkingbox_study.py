"""Run and replay an original stateful task on ThinkingBox's cloud-drive MCP."""

import argparse
import http.client
import json
from pathlib import Path
from uuid import uuid4

from research_spec import decode
from workflow_study import EVIDENCE_LIMIT, canonical, digest, mapping, read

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


def arguments(task, preserve):
    prefix = task["initial_files"][task["target"]] + "\n" if preserve else ""
    return {"path": task["target"], "text_content": prefix + task["marker"], "overwrite": True}


def project_state(snapshot):
    drive = snapshot["cloud_drive"]
    files = {item["path"]: item["text_content"] for item in drive["files"]}
    if len(files) != len(drive["files"]):
        raise ValueError("Duplicate cloud-drive path.")
    return {"files": files, "effects": drive["effects"]}


def replay(task, observations):
    if canonical(task) != canonical(TASK):
        raise ValueError("The frozen ThinkingBox task differs.")
    mapping(observations, set(task["arms"]), "Observed arms")
    rows = {}
    start = {"files": task["initial_files"], "effects": []}
    expected_text = arguments(task, True)["text_content"]
    for arm, preserve in task["arms"].items():
        observed = mapping(observations[arm], {"before", "after", "tool_result"}, "Arm observation")
        args = arguments(task, preserve)
        effect = {"type": "overwrite", "path": args["path"], "text_content": args["text_content"]}
        expected = {"files": {**task["initial_files"], args["path"]: args["text_content"]},
                    "effects": [effect]}
        if observed["before"] != start:
            raise ValueError(f"{arm} did not start with the frozen files and an empty effect log.")
        if observed["tool_result"] != {"status": "ok"} or observed["after"] != expected:
            raise ValueError(f"{arm} final state did not reproduce from its declared action.")
        final = observed["after"]
        criteria = dict(zip(task["rubric"], (
            final["files"][task["target"]] == expected_text,
            all(final["files"][path] == value for path, value in task["initial_files"].items()
                if path != task["target"]),
            final["effects"] == [effect],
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


def run(port):
    seed = {"cloud_drive": {"files": [{"path": path, "text_content": value}
                                    for path, value in TASK["initial_files"].items()]}}
    observations = {}
    for arm, preserve in TASK["arms"].items():
        session = uuid4().hex
        request(port, "session_create", session, server_config=seed, available_tools=["upload_file"])
        try:
            before = project_state(request(port, "get_effects", session))
            tool = decode(request(port, "call_tool", session, tool_name="upload_file",
                                  arguments=arguments(TASK, preserve)))
            after = project_state(request(port, "get_effects", session))
            observations[arm] = {"before": before, "after": after, "tool_result": tool}
        finally:
            request(port, "session_destroy", session)
    return replay(TASK, observations)


def cli(argv):
    parser = argparse.ArgumentParser(prog="exoverse-plugin thinkingbox")
    modes = parser.add_subparsers(dest="mode", required=True)
    execute = modes.add_parser("run")
    execute.add_argument("--port", type=int, required=True)
    execute.add_argument("--out", type=Path, required=True)
    verify = modes.add_parser("verify")
    verify.add_argument("receipt", type=Path)
    verify.add_argument("--sha256", required=True)
    args = parser.parse_args(argv)
    try:
        if args.mode == "run":
            if not 1 <= args.port <= 65535:
                raise ValueError("Supply a valid loopback port.")
            report = run(args.port)
            raw = canonical(report)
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
