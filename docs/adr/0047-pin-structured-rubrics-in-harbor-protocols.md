# 0047 Pin structured rubrics in Harbor protocols

## Context

A fingerprinted linked receipt can faithfully score a rubric different
from the one agreed when a Harbor comparison was frozen.

## Decision

Accept an optional structured rubric fingerprint alongside Harbor reward
thresholds in the protocol. Enforce it during linked score and replay.

## Alternatives

A standalone rubric fingerprint protects the supplied artifact but leaves
the author to establish its relationship to the frozen protocol. Requiring
the new field for every receipt would invalidate historical evidence.

## Consequences

Prospective studies can bind one rubric across both arms. Earlier receipts
still replay. The pin identifies bytes and does not establish a timestamp
or the provenance of output artifacts.

## Validation

The linked receipt regression scores and verifies a pinned rubric and
rejects a replacement rubric with its own valid fingerprint.
