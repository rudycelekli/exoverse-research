# Calibrate a judge against expert labels

Use this check before relying on an AI judge for a subjective criterion. Keep
the calibration examples separate from prompt development and retain the
example-to-evidence mapping in your study. Record the model identifier and the
SHA-256 of the exact judging prompt in the observation.

Save the expert reference as a JSON object keyed by example ID, with one
criterion and one binary label per ID.

```json
{"case-1":{"criterion":"citation-support","label":"fail"},"case-2":{"criterion":"citation-support","label":"pass"}}
```

Run `exoverse-plugin judge lock-labels labels.json --out reference.json` before
collecting judge responses. Save the resulting SHA-256 as a study input.

Save judge observations as JSON with keys `model`, `prompt_sha256`, and
`judgments`. The judgments object uses those same example IDs and accepts
`pass`, `fail`, or explicit `abstain`.

```sh
exoverse-plugin judge calibrate reference.json observation.json \
  --reference-sha256 "$REFERENCE_SHA256" --out receipt.json
exoverse-plugin judge verify reference.json receipt.json \
  --reference-sha256 "$REFERENCE_SHA256" --receipt-sha256 "$RECEIPT_SHA256"
```

Share both files and both recorded fingerprints with the verifier. Use
`scored / total` for coverage, `agreements / scored` for agreement among
scored cases, and `false_pass / (false_pass + true_fail)` for the false-pass
rate among scored expert negatives. A zero denominator makes that rate
undefined. The receipt also breaks abstentions down by expert label, globally
and by criterion. Replay checks consistency with the supplied inputs. Model
execution, expert authorship, and holdout independence require separate
evidence.
