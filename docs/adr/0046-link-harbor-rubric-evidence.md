# 0046 Link Harbor records and exact rubric scoring

## Context

A portable project paper needs the Harbor record and the case-level scoring
inputs together to let the recipient replay both.

## Decision

Retain the verified Harbor comparison, case-keyed deliverables, and rubric
receipt in one fingerprinted artifact. Recompute both reports at replay.
Project import uses the same verifier. Accept a generic JSON object per
case and retain the existing rubric semantics for missing or failed attempts.

## Alternatives

Separate receipts can be replayed but leave their association implicit.
Executing arbitrary task-side extractors would make offline review depend on
additional code and trust.

## Consequences

A single artifact carries both reports and paired analysis. The producer
supplies the deliverables, so the export establishes the linked contents
and their arithmetic. Trial-to-deliverable provenance remains with the
producer's retained artifacts.

## Validation

Verify both scores and exact paper replay, including rejection when
supplied outputs and saved criterion outcomes disagree.
