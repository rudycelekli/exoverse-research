"""Exercise the packaged runner with real model-free Harbor controls."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from harbor.models.task.task import Task


def qualify(package, root):
    cli = package / "plugins/exoverse/bin/exoverse-plugin"

    def run(*args, offline=False):
        command = ["sudo", "unshare", "--net"] if offline else []
        completed = subprocess.run(command + [sys.executable, str(cli), *args],
                                   cwd=root, capture_output=True, text=True)
        if completed.returncode:
            print(completed.stdout, completed.stderr)
            for log in (root / "run").glob("*.log"):
                print(log.read_text()[-8000:])
            completed.check_returncode()
        return json.loads(completed.stdout)

    task = root / "review"
    files = {
        "instruction.md": "Write the synthetic review marker in /tmp/review.\n",
        "task.toml": 'version = "1.0"\n[environment]\nnetwork_mode = "no-network"\n',
        "environment/Dockerfile": "FROM python:3.12-slim\n",
        "solution/solve.sh": "#!/bin/sh\nset -eu\nprintf reviewed > /tmp/review\n",
        "tests/test.sh": (
            "#!/bin/sh\nset -eu\nreward=0\n"
            'if [ -f /tmp/review ] && [ "$(cat /tmp/review)" = reviewed ]; then reward=1; fi\n'
            """printf '{"reviewed":%s}\\n' "$reward" > /logs/verifier/reward.json\n"""
        ),
    }
    for name, content in files.items():
        path = task / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(content)
        if path.suffix == ".sh":
            path.chmod(0o755)
    identity = Task(task)
    (root / "protocol").write_text(json.dumps({
        "question": "Can the control complete the synthetic review?",
        "hypothesis": "Oracle completes the review.",
        "environment": {"adapter": "harbor", "task_name": identity.name,
                        "task_checksum": identity.checksum},
        "rubric": {"minimum_rewards": {"reviewed": 1}},
        "judge": None, "seeds": [0], "budget_microusd": 0,
        "stopping_rule": "One attempt per arm.", "variables": {"agent": "nop"},
    }))
    manifest = run("harbor", "task-freeze", "review", "--out", "manifest")["sha256"]
    base = run("harbor", "task-bind", "review", "manifest", "protocol", "--sha256", manifest,
               "--out", "base")["sha256"]
    (root / "replacement").write_text('"oracle"')
    child = run("spec", "branch", "base", "agent", "replacement", "--parent-sha256", base,
                "--out", "child")["sha256"]
    execution = run("harbor", "run-local", "review", "manifest", "base", "child",
                    "--parent-sha256", base, "--candidate-sha256", child, "--out", "run")
    assert execution["provider_model_calls"] == 0
    replay = run("harbor", "verify", "run/evidence.json", "--sha256",
                 execution["evidence_sha256"], offline=True)
    assert replay["verified"]
    assert [row["rubric"]["reviewed"]["reward"] for row in replay["results"]] == [0, 1]
    assert [row["passed"] for row in replay["results"]] == [False, True]
    print(json.dumps(replay))


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        qualify(Path(sys.argv[1]).resolve(), Path(folder))
