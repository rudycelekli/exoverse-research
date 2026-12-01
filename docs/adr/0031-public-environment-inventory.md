# 0031. Make packaged environment capabilities discoverable

## Context

Researchers need to choose between executing a workflow, importing a trial,
verifying evidence, and restoring a run. The available actions differ across
finite workflows, Harbor, and native-agent studies.

## Decision

Expose a versioned JSON catalog through the standalone CLI. Use null for
actions the standalone package does not provide. Describe runtime
requirements separately from the actions offered by the package.

## Alternatives

Documentation alone is readable but difficult for agent tools to inspect.
Discovering installed third-party runtimes would conflate availability with
the capabilities of the packaged adapter.

## Consequences

A caller can select a supported command without probing it. New adapters
must declare only the actions that ship with the package.

## Validation

The CLI inventory was read from an extracted candidate package. The
finite workflow checkpoint and restore actions ran without model calls.
