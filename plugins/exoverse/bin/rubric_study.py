"""Freeze and replay weighted comparisons of supplied structured outputs."""

import argparse
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path

from research_spec import decode
from workflow_study import EVIDENCE_LIMIT, canonical, digest, mapping, name, read

RUBRIC = "exoverse.structured-rubric.v1"
RECEIPT = "exoverse.structured-rubric-study.v1"
ARMS = ("baseline", "candidate")


def validate(rubric):
    mapping(rubric, {"schema", "criteria", "references"}, "Rubric")
    if rubric["schema"] != RUBRIC:
        raise ValueError("Unsupported rubric version.")
    criteria, references = rubric["criteria"], rubric["references"]
    if not isinstance(criteria, dict) or not 1 <= len(criteria) <= 32:
        raise ValueError("Supply 1 to 32 named criteria.")
    for field, criterion in criteria.items():
        name(field)
        mapping(criterion, {"weight", "required"}, "Criterion")
        if (type(criterion["weight"]) is not int or not 1 <= criterion["weight"] <= 1000
                or type(criterion["required"]) is not bool):
            raise ValueError("Criterion weight must be an integer from 1 to 1000 and required must be boolean.")
    if not isinstance(references, dict) or not 1 <= len(references) <= 50:
        raise ValueError("Supply 1 to 50 reference cases.")
    for case, reference in references.items():
        name(case)
        mapping(reference, set(criteria), "Reference")
    return criteria, references


def grade(criteria, reference, attempt):
    if not isinstance(attempt, dict):
        raise ValueError("Supply an attempt object for each arm.")
    if attempt.get("status") in ("error", "missing"):
        mapping(attempt, {"status"}, "Unscored attempt")
        return {"status": attempt["status"], "score": None, "criteria": {}}
    mapping(attempt, {"status", "output"}, "Completed attempt")
    output = attempt["output"]
    if attempt["status"] != "completed" or not isinstance(output, dict):
        raise ValueError("A completed attempt must contain an output object.")
    outcomes = {
        field: ("missing" if field not in output else
                "pass" if canonical(output[field]) == canonical(reference[field]) else "fail")
        for field in criteria
    }
    earned = sum(criteria[field]["weight"] for field in outcomes if outcomes[field] == "pass")
    possible = sum(criterion["weight"] for criterion in criteria.values())
    required_passed = all(outcomes[field] == "pass" for field in criteria if criteria[field]["required"])
    return {"status": "scored", "score": {"earned": earned, "possible": possible},
            "required_passed": required_passed, "criteria": outcomes}


def compare(rubric, rubric_sha256, attempts):
    criteria, references = validate(rubric)
    if digest(canonical(rubric)) != rubric_sha256:
        raise ValueError("Rubric does not match its retained fingerprint.")
    mapping(attempts, set(references), "Attempts")
    rows = {}
    for case, reference in references.items():
        pair = mapping(attempts[case], set(ARMS), "Case attempts")
        rows[case] = {arm: grade(criteria, reference, pair[arm]) for arm in ARMS}
    return {"schema": RECEIPT, "rubric": rubric, "rubric_sha256": rubric_sha256,
            "attempts": attempts, "results": rows, "model_calls": 0}


def verify_evidence(raw, fingerprint):
    if digest(raw) != fingerprint:
        raise ValueError("Receipt does not match its retained fingerprint.")
    receipt = decode(raw)
    mapping(receipt, {"schema", "rubric", "rubric_sha256", "attempts", "results", "model_calls"}, "Receipt")
    replay = compare(receipt["rubric"], receipt["rubric_sha256"], receipt["attempts"])
    if canonical(replay) != raw:
        raise ValueError("Rubric scores did not reproduce.")
    return replay


def paired_analysis(receipt, fingerprint):
    rows = receipt["results"]
    matched = {
        case: row for case, row in rows.items()
        if all(row[arm]["status"] == "scored" for arm in ARMS)
    }
    deltas = {
        case: row["candidate"]["score"]["earned"] - row["baseline"]["score"]["earned"]
        for case, row in matched.items()
    }
    possible = sum(item["weight"] for item in receipt["rubric"]["criteria"].values())
    mean = Fraction(sum(deltas.values()), possible * len(deltas)) if deltas else None
    counts = Counter((delta > 0) - (delta < 0) for delta in deltas.values())
    criteria = {}
    for field in receipt["rubric"]["criteria"]:
        transitions = Counter(
            f"{row['baseline']['criteria'][field]}_to_{row['candidate']['criteria'][field]}"
            for row in matched.values()
        )
        criteria[field] = dict(sorted(transitions.items()))
    return {
        "schema": "exoverse.structured-rubric-analysis.v1",
        "receipt_sha256": fingerprint,
        "cases": len(rows),
        "matched_cases": len(matched),
        "unmatched_cases": len(rows) - len(matched),
        "arm_status_counts": {
            arm: {status: sum(row[arm]["status"] == status for row in rows.values())
                  for status in ("scored", "error", "missing")}
            for arm in ARMS
        },
        "candidate_minus_baseline": {
            "improved": counts[1], "regressed": counts[-1], "tied": counts[0],
            "mean_normalized_delta": None if mean is None else {
                "numerator": mean.numerator, "denominator": mean.denominator,
            },
            "case_weight_deltas": deltas,
        },
        "criterion_transitions": criteria,
        "model_calls": 0,
    }


def cli(argv):
    parser = argparse.ArgumentParser(prog="exoverse-plugin rubric")
    commands = parser.add_subparsers(dest="command", required=True)
    freeze = commands.add_parser("freeze")
    freeze.add_argument("rubric", type=Path)
    score = commands.add_parser("score")
    score.add_argument("rubric", type=Path)
    score.add_argument("attempts", type=Path)
    score.add_argument("--rubric-sha256", required=True)
    for command in (freeze, score):
        command.add_argument("--out", required=True, type=Path)
    verify = commands.add_parser("verify")
    analyze = commands.add_parser("analyze")
    for command in (verify, analyze):
        command.add_argument("receipt", type=Path)
        command.add_argument("--sha256", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command in {"verify", "analyze"}:
            raw = read(args.receipt, EVIDENCE_LIMIT)
            receipt = verify_evidence(raw, args.sha256)
            if args.command == "analyze":
                print(json.dumps(paired_analysis(receipt, args.sha256), sort_keys=True))
                return 0
        else:
            rubric = decode(read(args.rubric, EVIDENCE_LIMIT))
            if args.command == "freeze":
                validate(rubric)
                raw = canonical(rubric)
            else:
                replay = compare(rubric, args.rubric_sha256, decode(read(args.attempts)))
                raw = canonical(replay)
            if len(raw) > EVIDENCE_LIMIT:
                raise ValueError("Output exceeds the evidence limit.")
            with args.out.open("xb") as stream:
                stream.write(raw)
        report = {"sha256": digest(raw), "model_calls": 0}
        if args.command == "verify":
            report["verified"] = True
        print(json.dumps(report))
        return 0
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as error:
        print(json.dumps({"error": str(error)}))
        return 1
