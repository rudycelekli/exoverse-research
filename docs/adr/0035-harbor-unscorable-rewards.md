# 0035. Explain missing Harbor verifier rewards

## Context

A finished trial may lack a verifier result or the rewards named by its
frozen rubric. A generic JSON lookup error does not tell the researcher
which arm is unscorable or which criterion is missing.

## Decision

Validate the verifier reward object and required reward names before
scoring. Report the affected arm and missing reward names when available.
Leave the successful evidence format and numerical zero scores intact.

## Alternatives

Filling missing values with zero would conflate unavailable evidence with
an actual measured score. Existing generic lookup errors give less detail.

## Consequences

A comparison with missing verifier evidence exits without an output bundle.
Researchers can inspect the verifier and rerun the affected trial.

## Validation

Verify an actual zero and a passing reward through the CLI fixture.
Check that a null verifier and an empty reward map produce specific errors
and do not write evidence.
