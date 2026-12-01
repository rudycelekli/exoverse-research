# 0040. Execute task-bound Harbor control comparisons

## Context

Evidence import can establish agreement with a frozen task at import time.
The actual runner also needs to validate inputs before and after each arm.

## Decision

Stage separate copies, check their manifests and native Harbor identity,
and use Harbor's Docker backend with the model-free nop and oracle controls.
Execute from the Python environment that supplies Harbor and use an isolated
configuration home. Keep the local Docker connection available.

## Alternatives

An external wrapper cannot enforce these checks at each launch. Provider agents
also need an approved credential, networking boundary and budget integration.

## Consequences

The runner is intended for trusted local task sources. It does not make
untrusted Docker task definitions safe. Failed launches leave an unscored
run receipt and logs with no comparison evidence.

## Validation

Check preparation through Harbor's native task loader. Test that changes to
the frozen inputs prevent preparation. Docker execution is verified separately.

The runner records both staged paths and matches each to the corresponding
native trial configuration. Replay permits those two bound paths to
differ and keeps the remaining task settings under the comparison.

The launcher and offline replay share the frozen comparison validation.
An unsupported seed list or invalid scoring threshold fails before
staging or launching a task.
