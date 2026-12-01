"""Replay exact rubric scoring over recorded Harbor JSON deliverables."""
import argparse
import json
from pathlib import Path

import harbor_study
import rubric_study
from research_spec import decode
from workflow_study import EVIDENCE_LIMIT, canonical, digest, mapping, read

SCHEMA = "exoverse.harbor-rubric-link.v1"


def link(harbor_raw, harbor_sha, rubric, rubric_sha, outputs):
    harbor = harbor_study.verify_evidence(harbor_raw, harbor_sha)
    pinned = harbor["baseline"]["protocol"]["rubric"].get("structured_rubric_sha256")
    if pinned is not None and pinned != rubric_sha:
        raise ValueError("Structured rubric differs from the frozen Harbor protocol.")
    _, cases = rubric_study.validate(rubric)
    mapping(outputs, set(rubric_study.ARMS), "Arm outputs")
    attempts = {case: {} for case in cases}
    for row in harbor["results"]:
        arm = row["arm"]
        arm_outputs = outputs[arm]
        if row.get("status") == "unscored":
            if arm_outputs is not None:
                raise ValueError("An unscored Harbor arm must supply null outputs.")
        elif not isinstance(arm_outputs, dict) or arm_outputs.keys() - cases.keys():
            raise ValueError("Supply case-keyed JSON objects for each scored Harbor arm.")
        for case in cases:
            if arm_outputs is None:
                attempt = {"status": "error"}
            elif case not in arm_outputs:
                attempt = {"status": "missing"}
            else:
                attempt = {"status": "completed", "output": arm_outputs[case]}
            attempts[case][arm] = attempt
    rubric_receipt = rubric_study.compare(rubric, rubric_sha, attempts)
    return {"schema": SCHEMA, "harbor": harbor, "harbor_sha256": harbor_sha,
            "outputs": outputs, "rubric_receipt": rubric_receipt}


def verify_evidence(raw, fingerprint):
    if digest(raw) != fingerprint:
        raise ValueError("Linked evidence fingerprint differs.")
    value = decode(raw)
    receipt = value["rubric_receipt"]
    replay = link(canonical(value["harbor"]), value["harbor_sha256"],
                  receipt["rubric"], receipt["rubric_sha256"], value["outputs"])
    if canonical(replay) != raw:
        raise ValueError("Linked Harbor rubric results did not reproduce.")
    return replay


def cli(argv):
    parser = argparse.ArgumentParser(prog="exoverse-plugin harbor-rubric")
    commands = parser.add_subparsers(dest="mode", required=True)
    score = commands.add_parser("score")
    for field in ("harbor", "rubric", "outputs"):
        score.add_argument(field, type=Path)
    score.add_argument("--harbor-sha256", required=True)
    score.add_argument("--rubric-sha256", required=True)
    score.add_argument("--out", required=True, type=Path)
    verify = commands.add_parser("verify")
    verify.add_argument("evidence", type=Path)
    verify.add_argument("--sha256", required=True)
    args = parser.parse_args(argv)
    try:
        if args.mode == "score":
            result = link(read(args.harbor, EVIDENCE_LIMIT), args.harbor_sha256,
                          decode(read(args.rubric, EVIDENCE_LIMIT)), args.rubric_sha256,
                          decode(read(args.outputs, EVIDENCE_LIMIT)))
            raw = canonical(result)
            if len(raw) > EVIDENCE_LIMIT:
                raise ValueError("Linked evidence exceeds 256 KiB.")
            with args.out.open("xb") as output:
                output.write(raw)
        else:
            raw = read(args.evidence, EVIDENCE_LIMIT)
            result = verify_evidence(raw, args.sha256)
        receipt = result["rubric_receipt"]
        print(json.dumps({"sha256": digest(raw), "verified": args.mode == "verify",
                          "analysis": rubric_study.paired_analysis(receipt, digest(canonical(receipt)))}))
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError) as error:
        print(json.dumps({"error": str(error)}))
        return 1
