# 0050 Integrate the frontier evaluation wave

## Context

The rubric, Harbor runner, calibration, and browser lanes each had
independent checks. They overlap in CLI help and release inventory.

## Decision

Retain the reviewed branch history and integrate all lanes in one
main-targeted wave. Preserve every CLI mode and the union of package
inventory entries.

## Alternatives

Retarget and merge each stacked PR individually. That would repeat
resolution of the shared files and produce intermediate packages.

## Consequences

The integrated revision can be qualified on one set of exact bytes.
Publication, live model execution, and the partner trial are separate.

## Validation

Run the full source suite, hosted checks, exact archive qualification,
and browser verification against the integrated package.
