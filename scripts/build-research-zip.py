"""Build the allowlisted offline research ZIP from an exact Git commit."""

import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import subprocess
import tarfile
import zipfile

parser = argparse.ArgumentParser()
parser.add_argument("repository", type=Path)
parser.add_argument("revision")
parser.add_argument("archive", type=Path)
parser.add_argument("--additions", type=Path,
                    default=Path(__file__).with_name("research-release-additions.json"),
                    help="Reviewed JSON array of extra exact paths from the revision.")
args = parser.parse_args()

def git(*argv):
    return subprocess.check_output(["git", "-C", str(args.repository), *argv])

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def safe_relative(value):
    path = PurePosixPath(value)
    if (not path.parts or path.is_absolute() or ".." in path.parts
            or "\\" in value or any(ord(char) < 32 for char in value) or str(path) != value):
        raise ValueError(f"Invalid archive path: {value}")
    return value

actual = git("rev-parse", "--verify", f"{args.revision}^{{commit}}").decode().strip()
if actual != args.revision:
    raise ValueError("Supply the complete expected source revision.")
manifest = json.loads(git("show", f"{actual}:PACKAGE-MANIFEST.json"))
manifest["source_revision"] = actual
files = manifest["files"]
retained = {
    safe_relative(name): safe_relative(row["source"])
    for name, row in files.items()
}
if args.additions is not None:
    additions = json.loads(args.additions.read_text())
    if not isinstance(additions, list) or any(not isinstance(name, str) for name in additions):
        raise ValueError("Expected a JSON array of exact relative paths.")
    for item in additions:
        name = safe_relative(item)
        if name in retained:
            raise ValueError(f"Duplicate archive path: {name}")
        retained[name] = name
if "PACKAGE-MANIFEST.json" in retained:
    raise ValueError("A package manifest cannot inventory itself.")
tar_data = git("--literal-pathspecs", "archive", "--format=tar", actual, "--", *sorted(set(retained.values())))
buffer = io.BytesIO()
with tarfile.open(fileobj=io.BytesIO(tar_data), mode="r:") as source, zipfile.ZipFile(
    buffer, "w", compression=zipfile.ZIP_DEFLATED
) as target:
    def add(name, raw, mode):
        item = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
        item.create_system = 3
        item.external_attr = (stat.S_IFREG | (mode & 0o777)) << 16
        target.writestr(item, raw, compress_type=zipfile.ZIP_DEFLATED)
    for name, repo_path in sorted(retained.items()):
        member = source.getmember(repo_path)
        if not member.isfile():
            raise ValueError(f"Expected a regular source file: {repo_path}")
        with source.extractfile(member) as entry:
            raw = entry.read()
        files[name] = {"source": repo_path, "sha256": sha(raw), "bytes": len(raw)}
        add(name, raw, 0o755 if member.mode & 0o111 else 0o644)
    version = manifest["plugin_version"]
    if not isinstance(version, str) or not version:
        raise ValueError("The package manifest must declare a plugin version.")

    def descriptor(name):
        return json.loads(target.read(name))

    versions = {
        "Claude Code plugin": descriptor("plugins/exoverse/.claude-plugin/plugin.json")["version"],
        "Codex plugin": descriptor("plugins/exoverse/.codex-plugin/plugin.json")["version"],
    }
    marketplace = descriptor(".claude-plugin/marketplace.json")
    entries = [plugin for plugin in marketplace["plugins"] if plugin["name"] == "exoverse"]
    if len(entries) != 1:
        raise ValueError("The Claude Code marketplace must declare exactly one Exoverse plugin.")
    versions["Claude Code marketplace"] = entries[0]["version"]
    for component, declared in versions.items():
        if declared != version:
            raise ValueError(f"{component} version {declared!r} disagrees with package version {version!r}.")

    add("PACKAGE-MANIFEST.json", (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode(), 0o644)
archive_bytes = buffer.getvalue()
with args.archive.open("xb") as output:
    output.write(archive_bytes)
archive_sha = sha(archive_bytes)
args.archive.with_suffix(".zip.sha256").write_text(f"{archive_sha}  {args.archive.name}\n")
print(json.dumps({"archive": str(args.archive), "revision": actual, "sha256": archive_sha,
                  "version": manifest["plugin_version"], "entries": len(files)+1}, indent=2))
