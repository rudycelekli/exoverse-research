# 0044 Retain unscored Harbor attempts in evidence exports

## Context

A comparison can lose evidence when one retained trial record lacks a usable
verifier result. A measured zero and an unavailable measure have different
meanings for the pilot.

## Decision

Add an explicit `--retain-unscored` import mode. Check task identity, agent
identity, and comparable configuration before classifying each trial.
Emit null rubric and pass values for unavailable measurements. Replay the
classification from the retained records.

## Alternatives

Rejecting partial comparisons hides these records from portable project
reports. Giving an unavailable arm a zero changes the experimental result.
Changing the default would alter the contract of existing strict imports.

## Consequences

Existing receipt bytes remain reproducible. Partial exports require two
retained trial records with matching frozen task and configuration. Launcher
failures without a trial record continue to use runner diagnostics.

## Validation

The targeted CLI regression covers a measured zero, a failed trial, default
rejection, offline replay, a mixed project paper and tamper rejection.
