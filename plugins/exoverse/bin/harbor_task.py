"""Bind a researcher-provided Harbor task directory to reproducible bytes."""

import argparse
import hashlib
import json
import re
import shutil
import stat
from pathlib import Path, PurePosixPath

from research_spec import decode, freeze as freeze_protocol, load, protocol
from workflow_study import EVIDENCE_LIMIT, LIMIT, canonical, digest, mapping, read

SCHEMA = "exoverse.harbor-task-manifest.v1"


def file_binding(path, mode):
    sha = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
            size += len(block)
    return {"sha256": sha.hexdigest(), "size_bytes": size, "execute_bits": mode & 0o111}


def inventory(root):
    if not stat.S_ISDIR(root.lstat().st_mode):
        raise ValueError("Supply a task directory, without a symbolic link at its root.")
    entries = {}
    pending = [root]
    while pending:
        for path in pending.pop().iterdir():
            relative = path.relative_to(root).as_posix()
            if "\\" in relative or any(ord(char) < 32 for char in relative):
                raise ValueError("Task paths must be portable POSIX paths.")
            mode = path.lstat().st_mode
            if stat.S_ISDIR(mode):
                entries[relative] = {"type": "directory"}
                pending.append(path)
            elif stat.S_ISREG(mode):
                entries[relative] = {"type": "file", **file_binding(path, mode)}
            else:
                raise ValueError(f"Only regular files and directories are supported: {relative}.")
    for required in ("task.toml", "instruction.md"):
        if entries.get(required, {}).get("type") != "file":
            raise ValueError(f"Harbor task directory is missing {required}.")
    return {"schema": SCHEMA, "entries": entries}


def bind_protocol(draft, fingerprint):
    plan = protocol(draft)
    environment = plan["environment"]
    if environment.get("adapter") != "harbor":
        raise ValueError("The protocol must use the Harbor adapter.")
    prior = environment.get("input_manifest_sha256", fingerprint)
    if prior != fingerprint:
        raise ValueError("The protocol already binds a different Harbor task manifest.")
    return freeze_protocol({**plan, "environment": {
        **environment, "input_manifest_sha256": fingerprint, "input_manifest_schema": SCHEMA,
    }})


def validate_entries(manifest):
    mapping(manifest, {"schema", "entries"}, "Task manifest")
    entries = manifest["entries"]
    if not isinstance(entries, dict):
        raise ValueError("Task manifest entries must be an object.")
    for required in ("task.toml", "instruction.md"):
        if not isinstance(entries.get(required), dict) or entries[required].get("type") != "file":
            raise ValueError(f"Task manifest is missing the required file {required}.")
    for name, entry in entries.items():
        path = PurePosixPath(name)
        if (not path.parts or path.is_absolute() or path.as_posix() != name or ".." in path.parts
                or "\\" in name or any(ord(char) < 32 for char in name)):
            raise ValueError("Task manifest contains a nonportable path.")
        if path.parent.parts and entries.get(path.parent.as_posix()) != {"type": "directory"}:
            raise ValueError("Task manifest is missing a parent directory.")
        if entry == {"type": "directory"}:
            continue
        mapping(entry, {"type", "sha256", "size_bytes", "execute_bits"}, "Task file")
        fingerprint, size, mode = (entry[field] for field in ("sha256", "size_bytes", "execute_bits"))
        if (entry["type"] != "file" or not isinstance(fingerprint, str)
                or not re.fullmatch(r"[a-f0-9]{64}", fingerprint)
                or type(size) is not int or size < 0
                or type(mode) is not int or mode < 0 or mode & ~0o111):
            raise ValueError("Task manifest contains invalid file metadata.")


def verify_manifest(raw, fingerprint, task=None):
    if digest(raw) != fingerprint:
        raise ValueError("Manifest does not match its retained fingerprint.")
    manifest = decode(raw)
    if not isinstance(manifest, dict) or manifest.get("schema") != SCHEMA or canonical(manifest) != raw:
        raise ValueError("Expected a canonical Harbor task manifest.")
    validate_entries(manifest)
    if task is not None and canonical(inventory(task)) != raw:
        raise ValueError("Task files or executable permissions differ from the frozen manifest.")
    return manifest


def stage_task(task, raw, fingerprint, output):
    verify_manifest(raw, fingerprint, task)
    destinations = {arm: output / arm / task.resolve().name for arm in ("baseline", "candidate")}
    output.mkdir(mode=0o700)
    try:
        for destination in destinations.values():
            shutil.copytree(task, destination, symlinks=True)
            verify_manifest(raw, fingerprint, destination)
    except (OSError, ValueError, RuntimeError):
        shutil.rmtree(output)
        raise
    return {arm: str(path) for arm, path in destinations.items()}


def cli(argv):
    parser = argparse.ArgumentParser(prog="exoverse-plugin harbor")
    commands = parser.add_subparsers(dest="command", required=True)
    freeze = commands.add_parser("task-freeze")
    freeze.add_argument("task", type=Path)
    freeze.add_argument("--out", type=Path, required=True)
    verify = commands.add_parser("task-verify")
    bind = commands.add_parser("task-bind")
    stage = commands.add_parser("task-stage")
    for command in (verify, bind, stage):
        command.add_argument("task", type=Path)
        command.add_argument("manifest", type=Path)
        command.add_argument("--sha256", required=True)
    bind.add_argument("protocol", type=Path)
    bind.add_argument("--out", type=Path, required=True)
    stage.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        manifest_path = args.out if args.command == "task-freeze" else args.manifest
        task_root = args.task.resolve()
        paths = (manifest_path, args.out) if args.command in {"task-bind", "task-stage"} else (manifest_path,)
        if any(path.resolve().is_relative_to(task_root) for path in paths):
            raise ValueError("Keep the manifest outside the task directory.")
        if args.command != "task-freeze":
            retained = read(args.manifest, EVIDENCE_LIMIT)
            if digest(retained) != args.sha256:
                raise ValueError("Manifest does not match its retained fingerprint.")
        manifest = inventory(args.task)
        raw = canonical(manifest)
        if len(raw) > EVIDENCE_LIMIT:
            raise ValueError("Task manifest exceeds the evidence limit.")
        report = {"sha256": digest(raw), "entries": len(manifest["entries"]), "model_calls": 0}
        if args.command == "task-stage":
            report["task_dirs"] = stage_task(args.task, retained, args.sha256, args.out)
            report["verified"] = True
        elif args.command == "task-freeze":
            with args.out.open("xb") as output:
                output.write(raw)
        else:
            if raw != retained:
                raise ValueError("Task files or executable permissions differ from the frozen manifest.")
            report["verified"] = True
            if args.command == "task-bind":
                frozen = canonical(bind_protocol(load(args.protocol), report["sha256"]))
                if len(frozen) > LIMIT:
                    raise ValueError("Frozen protocol exceeds the input limit.")
                with args.out.open("xb") as output:
                    output.write(frozen)
                report["manifest_sha256"] = report["sha256"]
                report["sha256"] = digest(frozen)
        print(json.dumps(report))
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(json.dumps({"error": str(error)}))
        return 1
