# 0039. Bind researcher-provided Harbor task directories

## Context

The packaged retrieval study inventories a fixed fixture. An external
researcher needs to bind the actual files in a task they bring themselves.

## Decision

Inventory relative paths, file hashes and sizes, executable bits, and
directories. Refuse symbolic links and special files. Verify a fresh
directory against an independently retained manifest fingerprint.

## Alternatives

A repository commit does not cover external task directories. A ZIP
container hash binds archive bytes but does not directly verify an
extracted task or its executable files.

## Consequences

Task manifests can be replayed without Harbor or a model. They can expose
filenames and need review before sharing. A matching manifest establishes
file identity. Task admission and execution require separate checks.

## Validation

Freeze and verify a task copied to a new path. Reject changed content,
new files, executable-bit drift and symbolic links.

The CLI also binds a verified manifest to a draft Harbor protocol before
freezing it. The resulting spec retains the rubric, and the standard
one-variable branch command preserves that binding across arms.

For this manifest schema, Harbor import requires the directory and
manifest, verifies both, and embeds the manifest in the study receipt.
Replay checks its digest against the protocol. Existing Harbor receipts
retain their historical representation.

Task staging creates one verified copy per arm, each retaining the original
task name. A failed copy or verification leaves no staged comparison.
This prepares inputs for Harbor and does not launch or isolate the arms.
