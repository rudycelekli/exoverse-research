# 0041. Analyze verified matched rubric outcomes

## Context

Averaging all attempted cases can quietly treat failed launches as scored
zeros and make changes in scored coverage appear as quality changes.

## Decision

Analyze existing rubric receipts after replay. Count each arm's scored,
missing and error cases. Report weighted changes and criterion transitions
only over matched scored pairs. Represent mean deltas as exact fractions.

## Alternatives

Imputing failure scores changes the estimand. An unpaired aggregate can
compare different cases.

## Consequences

The analysis is descriptive and keeps existing receipt formats unchanged.
Researchers can inspect coverage and calculate their own inference.

## Validation

Test mixed scored and unscored cases, ties, and a fully unmatched receipt.
Exercise the packaged CLI under network denial.
