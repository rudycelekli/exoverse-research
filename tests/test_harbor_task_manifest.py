import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/exoverse/bin/exoverse-plugin"


class HarborTaskManifestTest(unittest.TestCase):
    def test_bind_copied_task_and_detect_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original, copied = root / "original", root / "copied"
            shutil.copytree(ROOT / "examples/harbor/retrieval", original)
            (original / "tests/test.sh").chmod(0o700)
            shutil.copytree(original, copied)
            manifest = root / "manifest.json"

            def cli(*args, status=0):
                result = subprocess.run(
                    [sys.executable, str(PLUGIN), "harbor", *map(str, args)],
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, status, result.stdout + result.stderr)
                return json.loads(result.stdout)

            frozen = cli("task-freeze", original, "--out", manifest)
            verify = ("task-verify", copied, manifest, "--sha256", frozen["sha256"])
            self.assertTrue(cli(*verify)["verified"])
            task = copied / "task.toml"
            raw = task.read_bytes()
            task.write_bytes(raw + b"\n")
            self.assertIn("differ from the frozen manifest", cli(*verify, status=1)["error"])
            task.write_bytes(raw)
            task.chmod(task.stat().st_mode ^ 0o100)
            self.assertIn("executable permissions", cli(*verify, status=1)["error"])
            task.chmod(task.stat().st_mode ^ 0o100)
            runner = copied / "tests/test.sh"
            runner.chmod(0o610)
            self.assertIn("executable permissions", cli(*verify, status=1)["error"])
            runner.chmod(0o700)
            added = copied / "new.txt"
            added.write_text("new")
            self.assertIn("differ from the frozen manifest", cli(*verify, status=1)["error"])
            added.unlink()
            (copied / "link").symlink_to(task)
            self.assertIn("Only regular files", cli(*verify, status=1)["error"])
            self.assertIn("outside the task directory",
                          cli("task-freeze", original, "--out", original / "output.json", status=1)["error"])
