import json
from pathlib import Path
import subprocess
import sys
import unittest

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/exoverse/bin/exoverse-plugin"


class EnvironmentInventoryTest(unittest.TestCase):
    def test_packaged_commands_and_offline_requirements(self):
        launcher = [sys.executable, str(PLUGIN)]
        inventory = json.loads(subprocess.check_output([*launcher, "environments"], text=True))
        self.assertEqual(inventory["schema"], "exoverse.environment-inventory.v1")
        adapters = {row["id"]: row for row in inventory["adapters"]}
        self.assertEqual(set(adapters), {"finite-workflow", "harbor", "native-agent-workflow"})
        self.assertEqual(adapters["finite-workflow"]["restore"], "workflow restore")
        self.assertIsNone(adapters["harbor"]["restore"])
        self.assertIsNone(adapters["native-agent-workflow"]["run"])
        for adapter in adapters.values():
            self.assertEqual(adapter["verify_requirements"], ["python3"])
            for action in ("run", "verify", "checkpoint", "restore", "evidence_import"):
                if adapter.get(action):
                    subprocess.run([*launcher, *adapter[action].split(), "--help"],
                                   check=True, capture_output=True, text=True)
