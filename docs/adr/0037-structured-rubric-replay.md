# 0037. Add frozen structured-output rubrics

## Context

Exact-match answer keys cannot express field-level criteria or distinguish
an unavailable attempt from a completed deliverable with a low score.

## Decision

Introduce a versioned CLI rubric with weighted exact JSON field checks,
required criteria, frozen references, and independent receipt replay.
Record unavailable attempts with null scores.

## Alternatives

Changing paired-answer receipts would disrupt historical evidence. Using
a live judge adds a dependency for criteria that can be checked exactly.

## Consequences

Existing receipts continue to replay. The new receipt embeds references
and outputs so reviewers can replay offline. Researchers must review
these artifacts before sharing.

## Validation

Check weighted scoring, failure classification, frozen-rubric drift and
altered results through the CLI. Verify the feature from the packaged ZIP.
