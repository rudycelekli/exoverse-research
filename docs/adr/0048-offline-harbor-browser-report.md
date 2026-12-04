# 0048 Render verified Harbor results for offline browser review

## Context

A reviewer needs a readable view of Harbor results and criterion outcomes.

## Decision

Export a standalone HTML report only after the linked verifier succeeds.
Escape evidence-derived text and serve no scripts or remote assets.

## Alternatives

A local server would support browser input but adds a runtime and a
connection step. A standalone report is portable across browsers.

## Consequences

The browser can inspect the report offline. To verify evidence, the
reviewer retains the original linked receipt and trusted fingerprint.

## Validation

The Harbor regression generates the report after verification and checks
that the receipt fingerprint and criterion section appear.
