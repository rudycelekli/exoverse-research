# 0027. Check the model reported in a frozen pilot response

## Context

The Portkey adapter restricts outbound requests to the frozen model. The
upstream can still report a different model if routing substitutes one.
A scored action attributed to the requested model would then be misleading.

## Decision

Require a JSON response whose reported model matches the frozen policy
before passing the response to an action bridge. Keep the reservation on
a mismatch, malformed response, or missing model.

## Alternatives

Matching aliases or accepting missing model fields would accommodate more
gateways but would weaken the comparison. Use a model ID whose response
identity matches the frozen policy when preparing a live pilot.

## Consequences

Affected turns stop before producing a scored action. The reported model
field is a consistency check. Provider logs are still needed for independent
attribution and billing reconciliation. Unbound fixture callers retain their
existing transport contract.

## Validation

The workflow suite passed 13 tests. The frozen ledger test rejects missing
and different model IDs and invalid JSON, retains their holds, and accepts
matching IDs. No provider requests were sent.
