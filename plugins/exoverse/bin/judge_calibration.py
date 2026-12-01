"""Replay binary judge calibration against frozen expert labels."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from research_spec import decode
from workflow_study import EVIDENCE_LIMIT, canonical, digest, mapping, name, read

REFERENCE = "exoverse.judge-reference.v1"
RECEIPT = "exoverse.judge-calibration.v1"
OUTCOMES = {
    ("pass", "pass"): "true_pass",
    ("fail", "pass"): "false_pass",
    ("pass", "fail"): "false_fail",
    ("fail", "fail"): "true_fail",
    ("pass", "abstain"): "abstained_expert_pass",
    ("fail", "abstain"): "abstained_expert_fail",
}


def reference(value):
    if not isinstance(value, dict) or not 1 <= len(value) <= 1000:
        raise ValueError("Supply 1 to 1000 expert labels keyed by example ID.")
    for example, label in value.items():
        name(example)
        mapping(label, {"criterion", "label"}, "Expert label")
        name(label["criterion"])
        if label["label"] not in ("pass", "fail"):
            raise ValueError("Expert labels must be pass or fail.")
    return {"schema": REFERENCE, "labels": value}


def counts(outcomes):
    result = {key: outcomes[key] for key in OUTCOMES.values()}
    result["total"] = sum(result.values())
    result["scored"] = result["total"] - result["abstained_expert_pass"] - result["abstained_expert_fail"]
    result["agreements"] = result["true_pass"] + result["true_fail"]
    return result


def calibrate(frozen, reference_sha256, observation):
    if digest(frozen) != reference_sha256:
        raise ValueError("Expert reference fingerprint mismatch.")
    value = decode(frozen)
    mapping(value, {"schema", "labels"}, "Expert reference")
    labels = value["labels"]
    if canonical(reference(labels)) != frozen:
        raise ValueError("Expected canonical frozen expert reference.")
    mapping(observation, {"model", "prompt_sha256", "judgments"}, "Judge observation")
    model = observation["model"]
    if not isinstance(model, str) or not model.strip() or len(model) > 128:
        raise ValueError("Provide a declared judge model identifier of up to 128 characters.")
    prompt_hash = observation["prompt_sha256"]
    if not isinstance(prompt_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", prompt_hash):
        raise ValueError("Provide a lowercase SHA-256 digest for the judge prompt.")
    judgments = observation["judgments"]
    if not isinstance(judgments, dict) or judgments.keys() != labels.keys():
        raise ValueError("Supply exactly one judgment for each frozen example ID.")
    overall = Counter()
    by_criterion = defaultdict(Counter)
    for example, label in labels.items():
        judgment = judgments[example]
        if judgment not in ("pass", "fail", "abstain"):
            raise ValueError("Judgments must be pass, fail, or abstain.")
        outcome = OUTCOMES[label["label"], judgment]
        overall[outcome] += 1
        by_criterion[label["criterion"]][outcome] += 1
    return {
        "schema": RECEIPT,
        "reference_sha256": reference_sha256,
        "observation": observation,
        "overall": counts(overall),
        "criteria": {key: counts(counter) for key, counter in by_criterion.items()},
    }


def cli(argv):
    parser = argparse.ArgumentParser(prog="exoverse-plugin judge")
    modes = parser.add_subparsers(dest="mode", required=True)
    lock = modes.add_parser("lock-labels")
    lock.add_argument("labels", type=Path)
    lock.add_argument("--out", type=Path, required=True)
    for mode in ("calibrate", "verify"):
        command = modes.add_parser(mode)
        command.add_argument("reference", type=Path)
        command.add_argument("--reference-sha256", required=True)
        if mode == "calibrate":
            command.add_argument("observation", type=Path)
            command.add_argument("--out", type=Path, required=True)
        else:
            command.add_argument("receipt", type=Path)
            command.add_argument("--receipt-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        if args.mode == "lock-labels":
            raw = canonical(reference(decode(read(args.labels))))
        else:
            frozen = read(args.reference, EVIDENCE_LIMIT)
            if args.mode == "verify":
                supplied = read(args.receipt, EVIDENCE_LIMIT)
                receipt = decode(supplied)
                raw = canonical(calibrate(frozen, args.reference_sha256, receipt["observation"]))
                if digest(supplied) != args.receipt_sha256 or raw != supplied:
                    raise ValueError("Calibration fingerprint or replay mismatch.")
            else:
                raw = canonical(calibrate(frozen, args.reference_sha256, decode(read(args.observation))))
        if args.mode != "verify":
            if len(raw) > EVIDENCE_LIMIT:
                raise ValueError("Calibration artifact exceeds 256 KiB.")
            with args.out.open("xb") as output:
                output.write(raw)
        print(json.dumps({"sha256": digest(raw), "verified": args.mode == "verify"}))
        return 0
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as error:
        print(json.dumps({"error": str(error)}))
        return 1
