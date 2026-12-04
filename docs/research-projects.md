# Research projects

Use one project database per research question. These commands work offline
from the package checkout and use the same workflow engine as a standalone study.

```sh
python3 plugins/exoverse/bin/exoverse-plugin project review.sqlite init --question "Does the review policy meet the procedure?"
python3 plugins/exoverse/bin/exoverse-plugin project review.sqlite run examples/review-workflow.json
python3 plugins/exoverse/bin/exoverse-plugin project review.sqlite list
python3 plugins/exoverse/bin/exoverse-plugin project review.sqlite draft paper.md
```

Run additional workflow files against the same project to collect more results.
An identical result is stored once. A draft includes fingerprints, methods,
replayed episode results and limitations. Preserve the project database with
the draft so another researcher can rerun the export.

## Research protocol and branching

The next version should freeze the question, hypothesis, baseline, changed
variable, task versions, seeds, criteria, budget and stopping rule before a run.
A branch should retain the parent's protocol fingerprint and record the changed
fields. Compare runs against their frozen protocols so an edit never rewrites
earlier evidence.

Harbor tasks should use the same environment interface as local workflows.
Pin task and runtime revisions, record isolation and distinguish infrastructure
failures from scores. For alignment studies, capture allowed actions,
undesirable trajectories and positive and negative controls. Score deterministic
rules first. Where a rubric needs judgment, version the judge and rubric,
blind arm labels, calibrate against human examples and allow abstention.
A paper export should cite the evidence behind every reported result and show
sample counts, failures, uncertainty and the limits of the design.

## Freeze and verify a branch

Use a JSON protocol with `question`, `hypothesis`, `environment`, `rubric`,
`judge`, `seeds`, `budget_microusd`, `stopping_rule` and `variables`.
Use a judge object describing the intended evaluator, or null for a
deterministic-only study. Put the intervention in a named member of
`variables`. For example, a memory architecture can be a single structured
variable. Prespecify smaller ablations if the combination wins.

Run from the extracted package root. After each freeze or branch command,
set `baseline_sha` or `candidate_sha` to its printed SHA-256 before
running the command that uses it.

```sh
python3 plugins/exoverse/bin/exoverse-plugin spec freeze protocol.json --out baseline.json
python3 plugins/exoverse/bin/exoverse-plugin spec branch baseline.json prompt new-prompt.json \
  --parent-sha256 "$baseline_sha" --out candidate.json
python3 plugins/exoverse/bin/exoverse-plugin spec verify baseline.json candidate.json \
  --parent-sha256 "$baseline_sha" --candidate-sha256 "$candidate_sha"
```

Take the hash values from the corresponding commands and keep them with the
study record. The replacement file contains the new JSON value for the
variable. An independent agent can run the last command with the artifacts
and the retained fingerprints. This checks protocol lineage. Harbor and judge
execution receipts are separate integrations.

## From prior work to a new method

