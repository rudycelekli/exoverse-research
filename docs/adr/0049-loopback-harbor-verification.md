# 0049 Replay Harbor receipts from a local browser

## Context

Reviewers need to verify evidence without running individual CLI commands.

## Decision

Serve an ephemeral loopback page that calls the existing receipt verifier.
Require the session path, matching origin and host, and bounded raw input.
Display the existing escaped report inside a sandboxed frame.

## Alternatives

A standalone frontend verifier would duplicate Python replay semantics.
A hosted verifier would require transferring the receipt.

## Consequences

A local Python process must stay running while the reviewer uses the page.
Network access and model credentials are unnecessary. The verifier
receives the evidence in memory and does not save it.

## Validation

Exercise a real browser with a valid receipt and a changed receipt, and
check cross-origin submission rejection.
