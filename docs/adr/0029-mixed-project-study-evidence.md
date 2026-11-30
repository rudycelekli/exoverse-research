# 0029. Combine Harbor and paired-answer evidence in research projects

## Context

Workflow-only projects could not include Harbor and paired-answer results in a
single reviewable paper.

## Decision

Dispatch evidence to its existing schema-specific verifier. Retain original
bytes in the same project table. Render each study in fingerprint order and
verify the paper by regenerating it from the project evidence.

## Alternatives

A unified score would obscure the different rubrics. An opaque attachment
would retain files without verifying their calculations.

## Consequences

Independent recipients can reproduce the paper in any import order using the
same project question. Harbor records and paired answer hashes retain their
existing provenance limits. Harbor metadata and guessable answer hashes need
review before sharing. The draft uses the updated format.

## Validation

The integration test imports both formats in opposite orders, checks their
sections, verifies the paper, and rejects an edited draft. A separate macOS
offline smoke used retained Harbor Docker evidence and locally scored answers.
