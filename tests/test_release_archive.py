"""Exercise archive version checks against exact committed bytes."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "scripts/build-research-zip.py"


class ReleaseArchiveTest(unittest.TestCase):
    def test_rejects_version_mismatches_before_writing_an_archive(self):
        targets = (
            (".claude-plugin/marketplace.json", "Claude Code marketplace"),
            ("plugins/exoverse/.claude-plugin/plugin.json", "Claude Code plugin"),
            ("plugins/exoverse/.codex-plugin/plugin.json", "Codex plugin"),
        )
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            source = work / "source"
            subprocess.run(
                ["git", "clone", "--quiet", "--shared", str(ROOT), str(source)],
                check=True, capture_output=True,
            )

            def git(*args):
                result = subprocess.run(
                    ["git", "-C", str(source), *args],
                    text=True, check=True, capture_output=True,
                )
                return result.stdout.strip()

            def build(name):
                archive = work / f"{name}.zip"
                result = subprocess.run(
                    [sys.executable, str(BUILDER), str(source), git("rev-parse", "HEAD"), str(archive)],
                    text=True, capture_output=True,
                )
                return archive, result

            baseline = git("rev-parse", "HEAD")
            archive, result = build("consistent")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(archive.is_file())
            with zipfile.ZipFile(archive) as package:
                manifest = json.loads(package.read("PACKAGE-MANIFEST.json"))
                self.assertEqual(manifest["source_revision"], baseline)
                self.assertCountEqual(package.namelist(), ["PACKAGE-MANIFEST.json", *manifest["files"]])
                for name, record in manifest["files"].items():
                    payload = package.read(name)
                    self.assertEqual(len(payload), record["bytes"], name)
                    self.assertEqual(hashlib.sha256(payload).hexdigest(), record["sha256"], name)
            for path, component in targets:
                with self.subTest(component=component):
                    git("reset", "--hard", baseline)
                    descriptor = source / path
                    data = json.loads(descriptor.read_text())
                    entry = data
                    if component == "Claude Code marketplace":
                        entry = next(plugin for plugin in data["plugins"] if plugin["name"] == "exoverse")
                    entry["version"] += "-mismatch"
                    descriptor.write_text(json.dumps(data) + "\n")
                    git("add", path)
                    git("-c", "user.name=Archive test", "-c", "user.email=archive-test@example.invalid",
                        "-c", "commit.gpgsign=false", "commit", "-m", "Test mismatched plugin version")
                    archive, result = build(component)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(f"{component} version", result.stderr)
                    self.assertFalse(archive.exists())
                    self.assertFalse(archive.with_suffix(".zip.sha256").exists())
