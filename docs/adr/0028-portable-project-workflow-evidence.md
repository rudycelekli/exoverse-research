# 0028. Move verified workflow evidence between research projects

## Context

Research projects could only collect workflows run inside the owning
database. Independently generated evidence could not be included in a draft.

## Decision

Add fingerprint-bound project import and export using the existing workflow
replay verifier. Keep the same SQLite table and deduplicate by SHA-256.

## Alternatives

Copying an entire project database would reveal unrelated studies and
questions. Exporting a single verified result gives the author control
over what they share.

## Consequences

Recipients can combine verified workflow recordings and generate their own
drafts offline. Replay verifies recorded scores and leaves live provenance
to separate provider receipts. Existing databases remain readable.

## Validation

The project regression exercises export, refusal to overwrite, rejection of
the wrong fingerprint, import into a separate project, and rejection of
altered stored evidence during draft export.

A 64 KiB workflow may produce a larger trace. Evidence reads and writes
use a separate 256 KiB bound. Imports refuse a corrupt duplicate.
