# 0042 Offline judge calibration against frozen expert labels

## Context

Rubric scores from a subjective judge need an audit of directional errors and
abstention. Aggregate agreement can hide false passes and low coverage.

## Decision

Freeze expert reference labels as canonical JSON and require their fingerprint
when summarizing an exact set of recorded observations. Preserve the declared
model and prompt fingerprint and report counts globally and by criterion.
Require the receipt fingerprint during offline replay as a second anchor.

## Alternatives

A provider-integrated collector could prove more about execution but requires
credentials and introduces another dependency. Agreement alone hides the
direction of mistakes. A single cutoff across studies ignores their distinct
error costs and sample sizes.

## Consequences

The portable receipt supports review with stock Python. Expert provenance,
provider execution, holdout independence and acceptance criteria remain part
of the study protocol. Labels and observations need approved sharing.

## Validation

The regression exercises a false pass, a false fail, an abstention, exact
coverage, and a forged metric whose modified fingerprint is supplied to
the verifier.
