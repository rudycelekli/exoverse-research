# 0034. Test the Harbor frozen-input binding

## Context

A retained Harbor run binds its input manifest to a frozen protocol.
A recipient can receive a newly issued verification receipt whose hashes
agree with changed files. The original frozen protocol should reject it.

## Decision

Add a regression that pairs a changed corpus with matching file and receipt
hashes while retaining the original evidence and frozen manifest. Exercise
the frozen-input comparison in the verifier.

## Alternatives

Launching Docker for this regression would test the whole retrieval flow,
with additional runtime and image dependencies. The test uses a controlled
paper replay to cover the binding in ordinary CI.

## Consequences

The regression protects the existing verification behavior. Packaging and
study output formats are unaffected.

## Validation

Run the retrieval review tests. The changed corpus and reissued receipt
must fail at the frozen-input comparison.
