# ADR 0025 — Reproduce the offline research ZIP from a public checkout

## Context

Release qualification previously used a local builder and an explicit
candidate inventory. A third party should be able to build the same
archive from the public source revision.

## Decision

Track the deterministic builder and the reviewed offline additions list
in public source. Read payload bytes and modes from the requested Git
commit. Retain a generated manifest and detached SHA-256 alongside the
archive. Build twice and compare bytes on both hosted CI platforms.

## Alternatives

Packaging the working directory could pick up uncommitted data or
credentials. Reusing the historical manifest as the sole inventory would
omit the newer frozen protocols and Harbor research commands.

## Consequences

The approved inventory contains the offline research package. A package
change requires updating the relevant inventory entry and qualifying the
exact resulting ZIP. CI verifies repeatability on each runner. Use a
matching Python and compression runtime for cross-machine byte comparisons.
Build and checksum permission are distinct from publication.

## Validation

Build twice from one committed revision and compare the archives. Check
that the resulting manifest inventories the ZIP path set and exact bytes.
Use the independently qualified candidate at 774b123 as the compatibility
fixture.
