# 0051 Run a stateful ThinkingBox cloud-drive comparison

## Context

A research environment should demonstrate clean starting state and
measure final side effects on real tools.

## Decision

Use the upstream ThinkingBox Session Proxy and its included cloud drive.
Compare two fixed policies that differ only in whether they preserve the
original report text. Use separate sessions and retain the observed files
and effect logs for deterministic offline replay.

## Alternatives

Mocking the proxy would miss lifecycle behavior. A model-backed first
study would mix tool integration with provider and sampling variability.

## Consequences

The first adapter is deliberately scoped to an original synthetic task.
The run needs a local ThinkingBox runtime. Offline verification uses the
standard library and does not contact the proxy.

## Validation

Run both arms against the upstream proxy. Replay the final file state and
criterion results from the packaged verifier with networking disabled.
Reject changes to the receipt even when its fingerprint is recomputed.

The authoring entry point accepts synthetic seed files, a target and a
marker. It freezes the same policy and rubric contract. A custom launch
checks both the retained fingerprint and canonical bytes before contacting
the proxy. Built-in receipts remain replayable.