- Extract a paper's method and assumptions, then reproduce an executable
  baseline before proposing a modification. Paper2Agent is an upstream
  example of turning paper methods into usable tools.
  [Paper2Agent](https://github.com/jmiao24/Paper2Agent)
- Treat the scoring or training rule as an intervention. Snorkel's binary-gated
  GRPO experiment suggests a reusable design for rare successes: compare
  algorithms under comparable data and rollout budgets, with separate held-out
  tasks. Its single training run per method also makes replication across seeds
  a useful follow-up. [Snorkel GDPval study](https://snorkel.ai/blog/gdpval-agents-rare-success/)
- Study concision as an efficiency intervention. Record accuracy, output
  tokens and latency, and set the required accuracy level before selecting
  a candidate. [Concise Reasoning](https://github.com/ai-wand/concise-reasoning)

Record the closest prior work, proposed mechanism and result that would
falsify it. A candidate earns a narrower novelty claim when the evidence
survives held-out tests, ablations and independent reproduction.

## Import a Harbor agent comparison

Freeze `environment` with `adapter: "harbor"`, `task_name` and
`task_checksum` as reported by Harbor. Declare `variables.agent` and branch
that variable to the candidate agent. Use `seeds: [0]` for this one-trial,
unseeded importer. Define `rubric.minimum_rewards` as a mapping from Harbor
verifier metric names to passing thresholds. Arrange for the task verifier to
emit those metrics.

Run each arm in Harbor using the same task and environment settings. Feed the
per-trial results into Exoverse after both finish. Set `evidence_sha` to
the SHA-256 printed by import before running verify.

```sh
python3 plugins/exoverse/bin/exoverse-plugin harbor import baseline.json candidate.json baseline/result.json candidate/result.json \
  --parent-sha256 "$baseline_sha" --candidate-sha256 "$candidate_sha" --out harbor-evidence.json
python3 plugins/exoverse/bin/exoverse-plugin harbor verify harbor-evidence.json --sha256 "$evidence_sha" --draft paper.md
```

The verifier needs the bundle and its separately retained fingerprint.
Drafts replay deterministic scores and display judge status. Review trial
configuration and paths before sharing a bundle. A judge configuration in
the spec records research intent, and live judge evaluation is pending.

### Frozen retrieval fallback example

The example under `examples/harbor/retrieval` uses a synthetic corpus, three
answerable questions, two missing-evidence questions and exact source-span labels.
The policies share initial retrieval and differ only in their fallback action.
Use Harbor 0.25.0 and Docker. Run the script with the Python interpreter in the
environment where Harbor is installed. The output directory must be new.

```sh
python examples/harbor/run_retrieval_study.py ./retrieval-run
```

The runner freezes both specs, runs independent Docker trials, recomputes
citation support and abstention from the retained raw answers, and exports
`paper.md`. Keep `verification.json`, the job folders and frozen evidence with
the draft. A second reader can use `harbor verify` on `evidence.json` as above
and replay each raw answer score with standard Python:

```sh
python examples/harbor/retrieval/tests/score.py path/to/verifier/answers.json \
  examples/harbor/retrieval/tests/labels.json examples/harbor/retrieval/environment/corpus.json
```

To check the complete retained run, use the same reviewed source revision and
retain the SHA-256 of both `evidence.json` and `verification.json` when you
first receive them. Pass those fingerprints to the offline verifier:

```sh
python3 examples/harbor/run_retrieval_study.py ./retrieval-run --verify \
  --evidence-sha256 "$evidence_sha" --receipt-sha256 "$receipt_sha"
```

The command checks both Harbor records, raw answers, recomputed scores and the
paper. It runs with standard Python and needs no model key, Docker or Harbor.

New runs retain the task files in `retrieval/` inside the output directory.
Keep that directory with the other artifacts. The offline verifier checks the
recorded inputs before rescoring. It reports `inputs_verified: false` for
older receipts without input fingerprints.

Current runs also freeze the canonical input manifest fingerprint inside the
baseline protocol before launching Harbor. The candidate inherits that
fingerprint. The offline verifier reports `inputs_frozen: true` only when the
receipt's input manifest matches the frozen protocol. Earlier runs retain
their existing verification behavior and report `inputs_frozen: false`.

The offline verifier also returns a `questions` array. Each entry shows the
expected source span or abstention, both submissions and the outcome for each
arm. Use it to review the individual cases behind the aggregate score.

### Move verified workflow results between projects

Use `project export` to recover a workflow evidence file from a project.
Send the evidence and retain its SHA-256 separately. A recipient can import
the evidence into their own project after replaying it against that fingerprint.

```sh
plugins/exoverse/bin/exoverse-plugin project study.sqlite export "$fingerprint" workflow-evidence.json
plugins/exoverse/bin/exoverse-plugin project recipient.sqlite init --question "Can I reproduce these scores?"
plugins/exoverse/bin/exoverse-plugin project recipient.sqlite import workflow-evidence.json --sha256 "$fingerprint"
plugins/exoverse/bin/exoverse-plugin project recipient.sqlite draft reproduced-paper.md
```

Projects can include deterministic workflows and recorded agent workflow
traces. Replay checks the recorded actions and scores. Agent execution and
provider attribution need separate evidence.

### Combine Harbor and paired-answer results

After running the Harbor example and a [paired exact-match study](model-experiments.md),
use the fingerprints recorded by each runner. Import both evidence files into
one project and export a paper.

```sh
plugin=plugins/exoverse/bin/exoverse-plugin
"$plugin" project author.sqlite init --question "How do the approaches perform?"
"$plugin" project author.sqlite import retrieval-run/evidence.json --sha256 "$harbor_sha"
"$plugin" project author.sqlite import paired-run/study.json --sha256 "$answers_sha"
"$plugin" project author.sqlite draft paper.md
```

Before sharing, inspect both evidence files. Harbor evidence includes trial
configuration and may contain local paths or runtime metadata. Predictable
answers can be guessed from their hashes. Use synthetic or sanitized inputs
when preparing a shareable study, then freeze and run it again. Editing a
sealed receipt changes its fingerprint.

Send the recipient the reviewed paper, both evidence files, the project
question, and the retained fingerprints. In a separate project, the recipient uses the same question,
imports both files with their respective fingerprints, and runs
`exoverse-plugin project recipient.sqlite verify paper.md`. Import order does
not matter. Verification regenerates the paper and compares its bytes.

The Harbor section recomputes scores from the retained trial records. For
full corpus and raw-answer replay, also keep the Harbor run directory and use
the retrieval verifier above. The paired section rechecks the exact-match
calculation using the locked answer hashes. The paper reports both rubrics
individually.

### Freeze a Harbor task directory

For a task you can use locally, retain its original directory and freeze its
paths, file bytes and executable bits before starting a study.

```sh
plugin=plugins/exoverse/bin/exoverse-plugin
"$plugin" harbor task-freeze /path/to/task --out task-manifest.json
"$plugin" harbor task-verify /path/to/task task-manifest.json --sha256 "$manifest_sha"
```

Set `manifest_sha` to the fingerprint printed by the freeze command.
Keep the manifest outside the task directory. Verification requires the task
files, the manifest, and the independently retained fingerprint. The manifest
contains paths and hashes, including paths to any hidden references. Review
it before sharing. This check does not launch Harbor or certify the task.

To bind those verified files and your draft rubric to the same protocol,
create a Harbor research spec JSON using the fields in the frozen protocol
section above. Then freeze it with the verified task manifest:

```sh
"$plugin" harbor task-bind /path/to/task task-manifest.json protocol.json \
  --sha256 "$manifest_sha" --out baseline.json
```

The result prints the baseline fingerprint for `spec branch`. The frozen
protocol includes the manifest fingerprint and the original rubric. Retain
the manifest and both fingerprints. Validate the actual Harbor task name
and checksum separately before running.

When importing completed trials from a task-bound protocol, pass both
`--task-dir /path/to/task` and `--task-manifest task-manifest.json`.
The importer checks the directory again and includes the manifest in
the exported receipt. Offline verification checks its fingerprint and
recomputes scores from the recorded rewards. Import does not establish
which bytes the Harbor runner actually used.

To prepare independent inputs for the two Harbor runs, stage the frozen task:

```sh
"$plugin" harbor task-stage /path/to/task task-manifest.json \
  --sha256 "$manifest_sha" --out staged
```

The command creates and verifies separate baseline and candidate directories.
It preserves the task directory name in both arms. It does not start Harbor
or isolate the runtime. Use the printed paths in the two trial launches.

### Run a local Harbor control comparison

Use a trusted task directory with Harbor's `no-network` policy, Docker, and
a Python environment with Harbor installed. Set the frozen task name and
checksum to the values from Harbor's `Task` loader. This comparison uses
`nop` and `oracle`, a zero model budget, and no model judge. An oracle run
requires a task solution.

```sh
python plugins/exoverse/bin/exoverse-plugin harbor run-local \
  /path/to/task task-manifest.json baseline.json candidate.json \
  --parent-sha256 "$baseline_sha" --candidate-sha256 "$candidate_sha" --out run
```

Use `--prepare-only` to validate the inputs and stage both task copies
without starting Docker. Set `DOCKER_HOST` when your Docker daemon uses a
non-default socket. Run outputs and logs may contain task data. The
`run.json` status distinguishes an unscored launch from an imported result.
Use `harbor verify` with the retained evidence fingerprint after a successful run.

Use `harbor import --retain-unscored` with two retained Harbor records
when an arm failed or lacks the required verifier rewards. The evidence
carries a reason and null rubric and pass values for unscored arms.
A completed trial with a measured zero still has a score. Replay checks both
outcomes against the retained records, including when they appear in a project
paper.
