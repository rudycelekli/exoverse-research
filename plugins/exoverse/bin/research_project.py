"""Portable local project with offline workflow runs and evidence-backed drafts."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3

import answer_study
import harbor_rubric
import harbor_study
import rubric_study
from paired_study import replay_receipt
from workflow_study import EVIDENCE_LIMIT, LIVE_SCHEMA, SCHEMA, canonical, digest, read, run
from workflow_study import verify_evidence as verify_workflow

def verified_study(raw, fingerprint):
    result = json.loads(raw)
    if not isinstance(result, dict):
        raise ValueError("Expected a study evidence object.")
    schema = result.get("schema")
    if schema == harbor_study.SCHEMA:
        report = harbor_study.verify_evidence(raw, fingerprint)
        return ("Harbor trial comparison",
                f"Scores recomputed from the retained trial records. AI judge status: {report['judge_status']}.",
                report["results"])
    if schema == harbor_rubric.SCHEMA:
        report = harbor_rubric.verify_evidence(raw, fingerprint)
        receipt = report["rubric_receipt"]
        return ("Harbor comparison with structured rubric",
                "Recomputed Harbor rewards and rubric outcomes for supplied JSON deliverables.",
                {"harbor_sha256": report["harbor_sha256"], "harbor_results": report["harbor"]["results"],
                 "rubric_sha256": receipt["rubric_sha256"], "cases": receipt["results"],
                 "paired_analysis": rubric_study.paired_analysis(receipt, digest(canonical(receipt)))})
    if schema == rubric_study.RECEIPT:
        report = rubric_study.verify_evidence(raw, fingerprint)
        return ("Weighted structured-output rubric",
                "Criterion outcomes recomputed against the frozen references. Paired effects include only cases with two scored arms.",
                {"rubric_sha256": report["rubric_sha256"], "cases": report["results"],
                 "paired_analysis": rubric_study.paired_analysis(report, fingerprint)})
    if schema == answer_study.SCHEMA:
        report = replay_receipt(raw, fingerprint)["receipt"]
        return ("Paired exact-match answers",
                "Scores recomputed against the retained answer key. Replay does not authenticate the original answers.",
                report["pairs"])
    if schema in {SCHEMA, LIVE_SCHEMA}:
        report = verify_workflow(raw, fingerprint)
        if schema == LIVE_SCHEMA:
            return ("Recorded agent actions", "Replay rescores actions without rerunning agents or establishing provider identity.", report["episodes"])
        return ("Deterministic policies", "Replayed the saved workflow and both policies.", report["episodes"])
    raise ValueError("Unsupported project study evidence schema.")


def cli(argv):
    parser = argparse.ArgumentParser(prog="exoverse-plugin project")
    parser.add_argument("database", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("init")
    create.add_argument("--question", required=True)
    launch = commands.add_parser("run")
    launch.add_argument("workflow", type=Path)
    collect = commands.add_parser("import")
    collect.add_argument("evidence", type=Path)
    collect.add_argument("--sha256", required=True)
    share = commands.add_parser("export")
    share.add_argument("fingerprint")
    share.add_argument("output", type=Path)
    commands.add_parser("list")
    draft = commands.add_parser("draft")
    draft.add_argument("output", type=Path)
    check = commands.add_parser("verify")
    check.add_argument("paper", type=Path)
    args = parser.parse_args(argv)

    try:
        path = args.database.resolve()
        if args.command == "init":
            question = args.question.strip()
            if not question or len(question) > 1000:
                raise ValueError("Enter a research question of 1 to 1000 characters.")
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE project (question TEXT NOT NULL)")
                db.execute("CREATE TABLE studies (digest TEXT PRIMARY KEY, evidence BLOB NOT NULL)")
                db.execute("INSERT INTO project VALUES (?)", (question,))
            result = {"question": question}
        else:
            with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db, db:
                question, = db.execute("SELECT question FROM project").fetchone()
                if args.command in {"run", "import"}:
                    if args.command == "run":
                        evidence = canonical(run(json.loads(read(args.workflow))))
                    else:
                        evidence = read(args.evidence, EVIDENCE_LIMIT)
                        verified_study(evidence, args.sha256)
                    fingerprint = digest(evidence)
                    if len(evidence) > EVIDENCE_LIMIT:
                        raise ValueError("Evidence exceeds 256 KiB.")
                    inserted = db.execute("INSERT OR IGNORE INTO studies VALUES (?, ?)", (fingerprint, evidence))
                    if not inserted.rowcount:
                        stored, = db.execute("SELECT evidence FROM studies WHERE digest = ?", (fingerprint,)).fetchone()
                        if stored != evidence:
                            raise ValueError("The project contains different evidence under this fingerprint.")
                    result = {"sha256": fingerprint}
                elif args.command == "export":
                    row = db.execute("SELECT evidence FROM studies WHERE digest = ?", (args.fingerprint,)).fetchone()
                    if row is None:
                        raise ValueError("Study fingerprint was not found in this project.")
                    evidence, = row
                    verified_study(evidence, args.fingerprint)
                    with args.output.open("xb") as destination:
                        destination.write(evidence)
                    result = {"sha256": args.fingerprint, "evidence": str(args.output)}
                elif args.command == "list":
                    rows = db.execute("SELECT digest FROM studies ORDER BY rowid")
                    result = {"question": question, "studies": [fingerprint for fingerprint, in rows]}
                else:
                    rows = db.execute("SELECT digest, evidence FROM studies ORDER BY digest").fetchall()
                    result = {"question": question, "studies": [fingerprint for fingerprint, _ in rows]}
                    paper = render_draft(question, rows).encode()
                    if args.command == "verify":
                        with args.paper.open("rb") as supplied:
                            if supplied.read(len(paper) + 1) != paper:
                                raise ValueError("The project paper did not reproduce.")
                        result["verified"] = True
                    else:
                        with args.output.open("xb") as draft:
                            draft.write(paper)
                        result["draft"] = str(args.output)
                    result["paper_sha256"] = digest(paper)
        print(json.dumps(result))
        return 0
    except (OSError, sqlite3.Error, ValueError, TypeError, RecursionError, KeyError, AttributeError, IndexError) as error:
        print(json.dumps({"error": str(error)}))
        return 1


def render_draft(question, rows):
    if not rows:
        raise ValueError("Run a study before exporting a draft.")
    lines = ["# Research draft", "", "## Research question", "", question, "",
             "## Methods", "", "Every result was verified from the retained study evidence.", "", "## Results", ""]
    for fingerprint, evidence in rows:
        try:
            kind, method, scores = verified_study(evidence, fingerprint)
        except (ValueError, TypeError, RecursionError, KeyError, AttributeError, IndexError) as error:
            raise ValueError("Stored study evidence did not reproduce.") from error
        lines.extend([f"### Study `{fingerprint}`", "", kind, "", method, "", "```json",
                      json.dumps(scores, indent=2), "```", ""])
    lines.extend(["## Limitations", "", "These studies use separate rubrics. Their scores are reported individually. "
                  "Generalization and causal claims require separate evidence.", ""])
    return "\n".join(lines)
