# 0038. Import structured rubric evidence into projects

## Context

Researchers need a single project draft that can include structured
rubric outcomes and evidence from other runners.

## Decision

Recognize the versioned structured rubric receipt in project import,
export and draft verification. Reuse the rubric CLI verifier. Include
the frozen rubric fingerprint and criterion outcomes in the paper.

## Alternatives

Rendering the raw receipt would expose supplied outputs and reference
values in the paper. A separate draft format would require recipients
to verify multiple reports.

## Consequences

Existing evidence formats retain their current rendering. Raw structured
rubric receipts still contain the original inputs and need review before
sharing.

## Validation

Combine workflow and rubric receipts in one project. Verify the paper
after importing them in reverse order in a fresh database. Check that
the paper omits the reference values and rejects an edited copy.
