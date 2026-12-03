# Score structured deliverables with a frozen rubric

Use this when an agent returns a JSON object and you have reference
values for the fields you want to check. This workflow uses exact JSON
comparison and integer weights and runs without a model account.

Create `rubric.json` before collecting the outputs.

```json
{
  "schema": "exoverse.structured-rubric.v1",
  "criteria": {
    "decision": {"weight": 3, "required": true},
    "source": {"weight": 1, "required": false}
  },
  "references": {
    "review-1": {"decision": "hold", "source": "record-7"}
  }
}
```

```sh
plugin=plugins/exoverse/bin/exoverse-plugin
"$plugin" rubric freeze rubric.json --out frozen.json
```

Retain the printed fingerprint. Collect one attempt per arm for each case
and save them in `attempts.json`.

```json
{
  "review-1": {
    "baseline": {"status": "error"},
    "candidate": {"status": "completed", "output": {"decision": "hold"}}
  }
}
```

Set `rubric_sha` to the original fingerprint and run:

```sh
"$plugin" rubric score frozen.json attempts.json --rubric-sha256 "$rubric_sha" --out receipt.json
```

An error or missing attempt has a null score. A completed attempt missing
a field earns no points for that field and the receipt marks the criterion
as missing. This example gives the candidate 3 of 4 points and reports
that all required criteria passed.

Send the reviewed receipt and its original fingerprint to the recipient.
It embeds the reference values and supplied outputs, so use shareable
data. The recipient sets `receipt_sha` to the original fingerprint and runs:

```sh
"$plugin" rubric verify receipt.json --sha256 "$receipt_sha"
```

Replay recomputes the weighted results. The retained fingerprint establishes
which inputs to compare and does not establish their origin or timestamp.

## Combine the result with a research project

Import the receipt using the fingerprint produced by the score command.

```sh
"$plugin" project research.sqlite init --question "Does the fallback improve evidence handling?"
"$plugin" project research.sqlite import receipt.json --sha256 "$receipt_sha"
"$plugin" project research.sqlite draft paper.md
```

An existing project can import this evidence alongside Harbor and
paired-answer results. The paper shows case and criterion outcomes and
the frozen rubric fingerprint. It omits the original reference values
and supplied outputs. The receipt still contains those values.

A recipient creates a fresh project with the same question, imports the
same receipts with their retained fingerprints, and runs
`"$plugin" project recipient.sqlite verify paper.md`.

## Compare only scored pairs

```sh
"$plugin" rubric analyze receipt.json --sha256 "$receipt_sha"
```

Analysis first verifies the receipt. It reports how many cases were scored
in each arm and how many cases had scores in both. Changes in weighted
points and criterion transitions are calculated only for those matched cases.
The exact mean difference divides total point change by the total possible
points across matched cases. If no cases were matched, the mean is null.
Counts describe the supplied cases. A study design and suitable sample are
needed before interpreting them as a population effect.

Project drafts also reproduce the paired analysis from the verified receipt.
Unmatched cases remain visible in coverage and are excluded from the paired
delta. No separate analysis file is required for offline project review.

## Link recorded Harbor outputs

Prepare a JSON object with baseline and candidate keys, each mapping case
IDs to JSON deliverable objects. Omit a case if its deliverable was not
available. Imports that support `--retain-unscored` can carry a null
output for an explicitly unscored Harbor arm. The strict importer requires
two scored records.

```sh
"$plugin" harbor-rubric score harbor.json frozen.json outputs.json \
  --harbor-sha256 "$harbor_sha" --rubric-sha256 "$rubric_sha" --out linked.json
"$plugin" harbor-rubric verify linked.json --sha256 "$linked_sha"
"$plugin" project recipient.sqlite import linked.json --sha256 "$linked_sha"
```

The link preserves the verified Harbor record, frozen rubric and supplied
case outputs together. Its fingerprint binds those bytes for replay.
Retain the original artifact trail to establish that the supplied outputs
came from the stated trial. Freeze the rubric before collecting outputs
when using this flow for a prospective study.

To pin the structured rubric in the study protocol, put its frozen
fingerprint in `rubric.structured_rubric_sha256` alongside
`rubric.minimum_rewards` before freezing the Harbor protocol.
The linked scoring and verification commands require that exact rubric.
Earlier protocols without a rubric fingerprint can still replay their
separately supplied rubrics.

Add `--html review.html` to `harbor-rubric verify` to write a standalone
browser report after successful replay. Open the file offline to inspect
coverage, paired deltas and criterion results. Keep the linked receipt and
its trusted fingerprint for independent verification.

To verify directly from a browser, run `exoverse-plugin harbor-rubric browser`
and open the printed loopback URL. Select the linked receipt and enter
its trusted fingerprint. The local service uses the same verifier as
the CLI and keeps the submitted bytes in memory. Stop it with Ctrl+C.
