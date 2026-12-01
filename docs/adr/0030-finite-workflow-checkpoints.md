# 0030. Replay finite workflow checkpoints

## Context

Frozen specifications preserve study inputs. A researcher also needs to
share where a workflow stopped and test a different next decision.

## Decision

Retain the frozen workflow, policy and action prefix in one fingerprinted
checkpoint. Restore recomputes that prefix and applies an optional allowed
action using the same transition engine.

## Alternatives

A raw state snapshot without the prior trajectory would omit visited-state
criteria. A platform-specific runtime snapshot would add a dependency to
the public finite workflow runner.

## Consequences

Recipients can verify and branch the next transition offline. Checkpoints
are specific to deterministic finite workflows. Other adapters need their
own restore contract.

## Validation

A CLI regression restores a nonempty prefix in a separate process, compares
the next reward against a normal run, branches a first decision and rejects
an edited prefix even when given its new hash.
