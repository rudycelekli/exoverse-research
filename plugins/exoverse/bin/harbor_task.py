"""Bind a researcher-provided Harbor task directory to reproducible bytes."""

import argparse
import hashlib
import json
import stat
from pathlib import Path

from workflow_study import EVIDENCE_LIMIT, canonical, digest, read

SCHEMA = "exoverse.harbor-task-manifest.v1"


def file_binding(path, mode):
    sha = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
            size += len(block)
    return {"sha256": sha.hexdigest(), "size_bytes": size, "executable": bool(mode & 0o111)}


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


def cli(argv):
    parser = argparse.ArgumentParser(prog="exoverse-plugin harbor")
    commands = parser.add_subparsers(dest="command", required=True)
    freeze = commands.add_parser("task-freeze")
    freeze.add_argument("task", type=Path)
    freeze.add_argument("--out", type=Path, required=True)
    verify = commands.add_parser("task-verify")
    verify.add_argument("task", type=Path)
    verify.add_argument("manifest", type=Path)
    verify.add_argument("--sha256", required=True)
    args = parser.parse_args(argv)
    try:
        manifest_path = args.out if args.command == "task-freeze" else args.manifest
        if manifest_path.resolve().is_relative_to(args.task.resolve()):
            raise ValueError("Keep the manifest outside the task directory.")
        if args.command == "task-verify":
            retained = read(args.manifest, EVIDENCE_LIMIT)
            if digest(retained) != args.sha256:
                raise ValueError("Manifest does not match its retained fingerprint.")
        manifest = inventory(args.task)
        raw = canonical(manifest)
        if len(raw) > EVIDENCE_LIMIT:
            raise ValueError("Task manifest exceeds the evidence limit.")
        report = {"sha256": digest(raw), "entries": len(manifest["entries"]), "model_calls": 0}
        if args.command == "task-freeze":
            with args.out.open("xb") as output:
                output.write(raw)
        else:
            if raw != retained:
                raise ValueError("Task files or executable permissions differ from the frozen manifest.")
            report["verified"] = True
        print(json.dumps(report))
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(json.dumps({"error": str(error)}))
        return 1
